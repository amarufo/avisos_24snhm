# Avisos de lluvias intensas (SENAMHI) - Perú

Dashboard (Dash + Plotly) con los avisos de precipitación de 24 h de SENAMHI cruzados con
población (INEI Censos 2025), geometrías distritales, riesgo FEN / movimientos en masa y
contacto municipal (RENAMU). 

Autor: Wilbert Amaru Fernandez Olmedo · <https://inviertepe.com>

## Generar video de avisos de lluvia

El generador modular mantiene `avisos_lluvia_v4.py` como punto de entrada:

```bash
python avisos_lluvia_v4.py
python avisos_lluvia_v4.py --duracion-max 60 --top 5
python avisos_lluvia_v4.py --no-descargar --geojson data/avisos.geojson
```