"""Vídeos da NASA Image and Video Library (domínio público): entrevistas filmadas,
NASA Science Live, coletivas das tripulações etc. Prioridade sobre os podcasts de áudio."""
import json
import re
import subprocess
import os

import requests

from . import fontes

API = "https://images-api.nasa.gov"
DIREITOS = re.compile(r"copyright|©|courtesy of|all rights reserved|used with permission", re.I)
FONTE_VIDEO = {
    "nome": "NASA",
    "credito": "Vídeo: NASA",
    "licenca": "Domínio público (NASA Image and Video Library)",
    "idioma": "en",
}


def _get(url, **params):
    r = requests.get(url, params=params, headers={"User-Agent": fontes.UA}, timeout=60)
    r.raise_for_status()
    return r.json()


def _buscar(q, ano):
    j = _get(f"{API}/search", q=q, media_type="video", year_start=ano, page_size=100)
    itens = []
    for it in j["collection"]["items"]:
        d = it["data"][0]
        itens.append({"id": d["nasa_id"], "titulo": d.get("title", "").strip(),
                      "descricao": d.get("description", "") or "", "data": d.get("date_created", "")[:10]})
    return itens


def _mp4(nasa_id):
    hrefs = [i["href"] for i in _get(f"{API}/asset/{requests.utils.quote(nasa_id)}")["collection"]["items"]]
    hrefs = [h.replace("http://", "https://") for h in hrefs]
    for suf in ("~large.mp4", "~medium.mp4", "~orig.mp4"):
        for h in hrefs:
            if h.endswith(suf):
                return h
    return None


def duracao(arquivo):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", arquivo],
                         capture_output=True, text=True, check=True).stdout
    return float(json.loads(out)["format"]["duration"])


def candidatos(cfg, estado):
    """Lista vídeos ainda não usados, alternando o tipo de busca a cada dia."""
    vc = cfg["videos"]
    buscas = list(vc["buscas"])
    ult = estado.get("ultima_busca")
    if ult in buscas:  # começa pela busca seguinte à usada da última vez
        k = buscas.index(ult) + 1
        buscas = buscas[k:] + buscas[:k]
    bloq = re.compile(vc.get("bloquear_titulos", r"$^"), re.I)
    vistos = set(estado.get("processados", {})) | set(estado.get("descartados", []))
    saida = []
    for q in buscas:
        try:
            itens = _buscar(q, vc.get("ano_minimo", 2023))
        except Exception as e:
            print(f"[videos] busca '{q}' falhou: {e}", flush=True)
            continue
        itens.sort(key=lambda i: i["data"], reverse=True)
        for i in itens:
            guid = "nasa-video:" + i["id"]
            if guid in vistos or bloq.search(i["titulo"]) or DIREITOS.search(i["descricao"]):
                continue
            vistos.add(guid)
            saida.append({**i, "guid": guid, "busca": q})
    return saida


def proximo(cfg, estado, pasta, transcrever, tentativas=4):
    """Baixa e transcreve o próximo vídeo bom. Devolve (episodio, segmentos) ou (None, None)."""
    vc = cfg["videos"]
    feitos = 0
    for c in candidatos(cfg, estado):
        if feitos >= tentativas:
            break
        try:
            url = _mp4(c["id"])
            if not url:
                raise ValueError("sem mp4")
            print(f"[videos] tentando: {c['titulo']} ({c['data']})", flush=True)
            feitos += 1
            arq = fontes.baixar(url, os.path.join(pasta, f"video_{feitos}.mp4"))
            dur = duracao(arq)
            if dur < vc.get("minutos_min", 12) * 60:
                raise ValueError(f"curto demais ({dur/60:.1f} min)")
            segs = transcrever(arq, os.path.join(pasta, f"transcricao_{feitos}.json"))
            palavras = sum(len(s["texto"].split()) for s in segs)
            if palavras < dur / 60 * 60:  # menos de ~60 palavras/min = pouca conversa
                raise ValueError(f"pouca fala ({palavras} palavras)")
        except Exception as e:
            print(f"[videos] descartado {c['id']}: {e}", flush=True)
            estado.setdefault("descartados", []).append(c["guid"])
            continue
        estado["ultima_busca"] = c["busca"]
        ep = {"tipo": "video", "guid": c["guid"], "titulo": c["titulo"],
              "link": f"https://images.nasa.gov/details/{requests.utils.quote(c['id'])}",
              "resumo": c["descricao"][:1500], "fonte": FONTE_VIDEO, "audio": arq, "video": arq}
        return ep, segs
    return None, None
