"""Montagem dos vídeos com ffmpeg: fundo + onda sonora animada + legendas."""
import os
import subprocess

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONTES = os.path.join(RAIZ, "assets", "fonts")


def _esc(p):
    return p.replace("\\", "/").replace(":", r"\:").replace("'", r"\'")


def renderizar(quadro, audio, inicio, fim, ass, destino, vertical):
    dur = fim - inicio
    if vertical:
        fps, wave, pos = 30, "940x120", "70:1275"
    else:
        fps, wave, pos = 24, "560x90", "(W-560)/2:40"
    fade = max(0.0, dur - 0.6)
    filtro = (
        f"[1:a]aresample=44100,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=44100,asplit=2[a1][a2];"
        f"[a1]aformat=channel_layouts=mono,showwaves=s={wave}:mode=cline:rate={fps}:colors=white:scale=sqrt:draw=full,"
        f"format=rgba[wv];"
        f"[a2]afade=t=in:d=0.25,afade=t=out:st={fade:.2f}:d=0.6[aout];"
        f"[0:v][wv]overlay={pos}:shortest=1,ass='{_esc(ass)}':fontsdir='{_esc(FONTES)}',format=yuv420p[v]"
    )
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-loop", "1", "-framerate", str(fps), "-i", quadro,
        "-ss", f"{inicio:.2f}", "-t", f"{dur:.2f}", "-i", audio,
        "-filter_complex", filtro, "-map", "[v]", "-map", "[aout]",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-r", str(fps),
        "-c:a", "aac", "-b:a", "160k", "-t", f"{dur:.2f}", "-movflags", "+faststart", destino,
    ]
    subprocess.run(cmd, check=True)
    return destino
