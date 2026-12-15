from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import imageio.v2 as imageio
import numpy as np
from PIL import Image

from .config import FADE, FPS, NIVEL_NOMBRE


def escribir_video(escenas, salida):
    with imageio.get_writer(
        str(salida),
        format="FFMPEG",
        mode="I",
        fps=FPS,
        codec="libx264",
        quality=8,
        pixelformat="yuv420p",
        macro_block_size=1,
        ffmpeg_params=["-preset", "medium", "-movflags", "+faststart"],
    ) as wr:
        for i, (dur, fn) in enumerate(escenas):
            n = int(round(dur * FPS))
            prev = escenas[i - 1][1](escenas[i - 1][0] - 1 / FPS) if i else None
            for k in range(n):
                t = k / FPS
                img = fn(t)
                if prev is not None and t < FADE:
                    img = Image.blend(prev, img, t / FADE)
                wr.append_data(np.asarray(img))


def agregar_musica(video, musica):
    import imageio_ffmpeg

    tmp = video.with_suffix(".tmp.mp4")
    cmd = [
        imageio_ffmpeg.get_ffmpeg_exe(),
        "-y",
        "-i",
        str(video),
        "-stream_loop",
        "-1",
        "-i",
        str(musica),
        "-map",
        "0:v",
        "-map",
        "1:a",
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-shortest",
        str(tmp),
    ]
    subprocess.run(
        cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    shutil.move(str(tmp), str(video))


def armar_caption(afect, n_max, c_max, F):
    lineas = [
        f"⚠️ AVISO de posibles lluvias intensas · VÁLIDO {F['rango']} (próximas 24 h) · SENAMHI",
        f"Emitido: {F['emision_txt']}",
        "",
        "Es un aviso preventivo: las lluvias podrían ocurrir; no es una certeza ni un vaticinio.",
        "",
        f"Nivel {n_max} ({NIVEL_NOMBRE[n_max]}): {c_max} distritos",
    ]
    mx = afect[afect["nivel_max"] == n_max].sort_values(
        ["name_dep", "name_prov", "name_dist"]
    )
    largo = sum(len(x) + 1 for x in lineas)
    for dep, g in mx.groupby("name_dep"):
        ln = f"• {str(dep).title()}: " + ", ".join(
            str(x).title() for x in g["name_dist"]
        )
        if largo + len(ln) > 1700:
            lineas.append("• …y más distritos en el video")
            break
        lineas.append(ln)
        largo += len(ln) + 1
    lineas += [
        "",
        "¡Exige a tu alcalde un plan de acción ante las lluvias!",
        "Mantente informado y sigue las indicaciones de INDECI.",
        "#SENAMHI #Lluvias #Peru #AlertaClimatica #INDECI",
    ]
    return "\n".join(lineas)
