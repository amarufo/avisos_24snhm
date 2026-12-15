from __future__ import annotations

import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
import geopandas as gpd
import contextily as ctx
from matplotlib.colors import to_rgba
from PIL import Image

from .config import (
    DPI,
    FONT_MAX_ETIQ,
    FONT_MIN_ETIQ,
    FONT_NUM,
    MAP_H,
    SATELITE,
    W,
)
from .utils import color_nivel


def fit_extent(bounds, aspect, pad=1.15, min_w=0.0):
    minx, miny, maxx, maxy = bounds
    cx, cy = (minx + maxx) / 2, (miny + maxy) / 2
    w = max((maxx - minx) * pad, min_w)
    h = max((maxy - miny) * pad, min_w / aspect)
    if w / h > aspect:
        h = w / aspect
    else:
        w = h * aspect
    return cx - w / 2, cx + w / 2, cy - h / 2, cy + h / 2


def extent_banda(bounds, alto, top_px, bot_px, pad=1.2, min_w=45_000):
    """Extent del mapa (de alto 'alto' px) tal que 'bounds' quede centrado en la
    banda visible [top_px, bot_px] (fuera de los degradados de cabecera y panel)."""
    ex0, ex1, ey0, ey1 = fit_extent(bounds, W / (bot_px - top_px), pad=pad, min_w=min_w)
    s = (ex1 - ex0) / W  # unidades de mapa por píxel
    cy_banda = (ey0 + ey1) / 2
    y_top = cy_banda + (top_px + bot_px) / 2 * s
    return ex0, ex1, y_top - alto * s, y_top


def dibujar_etiquetas(ax, gdf, extent, alto, col="name_dist", num_col=None, y_lim=None):
    """Escribe el nombre de cada distrito DENTRO de su polígono cuando cabe con
    tamaño legible en celular (FONT_MIN_ETIQ). Los que no caben (o se superponen)
    reciben un número (columna num_col) que se busca en la lista del panel."""
    x0, x1, y0, y1 = extent
    ppu = W / (x1 - x0)  # píxeles por unidad de mapa
    ymin, ymax = y_lim if y_lim else (0, alto)
    g = gdf.copy()
    g["_a"] = g.geometry.area
    g = g.sort_values("_a", ascending=False)
    colocadas, nombres, numeros = [], 0, 0
    pendientes = []

    def choca(caja):
        return any(
            not (caja[2] < c[0] or caja[0] > c[2] or caja[3] < c[1] or caja[1] > c[3])
            for c in colocadas
        )

    for _, r in g.iterrows():
        geom = r.geometry
        minx, miny, maxx, maxy = geom.bounds
        bw, bh = (maxx - minx) * ppu * 0.8, (maxy - miny) * ppu * 0.8
        p = geom.representative_point()
        px, py = (p.x - x0) * ppu, alto - (p.y - y0) * ppu
        if not (0 <= px <= W and ymin <= py <= ymax):
            continue
        nombre = str(r[col]).title()
        opciones = [(nombre, 1)]
        if " " in nombre:
            pal = nombre.split()
            cortes = [
                (" ".join(pal[:i]), " ".join(pal[i:])) for i in range(1, len(pal))
            ]
            a, b = min(cortes, key=lambda c: max(len(c[0]), len(c[1])))
            opciones.append((a + "\n" + b, 2))
        mejor = None
        for txt, nl in opciones:
            ml = max(len(s) for s in txt.split("\n"))
            fpx = min(bw / (ml * 0.62), bh / (nl * 1.25), FONT_MAX_ETIQ)
            if mejor is None or fpx > mejor[0]:
                mejor = (fpx, txt, nl, ml)
        fpx, txt, nl, ml = mejor
        if fpx >= FONT_MIN_ETIQ:
            w, h = ml * 0.62 * fpx, nl * 1.25 * fpx
            caja = (px - w / 2, py - h / 2, px + w / 2, py + h / 2)
            if not choca(caja):
                colocadas.append(caja)
                nombres += 1
                ax.text(
                    p.x,
                    p.y,
                    txt,
                    ha="center",
                    va="center",
                    fontsize=fpx * 72 / DPI,
                    fontweight="bold",
                    color="white",
                    linespacing=1.05,
                    zorder=10,
                    path_effects=[pe.withStroke(linewidth=3, foreground="black")],
                )
                continue
        pendientes.append((r, p, px, py))

    if num_col:
        d = FONT_NUM * 1.5
        for r, p, px, py in pendientes:
            caja = (px - d / 2, py - d / 2, px + d / 2, py + d / 2)
            if choca(caja):
                caja = (
                    px - d / 2,
                    py - d / 2,
                    px + d / 2,
                    py + d / 2,
                )  # se dibuja igual
            colocadas.append(caja)
            numeros += 1
            ax.text(
                p.x,
                p.y,
                str(int(r[num_col])),
                ha="center",
                va="center",
                fontsize=FONT_NUM * 72 / DPI,
                fontweight="bold",
                color="white",
                zorder=11,
                bbox=dict(boxstyle="circle,pad=0.25", fc="#0e7490", ec="white", lw=1.6),
            )
    return nombres, numeros


def render_mapa(
    ruta,
    extent,
    avisos_w,
    lineas=None,
    lw_lineas=0.6,
    resaltar=None,
    marcadores=None,
    alto=MAP_H,
    etiquetas=None,
    num_col=None,
    y_lim=None,
    grosor=1.0,
):
    fig = plt.figure(figsize=(W / DPI, alto / DPI), dpi=DPI, facecolor="#5b1414")
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_axis_off()
    x0, x1, y0, y1 = extent
    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)
    try:
        ctx.add_basemap(ax, source=SATELITE, crs="EPSG:3857", attribution=False)
    except Exception as e:
        print(f"      ⚠ sin imagen satelital ({type(e).__name__}); fondo liso.")
        ax.set_facecolor("#3f3f46")
    for n, g in avisos_w.groupby("nivel_num"):
        if len(g):
            c = color_nivel(n)
            g.plot(
                ax=ax,
                facecolor=to_rgba(c, 0.42),
                edgecolor=to_rgba(c, 0.95),
                linewidth=1.0,
                zorder=3,
            )
    if lineas is not None and len(lineas):
        lineas.boundary.plot(
            ax=ax, color="white", linewidth=lw_lineas, alpha=0.65, zorder=4
        )
    if resaltar is not None and len(resaltar):
        resaltar.boundary.plot(ax=ax, color="black", linewidth=6.5 * grosor, zorder=5)
        resaltar.boundary.plot(ax=ax, color="#00e5ff", linewidth=3.2 * grosor, zorder=6)
    for x, y, etiqueta, col in marcadores or []:
        ax.text(
            x,
            y,
            str(etiqueta),
            ha="center",
            va="center",
            fontsize=20,
            fontweight="bold",
            color="white",
            zorder=9,
            bbox=dict(boxstyle="circle,pad=0.25", fc=col, ec="white", lw=2),
        )
    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)
    if etiquetas is not None and len(etiquetas):
        n_nom, n_num = dibujar_etiquetas(
            ax, etiquetas, (x0, x1, y0, y1), alto, num_col=num_col, y_lim=y_lim
        )
        print(
            f"      etiquetas: {n_nom} con nombre + {n_num} con número / {len(etiquetas)} distritos"
        )
    fig.savefig(ruta, dpi=DPI, facecolor=fig.get_facecolor())
    plt.close(fig)
    return Image.open(ruta).convert("RGB")
