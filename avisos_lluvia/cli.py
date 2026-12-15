from __future__ import annotations

import argparse
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

from .config import (
    ALCALDES_PATH,
    DISTRITOS_PATH,
    DURACION_MAX,
    DUR_FICHA,
    DUR_NACIONAL,
    DUR_OUTRO,
    MAP_H,
    MAP_H_TILE,
    MUSICA,
    PELIGRO,
    RECOMENDACION,
    ROOT,
    TILE_BOT_PX,
    TILE_TOP_PX,
    W,
    FPS,
)
from .data import analizar, cargar_alcaldes, descargar_avisos, normalizar_avisos
from .graphics import (
    escena_mapa,
    escena_outro,
    overlay_base,
    panel_distrito,
    panel_global,
    panel_zona,
    paginas_lista,
)
from .maps import extent_banda, fit_extent, render_mapa
from .render import agregar_musica, armar_caption, escribir_video
from .utils import limpiar_geom, resolver_fechas
from .zones import planificar_zonas


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--duracion-max",
        type=float,
        default=DURACION_MAX,
        help="duración objetivo del video en segundos",
    )
    ap.add_argument(
        "--nivel-min",
        type=int,
        default=0,
        help="nivel mínimo con zonas de detalle (0 = solo el nivel máximo)",
    )
    ap.add_argument(
        "--por-zona",
        type=int,
        default=0,
        help="fuerza N distritos por zona (0 = automático según --duracion-max)",
    )
    ap.add_argument(
        "--top",
        type=int,
        default=0,
        help="fichas individuales (con alcalde) de los N primeros distritos",
    )
    ap.add_argument(
        "--lista-video",
        type=float,
        default=0.0,
        help="segundos por página de la lista completa dentro del video (0 = no incluir)",
    )
    ap.add_argument(
        "--valido-desde",
        type=str,
        default="",
        help="inicio de validez, ej. 2026-11-28 o '2026-11-28 18:00'",
    )
    ap.add_argument(
        "--valido-hasta", type=str, default="", help="fin de validez, ej. 2026-11-29"
    )
    ap.add_argument("--musica", type=str, default=MUSICA)
    ap.add_argument("--no-descargar", action="store_true")
    ap.add_argument("--root", type=str, default=str(ROOT))
    ap.add_argument("--distritos", type=str, default=str(DISTRITOS_PATH))
    ap.add_argument("--alcaldes", type=str, default=str(ALCALDES_PATH))
    ap.add_argument(
        "--geojson", type=str, default="", help="GeoJSON local (omite descarga)"
    )
    args = ap.parse_args()

    root = Path(args.root)
    IMG, DAT, VID = root / "images", root / "data", root / "video"
    for p in (IMG, DAT, VID):
        p.mkdir(parents=True, exist_ok=True)

    # 1) descarga ---------------------------------------------------------
    geojson = (
        Path(args.geojson) if args.geojson else descargar_avisos(DAT, args.no_descargar)
    )
    avisos = gpd.read_file(geojson)
    if avisos.crs is None:
        avisos = avisos.set_crs(4326)
    if avisos.empty:
        sys.exit("✗ El GeoJSON no contiene avisos vigentes.")
    print(
        f"      Columnas del GeoJSON: {[c for c in avisos.columns if c != 'geometry']}"
    )
    avisos = normalizar_avisos(avisos)  # sin nivel 1; niveles 1-3
    if avisos.empty:
        sys.exit("✗ No hay avisos de peligro (solo nivel 'sin riesgo').")
    F = resolver_fechas(avisos, args.valido_desde or None, args.valido_hasta or None)
    fecha_iso = F["iso"]
    try:
        avisos.to_file(DAT / f"avisos_procesado_{fecha_iso}.geojson", driver="GeoJSON")
    except Exception as e:
        print(f"      ⚠ no se guardó el GeoJSON procesado: {e}")
    distritos = gpd.read_parquet(args.distritos)
    if distritos.crs is None:
        distritos = distritos.set_crs(4326)

    # 2) análisis ---------------------------------------------------------
    print("[2/6] Cruzando avisos con distritos...")
    av, afect = analizar(avisos, distritos)
    if afect.empty:
        sys.exit("✗ Ningún distrito supera el umbral MIN_PCT_AREA con aviso.")
    textos = {n: (PELIGRO[n], RECOMENDACION[n]) for n in PELIGRO}
    afect = afect.merge(cargar_alcaldes(args.alcaldes), on="ubigeo_dist", how="left")
    n_max = int(afect["nivel_max"].max())
    max_df = afect[afect["nivel_max"] == n_max]
    c_max = len(max_df)
    conteos = afect["nivel_max"].value_counts().sort_index()
    nivel_min = args.nivel_min if args.nivel_min else n_max
    det_df = afect[afect["nivel_max"] >= nivel_min]
    top = afect.head(args.top).copy()

    afect.to_csv(
        DAT / f"distritos_afectados_{fecha_iso}.csv", index=False, encoding="utf-8-sig"
    )
    print(
        f"      Nivel máximo: {n_max} · {c_max} distritos · "
        f"detalle (nivel >= {nivel_min}): {len(det_df)} distritos"
    )

    # 3) zonas de detalle + mapas ----------------------------------------
    print("[3/6] Generando mapas satelitales...")
    av_w = av.to_crs(3857)
    dist_w = limpiar_geom(distritos).to_crs(3857)
    deps_w = dist_w.dissolve(by="name_dep", as_index=False)
    # un polígono completo por distrito (une las partes de distritos multipolígono)
    dist_idx = dist_w.dissolve(by="ubigeo_dist")

    ext_nac = fit_extent(tuple(deps_w.total_bounds), W / MAP_H, pad=1.06)
    mapa_nac = render_mapa(
        IMG / f"{fecha_iso}_mapa_nacional.png",
        ext_nac,
        av_w,
        lineas=deps_w,
        lw_lineas=0.9,
    )

    foco = gpd.GeoDataFrame(
        dist_idx.loc[det_df["ubigeo_dist"]], geometry="geometry", crs=3857
    )
    foco["nivel_max"] = (
        det_df.set_index("ubigeo_dist")["nivel_max"].reindex(foco.index).values
    )

    n_lista = 0
    paginas = paginas_lista(afect, F)
    if args.lista_video > 0:
        n_lista = len(paginas)
    dur_fija = (
        DUR_NACIONAL + DUR_OUTRO + len(top) * DUR_FICHA + n_lista * args.lista_video
    )
    zonas, durs, K = planificar_zonas(
        foco, dur_fija, args.duracion_max, args.por_zona or None
    )
    print(
        f"      {len(zonas)} zonas de detalle (hasta {K} distritos c/u) · "
        f"tamaños: {[len(z) for z in zonas]}"
    )

    escenas = []
    ov = overlay_base(F)
    panel_global(ov, conteos, len(afect), len(zonas))
    escenas.append(escena_mapa(mapa_nac, ov, DUR_NACIONAL))

    filas_zonas = []
    for i, (z, dur) in enumerate(zip(zonas, durs), 1):
        ext = extent_banda(
            tuple(z.total_bounds),
            MAP_H_TILE,
            TILE_TOP_PX,
            TILE_BOT_PX,
            pad=1.2,
            min_w=45_000,
        )
        cerca = dist_w.cx[ext[0] : ext[1], ext[2] : ext[3]]
        print(
            f"      zona {i}/{len(zonas)}: {len(z)} distritos ({z['name_dep'].mode().iat[0]})"
        )
        mapa = render_mapa(
            IMG / f"{fecha_iso}_zona_{i:02d}.png",
            ext,
            av_w,
            lineas=cerca,
            lw_lineas=0.8,
            resaltar=z,
            grosor=0.5,
            alto=MAP_H_TILE,
            etiquetas=z,
            num_col="num",
            y_lim=(TILE_TOP_PX - 20, TILE_BOT_PX + 20),
        )
        ov = overlay_base(F, MAP_H_TILE)
        panel_zona(ov, z, i, len(zonas), F)
        escenas.append(escena_mapa(mapa, ov, dur, 1.0, 1.04, MAP_H_TILE))
        for _, r in z.iterrows():
            filas_zonas.append(
                {
                    "zona": i,
                    "num": int(r["num"]),
                    "ubigeo_dist": r.name,
                    "name_dist": r["name_dist"],
                    "name_prov": r["name_prov"],
                    "name_dep": r["name_dep"],
                    "nivel_max": int(r["nivel_max"]),
                }
            )
    pd.DataFrame(filas_zonas).to_csv(
        DAT / f"zonas_detalle_{fecha_iso}.csv", index=False, encoding="utf-8-sig"
    )

    # fichas individuales opcionales (con alcalde)
    for _, r in top.iterrows():
        g = gpd.GeoDataFrame(
            dist_idx.loc[[r["ubigeo_dist"]]], geometry="geometry", crs=3857
        )
        ext = fit_extent(tuple(g.total_bounds), W / MAP_H, pad=2.1, min_w=35_000)
        vecinos = dist_w.cx[ext[0] : ext[1], ext[2] : ext[3]]
        ruta = IMG / f"{fecha_iso}_distrito_{int(r['rank']):02d}_{r['ubigeo_dist']}.png"
        img = render_mapa(ruta, ext, av_w, lineas=vecinos, lw_lineas=0.6, resaltar=g)
        ov = overlay_base(F)
        panel_distrito(ov, r, textos)
        escenas.append(escena_mapa(img, ov, DUR_FICHA, 1.0, 1.10))

    # lista completa: siempre como imágenes; en el video solo si --lista-video > 0
    for i, pg in enumerate(paginas, 1):
        pg.save(IMG / f"{fecha_iso}_lista_{i:02d}.png")
        if args.lista_video > 0:
            escenas.append((args.lista_video, (lambda t, im=pg: im)))
    escenas.append(escena_outro(F))

    # 5) render -----------------------------------------------------------
    salida = VID / f"avisos_lluvia_{fecha_iso}.mp4"
    total_s = sum(d for d, _ in escenas)
    aviso = (
        ""
        if total_s <= args.duracion_max + 0.5
        else f"  ⚠ supera --duracion-max ({args.duracion_max:.0f} s)"
    )
    print(
        f"[5/6] Renderizando video ({total_s:.0f} s, {int(total_s * FPS)} cuadros){aviso}..."
    )
    escribir_video(escenas, salida)
    if args.musica and Path(args.musica).exists():
        print("      Mezclando música...")
        agregar_musica(salida, args.musica)
    elif args.musica:
        print(f"      ⚠ no existe la música {args.musica}; video sin audio.")

    # 6) caption ----------------------------------------------------------
    (VID / f"caption_{fecha_iso}.txt").write_text(
        armar_caption(afect, n_max, c_max, F), encoding="utf-8"
    )
    print(
        f"[6/6] ✔ Video listo: {salida}  ({len(paginas)} páginas de lista en images/)"
    )
