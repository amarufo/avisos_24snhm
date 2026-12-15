from __future__ import annotations

import glob
import sys
import time
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import requests

from .config import (
    CRS_EQ_AREA,
    MIN_PCT_AREA,
    PELIGRO,
    RECOMENDACION,
    WFS_PARAMS,
    WFS_URL,
)
from .utils import limpiar_geom


def descargar_avisos(data_dir, no_descargar=False):
    hoy = time.strftime("%Y-%m-%d")
    destino = data_dir / f"g_prono_pp_24h_{hoy}.geojson"
    if not no_descargar:
        for intento in range(1, 4):
            try:
                print(f"[1/6] Descargando avisos SENAMHI (intento {intento})...")
                r = requests.get(WFS_URL, params=WFS_PARAMS, timeout=120)
                r.raise_for_status()
                destino.write_bytes(r.content)
                return destino
            except Exception as e:
                print(f"      ⚠ falló la descarga: {e}")
                time.sleep(3)
        print("      Usando el último GeoJSON local disponible.")
    cand = sorted(
        glob.glob(str(data_dir / "g_prono_pp_24h_*.geojson"))
        + glob.glob(str(data_dir.parent / "g_prono_pp_24h_*.geojson"))
    )
    if not cand:
        sys.exit("✗ No hay GeoJSON de avisos (ni descarga ni archivo local).")
    print(f"      Usando {cand[-1]}")
    return Path(cand[-1])


def normalizar_avisos(avisos):
    """Quita el nivel 1 original (sin riesgo) y renumera 2,3,4 -> 1,2,3.
    Reemplaza los textos por los oficiales de PELIGRO / RECOMENDACION."""
    av = avisos.copy()
    orig = av["nivel"].astype(str).str.extract(r"(\d+)")[0].astype(float)
    av["nivel_orig"] = orig
    av = av[av["nivel_orig"] >= 2].copy()
    av["nivel_num"] = (av["nivel_orig"] - 1).astype(int)
    av["nivel"] = "Nivel " + av["nivel_num"].astype(str)
    av["descripcio"] = av["nivel_num"].map(PELIGRO)
    av["recomendac"] = av["nivel_num"].map(RECOMENDACION)
    return av[av["nivel_num"].between(1, 3)].reset_index(drop=True)


def cargar_alcaldes(ruta):
    cols = ["ubigeo_dist", "cargo", "nombre_alcalde", "telefono", "correo"]
    try:
        a = pd.read_csv(ruta, dtype=str)
        a["ubigeo_dist"] = a["ubigeo"].str.strip().str.zfill(6)
        return a[cols].drop_duplicates("ubigeo_dist")
    except Exception as e:
        print(
            f"      ⚠ no se pudo leer el directorio de alcaldes ({e}); quedará [PENDIENTE]."
        )
        return pd.DataFrame(columns=cols)


def analizar(avisos, distritos):
    av = limpiar_geom(avisos)

    dist = limpiar_geom(distritos)
    av_eq = av.to_crs(CRS_EQ_AREA)
    dist_eq = dist.to_crs(CRS_EQ_AREA)

    # una geometría por nivel (evita doble conteo si hay avisos solapados)
    lv = av_eq.dissolve(by="nivel_num", as_index=False)[["nivel_num", "geometry"]]
    lv = limpiar_geom(lv)

    dist_u = dist_eq.dissolve(by="ubigeo_dist", as_index=False)
    dist_u["area_calc_km2"] = dist_u.geometry.area / 1e6

    inter = gpd.overlay(dist_u[["ubigeo_dist", "geometry"]], lv, how="intersection")
    inter["a_km2"] = inter.geometry.area / 1e6
    piv = inter.pivot_table(
        index="ubigeo_dist", columns="nivel_num", values="a_km2", aggfunc="sum"
    ).fillna(0.0)
    area = dist_u.set_index("ubigeo_dist")["area_calc_km2"]
    shares = piv.div(area.reindex(piv.index), axis=0) * 100

    def nivel_max(row):
        for n in sorted(row.index, reverse=True):
            if row[n] >= MIN_PCT_AREA:
                return pd.Series([n, row[n]])
        return pd.Series([np.nan, np.nan])

    res = shares.apply(nivel_max, axis=1)
    res.columns = ["nivel_max", "pct_nivel_max"]
    res = res.dropna()
    res["nivel_max"] = res["nivel_max"].astype(int)
    res["pct_con_aviso"] = shares.sum(axis=1).clip(upper=100).reindex(res.index)
    shares.columns = [f"pct_nivel_{c}" for c in shares.columns]

    info_cols = [
        "ubigeo_dist",
        "name_dist",
        "name_prov",
        "name_dep",
        "area_km2_dist",
        "altitud_capital_dist",
    ]
    info = (
        dist.drop(columns="geometry")[info_cols]
        .drop_duplicates("ubigeo_dist")
        .set_index("ubigeo_dist")
    )
    afect = res.join(shares.reindex(res.index)).join(info)
    afect["area_afectada_km2"] = (
        afect["pct_nivel_max"] / 100 * area.reindex(afect.index)
    )
    afect = afect.sort_values(
        ["nivel_max", "pct_nivel_max", "area_afectada_km2"], ascending=False
    ).reset_index()
    afect["rank"] = np.arange(1, len(afect) + 1)
    return av, afect
