from __future__ import annotations

import math

import numpy as np
import pandas as pd
from PIL import Image, ImageDraw

from .config import (
    AMBAR,
    AVISO_CORTO,
    BG,
    CUENTA,
    DPI,
    DUR_OUTRO,
    ETIQUETA_EMISION,
    H,
    MAP_H,
    MAP_H_TILE,
    NIVEL_COLOR,
    NIVEL_NOMBRE,
    RECOMENDACION,
    W,
)
from .utils import ajustar, color_nivel, fuente, envolver, texto_sobre


def overlay_base(F, map_h=MAP_H):
    """Cabecera (con FECHA DE VALIDEZ) sobre el mapa + degradados + panel inferior."""
    arr = np.zeros((H, W, 4), np.uint8)
    arr[..., :3] = BG
    a = np.zeros(H)
    a[:260] = np.linspace(235, 0, 260)
    a[map_h - 200 : map_h] = np.linspace(0, 255, 200)
    a[map_h:] = 255
    arr[..., 3] = a[:, None].astype(np.uint8)
    ov = Image.fromarray(arr, "RGBA")
    d = ImageDraw.Draw(ov)
    t = "AVISO DE POSIBLES LLUVIAS INTENSAS"
    d.text((48, 28), t, font=ajustar(d, t, W - 96, 38, 26), fill="white")
    v = f"VÁLIDO: {F['rango']}"
    d.text((48, 80), v, font=ajustar(d, v, W - 96, 46, 28), fill=AMBAR)
    d.text(
        (48, 140),
        f"Próximas 24 h · {ETIQUETA_EMISION} {F['emision_txt']}",
        font=fuente(28, False),
        fill=(226, 232, 240),
    )
    d.text((48, 184), AVISO_CORTO, font=fuente(24, False), fill=AMBAR)
    d.text(
        (48, H - 44),
        "Fuente: SENAMHI · RENAMU/INEI · Imagen: Esri · www.inviertepe.com",
        font=fuente(20, False),
        fill=(252, 165, 165),
    )
    return ov


def pill(d, caja, color, texto, size):
    d.rounded_rectangle(caja, radius=(caja[3] - caja[1]) // 2, fill=color)
    cx, cy = (caja[0] + caja[2]) / 2, (caja[1] + caja[3]) / 2
    d.text((cx, cy), texto, font=fuente(size), fill=texto_sobre(color), anchor="mm")


def panel_global(ov, conteos, total, n_zonas):
    d = ImageDraw.Draw(ov)
    d.text((48, 1268), "MAPA NACIONAL DE AVISOS", font=fuente(58), fill="white")
    sub = "Nivel máximo de aviso por distrito (lluvias posibles)"
    d.text(
        (48, 1346),
        sub,
        font=ajustar(d, sub, W - 96, 34, 24, False),
        fill=(203, 213, 225),
    )
    y = 1420
    for n in sorted(conteos.index, reverse=True):
        d.rounded_rectangle([60, y, 130, y + 62], radius=14, fill=color_nivel(n))
        d.text(
            (160, y + 31),
            f"Nivel {n} · {NIVEL_NOMBRE.get(n, '')}",
            font=fuente(44),
            fill="white",
            anchor="lm",
        )
        d.text(
            (W - 60, y + 31),
            f"{conteos[n]:,} distritos".replace(",", " "),
            font=fuente(46, False),
            fill="white",
            anchor="rm",
        )
        y += 88
    d.text(
        (48, y + 14),
        f"Total: {total:,} distritos con aviso".replace(",", " "),
        font=fuente(38),
        fill=(245, 158, 11),
    )
    d.text(
        (48, y + 70),
        f"Sigue: {n_zonas} zonas con la lista de distritos  ▼",
        font=fuente(30, False),
        fill=AMBAR,
    )


def panel_zona(ov, g, i, n, F):
    """Panel inferior de una zona de detalle: título + lista numerada de distritos."""
    d = ImageDraw.Draw(ov)
    y0 = MAP_H_TILE
    nmax, nmin = int(g["nivel_max"].max()), int(g["nivel_max"].min())
    txt = (
        f"NIVEL {nmax} · {NIVEL_NOMBRE[nmax].upper()}"
        if nmax == nmin
        else f"NIVELES {nmin}–{nmax}"
    )
    pill(d, [48, y0 + 16, 640, y0 + 90], color_nivel(nmax), txt, 36)
    pill(d, [W - 330, y0 + 16, W - 48, y0 + 90], (127, 29, 29), f"ZONA {i}/{n}", 36)

    deps = g["name_dep"].value_counts().index.tolist()
    titulo = " · ".join(str(x).upper() for x in deps[:3]) + (
        " …" if len(deps) > 3 else ""
    )
    d.text(
        (48, y0 + 104), titulo, font=ajustar(d, titulo, W - 96, 62, 34), fill="white"
    )
    provs = g["name_prov"].value_counts().index.tolist()
    sub = (
        f"{len(g)} distritos · Prov. "
        + ", ".join(str(p).title() for p in provs[:3])
        + (" …" if len(provs) > 3 else "")
    )
    d.text(
        (48, y0 + 178),
        sub,
        font=ajustar(d, sub, W - 96, 30, 20, False),
        fill=(254, 226, 226),
    )
    d.line([48, y0 + 222, W - 48, y0 + 222], fill=(185, 28, 28), width=2)

    # lista numerada, en columnas (se lee de arriba hacia abajo)
    n_d = len(g)
    ncols = 1 if n_d <= 8 else 2 if n_d <= 18 else 3
    filas = math.ceil(n_d / ncols)
    ylist = y0 + 236
    alto_disp = (H - 112) - ylist
    rh = min(64, alto_disp / filas)
    fs = int(min(40, max(18, rh * 0.62)))
    colw = (W - 96) / ncols
    for k, (_, r) in enumerate(g.iterrows()):
        c, rr = divmod(k, filas)
        x, y = 48 + c * colw, ylist + rr * rh
        d.ellipse(
            [x, y + rh * 0.5 - 9, x + 18, y + rh * 0.5 + 9],
            fill=color_nivel(r["nivel_max"]),
        )
        t = f"{int(r['num'])}. {str(r['name_dist']).title()}"
        d.text(
            (x + 30, y + rh * 0.5),
            t,
            font=ajustar(d, t, colw - 46, fs, 14),
            fill="white",
            anchor="lm",
        )
    d.text(
        (48, H - 100),
        "EXIGE A TU ALCALDE UN PLAN DE ACCIÓN",
        font=fuente(26),
        fill=(251, 191, 36),
    )


def panel_distrito(ov, r, textos):
    """Ficha individual (opcional, --top N) con datos del alcalde."""
    d = ImageDraw.Draw(ov)
    n = int(r["nivel_max"])
    col = color_nivel(n)
    pill(d, [48, 1262, 218, 1346], (127, 29, 29), f"#{int(r['rank'])}", 50)
    pill(d, [W - 330, 1262, W - 48, 1346], col, f"NIVEL {n}", 46)
    nombre = str(r["name_dist"]).upper()
    d.text((48, 1366), nombre, font=ajustar(d, nombre, W - 96, 86, 44), fill="white")
    sub = f"Prov. {str(r['name_prov']).title()}  ·  {str(r['name_dep']).title()}"
    d.text(
        (48, 1458),
        sub,
        font=ajustar(d, sub, W - 96, 40, 26, False),
        fill=(254, 226, 226),
    )

    pct = r["pct_nivel_max"]
    pct_txt = "<1%" if pct < 1 else f"{pct:.0f}%"
    alt = r.get("altitud_capital_dist")
    alt_txt = "s/d" if pd.isna(alt) else f"{int(alt):,} m".replace(",", " ")
    sup = f"{r['area_km2_dist']:,.0f} km²".replace(",", " ")
    for x, valor, etiqueta in (
        (48, pct_txt, f"del área con aviso Nivel {n}"),
        (400, alt_txt, "altitud de la capital"),
        (740, sup, "superficie"),
    ):
        d.text((x, 1516), valor, font=fuente(52), fill="white")
        d.text((x, 1580), etiqueta, font=fuente(24, False), fill=(252, 165, 165))

    d.line([48, 1620, W - 48, 1620], fill=(185, 28, 28), width=2)
    peligro, rec = textos.get(n, ("", ""))
    txt = rec or "[PENDIENTE: recomendación]"
    d.text(
        (48, 1630),
        f"Posible intensidad {NIVEL_NOMBRE.get(n, '').lower()} · Recomendación",
        font=fuente(26),
        fill=col,
    )
    f = fuente(26, False)
    for i, ln in enumerate(envolver(d, txt, f, W - 96, 3)):
        d.text((48, 1664 + i * 31), ln, font=f, fill=(254, 242, 242))

    d.rounded_rectangle([40, 1762, W - 40, 1856], radius=14, fill=(127, 29, 29))
    d.text(
        (56, 1768),
        "EXIGE A TU ALCALDE UN PLAN DE ACCIÓN",
        font=fuente(26),
        fill=(251, 191, 36),
    )
    nom = r.get("nombre_alcalde")
    if pd.isna(nom) or not str(nom).strip():
        d.text(
            (56, 1802),
            "[PENDIENTE: datos del alcalde]",
            font=fuente(26, False),
            fill="white",
        )
    else:
        cargo = (
            "Alcalde provincial" if "Provincial" in str(r.get("cargo")) else "Alcalde"
        )
        tel = (
            ""
            if pd.isna(r.get("telefono"))
            else "  ·  Tel. " + str(r["telefono"]).replace(",", " ")
        )
        lin = f"{cargo}: {str(nom).title()}{tel}"
        d.text(
            (56, 1802), lin, font=ajustar(d, lin, W - 112, 26, 18, False), fill="white"
        )
        mail = (
            "" if pd.isna(r.get("correo")) else str(r["correo"]).split(";")[0].strip()
        )
        if mail:
            d.text((56, 1832), mail, font=fuente(20, False), fill=(254, 202, 202))


def zoom_crop(src, size, z, fy=0.5):
    sw, sh = src.size
    w, h = sw / z, sh / z
    l, t = (sw - w) / 2, (sh - h) * fy
    return src.resize(size, Image.BICUBIC, box=(l, t, l + w, t + h))


def escena_mapa(src, overlay, dur, z0=1.0, z1=1.07, map_h=MAP_H):
    def fn(t):
        z = z0 + (z1 - z0) * min(max(t / dur, 0), 1)
        c = Image.new("RGBA", (W, H), BG + (255,))
        c.paste(zoom_crop(src, (W, map_h), z), (0, 0))
        c.alpha_composite(overlay)
        return c.convert("RGB")

    return dur, fn


def paginas_lista(afect, F):
    """Arma páginas 1080x1920 con TODOS los distritos con aviso, por departamento y
    provincia. Sirve como carrusel de imágenes y (opcional) como escenas del video."""
    dm = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    f_dep, f_prov, f_dist = fuente(40), fuente(28), fuente(26, False)
    filas = []  # (tipo, alto, datos, dep, prov)
    for dep, gd in afect.groupby("name_dep", sort=True):
        filas.append(("dep", 84, f"{str(dep).upper()}  ·  {len(gd)}", dep, None))
        for prov, gp in gd.groupby("name_prov", sort=True):
            filas.append(("prov", 44, f"{str(prov).title()}  ({len(gp)})", dep, prov))
            fila, x = [], 64
            for _, r in gp.sort_values(
                ["nivel_max", "name_dist"], ascending=[False, True]
            ).iterrows():
                nom = str(r["name_dist"]).title()
                w = int(dm.textlength(nom, font=f_dist)) + 34 + 28
                if x + w > W - 48 and fila:
                    filas.append(("dists", 40, fila, dep, prov))
                    fila, x = [], 64
                fila.append((nom, color_nivel(r["nivel_max"]), x))
                x += w
            if fila:
                filas.append(("dists", 40, fila, dep, prov))
            filas.append(("gap", 14, None, dep, prov))

    Y0, YMAX = 300, H - 90
    paginas, actual, y = [], [], Y0
    for tipo, alto, dato, dep, prov in filas:
        necesita = alto + {"dep": 44 + 40, "prov": 40}.get(tipo, 0)
        if y + necesita > YMAX and actual:
            paginas.append(actual)
            actual, y = [], Y0
        if not actual and tipo == "gap":
            continue
        if not actual and tipo == "dists":  # continuación de una provincia
            actual.append(
                (y, "cont", f"{str(dep).title()} · {str(prov).title()} (cont.)")
            )
            y += 44
        actual.append((y, tipo, dato))
        y += alto
    if actual:
        paginas.append(actual)

    imgs = []
    for pi, rows in enumerate(paginas, 1):
        img = Image.new("RGB", (W, H), BG)
        d = ImageDraw.Draw(img)
        d.text((48, 36), "DISTRITOS CON AVISO", font=fuente(58), fill="white")
        v = f"VÁLIDO: {F['rango']}  ·  Pág. {pi}/{len(paginas)}"
        d.text((48, 108), v, font=ajustar(d, v, W - 96, 34, 22), fill=AMBAR)
        d.text(
            (48, 160),
            f"{ETIQUETA_EMISION} {F['emision_txt']} · próximas 24 h",
            font=fuente(26, False),
            fill=(254, 226, 226),
        )
        x = 48
        for n in sorted(NIVEL_NOMBRE):
            d.ellipse([x, 212, x + 24, 236], fill=color_nivel(n))
            t = f"Nivel {n} · {NIVEL_NOMBRE[n]}"
            d.text((x + 34, 208), t, font=fuente(26, False), fill="white")
            x += 34 + int(d.textlength(t, font=fuente(26, False))) + 36
        d.text((48, 252), AVISO_CORTO, font=fuente(24, False), fill=AMBAR)
        for yy, tipo, dato in rows:
            if tipo == "dep":
                d.rounded_rectangle(
                    [40, yy, W - 40, yy + 62], radius=12, fill=(153, 27, 27)
                )
                d.text(
                    (60, yy + 31), dato, font=f_dep, fill=(251, 191, 36), anchor="lm"
                )
            elif tipo in ("prov", "cont"):
                d.text((56, yy), dato, font=f_prov, fill=(254, 226, 226))
            elif tipo == "dists":
                for nom, col, xx in dato:
                    d.ellipse([xx, yy + 7, xx + 22, yy + 29], fill=col)
                    d.text((xx + 34, yy), nom, font=f_dist, fill="white")
        d.text(
            (48, H - 60),
            "Fuente: SENAMHI · RENAMU/INEI · www.inviertepe.com",
            font=fuente(20, False),
            fill=(252, 165, 165),
        )
        imgs.append(img)
    return imgs


def aviso_largo(F):
    return (
        f"Este video presenta un AVISO de lluvias que PODRÍAN ocurrir en las próximas "
        f"24 horas, válido {F['rango']}. No es una predicción exacta ni garantiza que "
        f"ocurran; los niveles pueden cambiar con la evolución del tiempo."
    )


def escena_outro(F):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.text((W / 2, 360), "MANTENTE", font=fuente(130), fill="white", anchor="ma")
    d.text(
        (W / 2, 500), "INFORMADO", font=fuente(130), fill=(245, 158, 11), anchor="ma"
    )
    v = f"VÁLIDO: {F['rango']}"
    d.text(
        (W / 2, 690), v, font=ajustar(d, v, W - 120, 52, 30), fill=AMBAR, anchor="ma"
    )
    f = fuente(36, False)
    y = 790
    for ln in envolver(d, aviso_largo(F), f, W - 160, 8):
        d.text((W / 2, y), ln, font=f, fill=(226, 232, 240), anchor="ma")
        y += 52
    y += 24
    f = fuente(38, False)
    for ln in envolver(
        d,
        "Sigue las indicaciones de INDECI, Defensa Civil y tu gobierno local.",
        f,
        W - 160,
        3,
    ):
        d.text((W / 2, y), ln, font=f, fill=(226, 232, 240), anchor="ma")
        y += 54
    d.text(
        (W / 2, y + 30),
        "Fuente: SENAMHI · www.inviertepe.com",
        font=fuente(32, False),
        fill=(148, 163, 184),
        anchor="ma",
    )
    if CUENTA:
        d.text((W / 2, 1600), CUENTA, font=fuente(64), fill="white", anchor="ma")
    d.text(
        (W / 2, H - 90),
        "Imagen satelital: Esri, Maxar, Earthstar Geographics",
        font=fuente(24, False),
        fill=(100, 116, 139),
        anchor="ma",
    )
    return DUR_OUTRO, (lambda t: img)
