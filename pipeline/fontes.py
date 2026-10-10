"""Monitoramento dos podcasts (RSS) e escolha do próximo episódio."""
import datetime as dt
import json
import os
import time

import feedparser
import requests

UA = "Mozilla/5.0 (canal-ciencia bot; +https://github.com)"


def carregar_estado(caminho):
    if os.path.exists(caminho):
        with open(caminho, encoding="utf-8") as f:
            return json.load(f)
    return {"processados": {}, "ultima_fonte": None, "publicacoes": []}


def salvar_estado(caminho, estado):
    with open(caminho, "w", encoding="utf-8") as f:
        json.dump(estado, f, ensure_ascii=False, indent=2)


def _duracao(entry):
    d = entry.get("itunes_duration") or ""
    try:
        if ":" in d:
            seg = 0
            for p in d.split(":"):
                seg = seg * 60 + int(float(p))
            return seg
        return int(float(d))
    except ValueError:
        return 0


def _audio(entry):
    for enc in entry.get("enclosures", []):
        href = enc.get("href", "")
        if "audio" in enc.get("type", "") or href.split("?")[0].endswith((".mp3", ".m4a")):
            return href
    return None


def listar_episodios(cfg):
    episodios = []
    for fonte in cfg["fontes"]:
        try:
            r = requests.get(fonte["rss"], headers={"User-Agent": UA}, timeout=60)
            r.raise_for_status()
            feed = feedparser.parse(r.content)
        except Exception as e:  # uma fonte fora do ar não derruba o dia
            print(f"[fontes] falha ao ler {fonte['nome']}: {e}")
            continue
        for e in feed.entries:
            audio = _audio(e)
            if not audio:
                continue
            pub = e.get("published_parsed")
            episodios.append({
                "guid": e.get("id") or e.get("link") or audio,
                "titulo": e.get("title", "").strip(),
                "link": e.get("link", ""),
                "resumo": e.get("summary", "")[:1500],
                "audio": audio,
                "duracao": _duracao(e),
                "publicado": time.strftime("%Y-%m-%d", pub) if pub else "",
                "fonte": fonte,
            })
    return episodios


def proximo_episodio(cfg, estado):
    """Prioriza episódios novos (últimos 21 dias); senão, usa o acervo,
    alternando entre as fontes."""
    eps = [e for e in listar_episodios(cfg)
           if e["guid"] not in estado["processados"]
           and (e["duracao"] == 0 or e["duracao"] >= 12 * 60)]
    if not eps:
        return None
    eps.sort(key=lambda e: e["publicado"], reverse=True)
    limite = (dt.date.today() - dt.timedelta(days=21)).isoformat()
    novos = [e for e in eps if e["publicado"] >= limite]
    if novos:
        return novos[0]
    outras = [e for e in eps if e["fonte"]["nome"] != estado.get("ultima_fonte")]
    return (outras or eps)[0]


def baixar(url, destino):
    with requests.get(url, headers={"User-Agent": UA}, stream=True, timeout=120) as r:
        r.raise_for_status()
        with open(destino, "wb") as f:
            for bloco in r.iter_content(1 << 20):
                f.write(bloco)
    return destino
