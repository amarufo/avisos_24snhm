"""Punto de entrada compatible para generar videos de avisos de lluvia.

Los módulos de implementación están en :mod:`avisos_lluvia`. Los insumos
locales predeterminados se leen desde ``data_static/``.
"""

from avisos_lluvia.cli import main


if __name__ == "__main__":
    main()
