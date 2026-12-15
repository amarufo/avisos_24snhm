"""Configuración y valores predeterminados del generador de videos."""

import os
from pathlib import Path

import contextily as ctx
import matplotlib

matplotlib.use("Agg")

ROOT = Path(__file__).resolve().parent.parent
STATIC_DIR = ROOT / "data_static"
DISTRITOS_PATH = STATIC_DIR / "distritos_peru_coords_fixed_v2511.geoparquet"
ALCALDES_PATH = STATIC_DIR / "261000_directorio_alcaldes_munis.csv"
MUSICA = STATIC_DIR / "Deepening_Pressure.mp3"

WFS_URL = "https://idesep.senamhi.gob.pe/geoserver/g_prono_pp_24h/ows"
WFS_PARAMS = {
    "service": "WFS",
    "version": "1.0.0",
    "request": "GetFeature",
    "typeName": "g_prono_pp_24h:view_aviso24h",
    "maxFeatures": 1000000,
    "outputFormat": "application/json",
}

MIN_PCT_AREA = 5.0
CUENTA = "inviertepe.com"

DURACION_MAX = 75.0
DUR_NACIONAL, DUR_OUTRO, DUR_FICHA = 4.5, 3.5, 2.5
T_BASE, T_POR_DIST = 1.5, 0.12
T_MIN_ZONA, T_MAX_ZONA = 3.0, 6.0
T_MIN_COMPRIMIDO = 2.0
K_OPCIONES = (12, 18, 24, 32, 40)
MIN_ZONA = 4
ZONA_BUFFER_M = 40_000

AVISO_CORTO = "Aviso preventivo: son lluvias POSIBLES, no una certeza."
ETIQUETA_EMISION = "Emitido SENAMHI"

W, H = 1080, 1920
MAP_H = 1248
MAP_H_TILE = 1060
TILE_TOP_PX, TILE_BOT_PX = 235, MAP_H_TILE - 110
FPS = 15
DPI = 100
FADE = 0.3
FONT_MIN_ETIQ, FONT_MAX_ETIQ, FONT_NUM = 20, 38, 24

NIVEL_NOMBRE = {1: "Moderada", 2: "Fuerte", 3: "Extrema"}
PELIGRO = {
    1: "Pronóstico de precipitaciones acumuladas en 24 horas de intensidad moderada.",
    2: "Pronóstico de precipitaciones acumuladas en 24 horas de intensidad fuerte y pueden "
    "producir aniegos e inundaciones pluviales.",
    3: "Pronóstico de precipitaciones acumuladas en 24 horas de intensidad extrema y pueden "
    "producir inundaciones pluviales. Presenta fenómenos asociados como descargas eléctricas, "
    "vientos fuertes y granizo.",
}
RECOMENDACION = {
    1: "Tomar precauciones y seguir los avisos oficiales.",
    2: "Proteger sus bienes de las lluvias, granizo, rayos, vientos fuertes e inundaciones. Seguir los avisos oficiales.",
    3: "Evitar actividades en zonas expuestas. Proteger sus bienes de las lluvias, granizo, rayos, vientos fuertes e inundaciones. Seguir los avisos oficiales.",
}

NIVEL_COLOR = {1: "#fbbf24", 2: "#f97316", 3: "#dc2626"}
BG = (91, 20, 20)
AMBAR = (252, 211, 77)
SATELITE = ctx.providers.Esri.WorldImagery
CRS_EQ_AREA = (
    "+proj=aea +lat_1=-5 +lat_2=-15 +lat_0=-9.5 +lon_0=-75 +datum=WGS84 +units=m"
)

_MPL_FONTS = os.path.join(matplotlib.get_data_path(), "fonts", "ttf")
FONT_BOLD = os.path.join(_MPL_FONTS, "DejaVuSans-Bold.ttf")
FONT_REG = os.path.join(_MPL_FONTS, "DejaVuSans.ttf")
DIAS = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"]
