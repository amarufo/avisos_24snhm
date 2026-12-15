from __future__ import annotations

import math

import numpy as np
import pandas as pd

from .config import (
    K_OPCIONES,
    MIN_ZONA,
    T_BASE,
    T_MAX_ZONA,
    T_MIN_COMPRIMIDO,
    T_MIN_ZONA,
    T_POR_DIST,
    ZONA_BUFFER_M,
)


def _dividir(g, n):
    """Parte g en n tiles compactos por bisección recursiva (eje más largo)."""
    if n <= 1 or len(g) <= 1:
        return [g]
    p = g.geometry.representative_point()
    eje = p.x if (p.x.max() - p.x.min()) >= (p.y.max() - p.y.min()) else p.y
    g = g.iloc[np.argsort(eje.values)]
    n1 = n // 2
    corte = min(max(int(round(len(g) * n1 / n)), 1), len(g) - 1)
    return _dividir(g.iloc[:corte], n1) + _dividir(g.iloc[corte:], n - n1)


def _trozos(g, k):
    return [g.iloc[i : i + k] for i in range(0, len(g), k)]


def agrupar_zonas(foco, K, min_zona=MIN_ZONA, buffer_m=ZONA_BUFFER_M):
    """Agrupa los distritos del detalle en zonas de a lo sumo K distritos.
    1) grupos por cercanía (buffer); 2) los grupos grandes se parten en tiles;
    3) los grupos muy chicos se funden por departamento (y luego en 'dispersos').
    Devuelve una lista de GeoDataFrames ordenados (nivel máx, tamaño), cada uno con
    columna 'num' (1..n) en orden departamento > provincia > distrito."""
    pts = foco.geometry.representative_point()
    s = foco.geometry.buffer(buffer_m)
    u = s.union_all() if hasattr(s, "union_all") else s.unary_union
    partes = list(u.geoms) if hasattr(u, "geoms") else [u]
    zonas = []
    for p in partes:
        m = pts.within(p).values
        if m.any():
            g = foco[m]
            zonas += _dividir(g, math.ceil(len(g) / K))

    grandes = [z for z in zonas if len(z) >= min_zona]
    chicas = [z for z in zonas if len(z) < min_zona]
    if chicas:
        por_dep, resto = {}, []
        for z in chicas:
            por_dep.setdefault(z["name_dep"].mode().iat[0], []).append(z)
        for dep in sorted(por_dep):
            m = pd.concat(por_dep[dep])
            (grandes if len(m) >= min_zona else resto).extend(
                _trozos(m, K) if len(m) >= min_zona else [m]
            )
        if resto:
            m = pd.concat(resto).sort_values(["name_dep", "name_prov", "name_dist"])
            grandes += _trozos(m, K)

    out = []
    for z in grandes:
        z = z.sort_values(["name_dep", "name_prov", "name_dist"]).copy()
        z["num"] = np.arange(1, len(z) + 1)
        out.append(z)
    out.sort(key=lambda z: (-int(z["nivel_max"].max()), -len(z), z["name_dep"].iat[0]))
    return out


def dur_zona(n):
    return float(np.clip(T_BASE + T_POR_DIST * n, T_MIN_ZONA, T_MAX_ZONA))


def planificar_zonas(foco, dur_fija, dur_max, k_forzado=None):
    """Elige distritos-por-zona para que el video quepa en dur_max. Si ni con el K
    más grande cabe, comprime el tiempo de cada zona (piso T_MIN_COMPRIMIDO)."""
    opciones = (k_forzado,) if k_forzado else K_OPCIONES
    for K in opciones:
        zonas = agrupar_zonas(foco, K)
        durs = [dur_zona(len(z)) for z in zonas]
        if dur_fija + sum(durs) <= dur_max:
            return zonas, durs, K
    zonas = agrupar_zonas(foco, opciones[-1])
    durs = [dur_zona(len(z)) for z in zonas]
    if not k_forzado:
        disp = max(dur_max - dur_fija, 0)
        f = disp / max(sum(durs), 1e-9)
        if f < 1:
            durs = [max(T_MIN_COMPRIMIDO, d * f) for d in durs]
    return zonas, durs, opciones[-1]
