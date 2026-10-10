"""Transcrição com timestamps por palavra (faster-whisper, roda em CPU)."""
import json
import os


def transcrever(audio, modelo="small", idioma="en", cache=None):
    if cache and os.path.exists(cache):
        with open(cache, encoding="utf-8") as f:
            return json.load(f)

    from faster_whisper import WhisperModel

    model = WhisperModel(modelo, device="cpu", compute_type="int8")
    segmentos, info = model.transcribe(
        audio, language=idioma, word_timestamps=True, vad_filter=True, beam_size=2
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
            print(f"[whisper] {s.end/60:.1f} min transcritos")
    if cache:
        with open(cache, "w", encoding="utf-8") as f:
            json.dump(saida, f, ensure_ascii=False)
    return saida
