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


def quadro_do_video(video, instante, destino):
    """Extrai um quadro do vídeo (para a thumbnail)."""
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{instante:.2f}", "-i", video,
                    "-frames:v", "1", "-q:v", "2", destino], check=True)
    return destino


def renderizar_video(video, inicio, fim, ass, sobreposicao, destino, vertical):
    """Corta o trecho do vídeo original, adiciona a arte (PNG transparente) e queima as legendas.
    Vertical: vídeo inteiro no meio, fundo desfocado do próprio vídeo, título em cima e legenda embaixo."""
    dur = fim - inicio
    fade = max(0.0, dur - 0.6)
    if vertical:
        imagem = (
            "[0:v]fps=30,split=2[va][vb];"
            "[va]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=24:3,"
            "eq=brightness=-0.28[bg];"
            "[vb]scale=-2:760,crop=1080:760[fg];"
            "[bg][fg]overlay=0:(H-h)/2-40[base];"
        )
    else:
        imagem = (
            "[0:v]fps=30,scale=1920:1080:force_original_aspect_ratio=decrease,"
            "pad=1920:1080:(ow-iw)/2:(oh-ih)/2,setsar=1[base];"
        )
    filtro = (
        imagem
        + f"[base][1:v]overlay=0:0,ass='{_esc(ass)}':fontsdir='{_esc(FONTES)}',format=yuv420p[v];"
        + f"[0:a]aresample=44100,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=44100,"
          f"afade=t=in:d=0.25,afade=t=out:st={fade:.2f}:d=0.6[aout]"
    )
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-ss", f"{inicio:.2f}", "-t", f"{dur:.2f}", "-i", video,
        "-i", sobreposicao,
        "-filter_complex", filtro, "-map", "[v]", "-map", "[aout]",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-r", "30",
        "-c:a", "aac", "-b:a", "160k", "-t", f"{dur:.2f}", "-movflags", "+faststart", destino,
    ]
    subprocess.run(cmd, check=True)
    return destino
