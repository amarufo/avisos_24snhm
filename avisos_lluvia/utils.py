from __future__ import annotations

import os

import geopandas as gpd
import pandas as pd
from PIL import ImageFont

from .config import DIAS, FONT_BOLD, FONT_REG, NIVEL_COLOR


def color_nivel(n):
    return NIVEL_COLOR.get(int(n), "#94a3b8")


def texto_sobre(hex_color):
    if isinstance(hex_color, tuple):
        r, g, b = hex_color[:3]
    else:
        r, g, b = [int(hex_color[i : i + 2], 16) for i in (1, 3, 5)]
    return (
        (20, 20, 20) if (0.299 * r + 0.587 * g + 0.114 * b) > 150 else (255, 255, 255)
    )


def fuente(size, bold=True):
    return ImageFont.truetype(FONT_BOLD if bold else FONT_REG, int(size))


def ajustar(draw, texto, ancho, size_max, size_min=28, bold=True):
    for s in range(int(size_max), int(size_min) - 1, -2):
        f = fuente(s, bold)
        if draw.textlength(texto, font=f) <= ancho:
            return f
    return fuente(size_min, bold)


def envolver(draw, texto, font, ancho, max_lineas):
    lineas, actual = [], ""
    for p in texto.split():
        prueba = (actual + " " + p).strip()
        if draw.textlength(prueba, font=font) <= ancho:
            actual = prueba
        else:
            lineas.append(actual)
            actual = p
    lineas.append(actual)
    if len(lineas) > max_lineas:
        lineas = lineas[:max_lineas]
        ult = lineas[-1].rstrip(" ,.;:")
        while ult and draw.textlength(ult + "…", font=font) > ancho:
            ult = ult[:-1]
        lineas[-1] = ult + "…"
    return lineas


def limpiar_geom(gdf):
    gdf = gdf.copy()
    gdf["geometry"] = gdf.geometry.make_valid()
    gdf = gdf.explode(index_parts=False)
    gdf = gdf[gdf.geom_type == "Polygon"]
    return gdf[~gdf.geometry.is_empty].reset_index(drop=True)


def fmt_fecha(ts, hora=False):
    s = f"{DIAS[ts.weekday()]} {ts:%d/%m}"
    return s + (f" {ts:%H:%M}" if hora else "")


def _col_fecha(avisos, claves):
    """Primera columna cuyo nombre contenga alguna clave y tenga fechas válidas."""
    for c in avisos.columns:
        if c == "geometry":
            continue
        if any(k in c.lower() for k in claves):
            f = pd.to_datetime(avisos[c], errors="coerce").dropna()
            if len(f):
                if getattr(f.dt, "tz", None) is not None:
                    f = f.dt.tz_convert("America/Lima").dt.tz_localize(None)
                return c, f
    return None, None


def resolver_fechas(avisos, desde=None, hasta=None):
    """Devuelve las fechas que se muestran en el video.
    - emisión: columna 'fecha' (o similar) del GeoJSON.
    - inicio/fin de validez: columnas tipo inicio/desde y fin/hasta/vigencia si existen;
      si no, inicio = emisión y fin = inicio + 24 h. Se puede forzar con --valido-desde/--valido-hasta.
    """
    c_emi, f_emi = _col_fecha(avisos, ("fecha", "emis"))
    emi = f_emi.max() if f_emi is not None else pd.Timestamp.now().normalize()
    c_ini, f_ini = _col_fecha(avisos, ("inic", "desde"))
    c_fin, f_fin = _col_fecha(
        avisos, ("fin", "hasta", "venc", "vigen", "valid", "expir")
    )
    ini = f_ini.min() if f_ini is not None else emi
    fin = f_fin.max() if f_fin is not None else ini + pd.Timedelta(hours=24)
    if desde:
        ini = pd.Timestamp(desde)
    if hasta:
        fin = pd.Timestamp(hasta)
    if fin <= ini:
        fin = ini + pd.Timedelta(hours=24)
    hora = any((t.hour or t.minute) for t in (ini, fin))
    F = {
        "emision": emi,
        "inicio": ini,
        "fin": fin,
        "rango": f"{fmt_fecha(ini, hora)} → {fmt_fecha(fin, hora)}",
        "emision_txt": fmt_fecha(emi, bool(emi.hour or emi.minute)),
        "iso": emi.strftime("%Y-%m-%d"),
    }
    print(
        f"      Fechas: emisión={F['emision_txt']} (col: {c_emi}) · "
        f"validez={F['rango']} (inicio: {c_ini or 'emisión'}, fin: {c_fin or 'inicio+24h'})"
    )
    return F
