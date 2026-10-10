"""Transcrição com faster-whisper (roda em CPU). O áudio é decodificado com ffmpeg."""
import json
import os
import subprocess

import numpy as np


def _carregar_audio(caminho, taxa=16000):
    """Decodifica qualquer áudio para PCM mono 16 kHz usando ffmpeg."""
    bruto = subprocess.run(
        ["ffmpeg", "-nostdin", "-loglevel", "error", "-i", caminho,
         "-f", "s16le", "-ac", "1", "-ar", str(taxa), "-"],
        capture_output=True, check=True,
    ).stdout
    return np.frombuffer(bruto, np.int16).astype(np.float32) / 32768.0


def transcrever(audio, modelo="small", idioma="en", cache=None):
    if cache and os.path.exists(cache):
        with open(cache, encoding="utf-8") as f:
            return json.load(f)

    from faster_whisper import WhisperModel

    model = WhisperModel(modelo, device="cpu", compute_type="int8")
    segmentos, info = model.transcribe(
        _carregar_audio(audio), language=idioma, word_timestamps=True, vad_filter=True, beam_size=2
    )
    saida = []
    for i, s in enumerate(segmentos):
        saida.append({
            "i": i,
            "inicio": round(s.start, 2),
            "fim": round(s.end, 2),
            "texto": s.text.strip(),
        })
        if i % 50 == 0:
            print(f"[whisper] {s.end/60:.1f} min transcritos", flush=True)
    if cache:
        with open(cache, "w", encoding="utf-8") as f:
            json.dump(saida, f, ensure_ascii=False)
    return saida
