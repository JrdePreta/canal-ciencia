"""Rotina diária: escolhe episódio -> transcreve -> vídeo longo (recorte legendado) + Shorts -> agenda no YouTube.

Shorts (config.yaml, shorts.modo):
  "3d"      animações 3D originais narradas em português (kit3d/), com ideias tiradas do episódio
  "recorte" trechos do próprio episódio, legendados (modo antigo)

Etapas (o GitHub Actions roda cada uma numa máquina; no seu PC, sem --etapa, roda tudo em sequência):
  --etapa preparar      episódio, transcrição, vídeo longo, roteiros + vozes + storyboards dos Shorts 3D
  --etapa render-short  --short shortN: renderiza um Short 3D (demora; o Actions roda os 5 em paralelo)
  --etapa publicar      junta o que ficou pronto e agenda no YouTube

Uso:
  python -m pipeline.main                         # tudo, com upload
  python -m pipeline.main --sem-upload            # gera tudo em saida/ sem publicar
  python -m pipeline.main --audio x.mp3 --transcricao t.json --plano-simulado --sem-upload   # teste offline
"""
import argparse
import datetime as dt
import json
import os
import sys

import yaml

from . import arte, cerebro, fontes, imagens, legendas, render, transcricao, videos_nasa

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def mmss(t):
    m, s = divmod(int(t), 60)
    return f"{m:02d}:{s:02d}"


def descricao(cfg, ep, trecho, ini, fim, img, curto):
    f = ep["fonte"]
    linhas = [trecho["descricao"], ""]
    tipo = "vídeo" if ep.get("tipo") == "video" else "episódio"
    linhas.append(f"Trecho do {tipo} \"{ep['titulo']}\" ({f['nome']}), de {mmss(ini)} a {mmss(fim)}.")
    if ep.get("link"):
        linhas.append(f"{tipo.capitalize()} completo (em inglês): {ep['link']}")
    linhas.append(f"{f['credito']}. Licença: {f['licenca']}.")
    if img.get("nasa_id"):
        linhas.append(f"Imagem: NASA Image Library ({img['nasa_id']}), domínio público.")
    linhas += ["", cfg["canal"]["aviso"], ""]
    linhas.append(" ".join("#" + t.replace(" ", "") for t in (["Shorts"] if curto else []) + trecho["tags"][:4]))
    return "\n".join(linhas)


def descricao_3d(cfg, ep, pauta, segs):
    """Descrição de um Short animado: o que ele explica, de onde vem a informação e como foi feito."""
    f = ep["fonte"]
    tipo = "vídeo" if ep.get("tipo") == "video" else "episódio"
    linhas = [pauta["descricao"], ""]
    linhas.append(f"Animação original do canal, baseada no {tipo} \"{ep['titulo']}\" ({f['nome']}).")
    if pauta.get("segmentos") and segs:
        ini = segs[pauta["segmentos"][0]]["inicio"]
        fim = segs[pauta["segmentos"][-1]]["fim"]
        linhas.append(f"O assunto aparece no {tipo} entre {mmss(ini)} e {mmss(fim)}.")
    if ep.get("link"):
        linhas.append(f"{tipo.capitalize()} completo (em inglês): {ep['link']}")
    linhas.append(f"{f['credito']}. Licença: {f['licenca']}.")
    linhas.append("Narração com voz sintética; roteiro e animação 3D feitos pelo canal.")
    linhas += ["", cfg["canal"]["aviso"].split(". ")[0].rstrip(".") + ".", ""]
    linhas.append(" ".join("#" + t.replace(" ", "") for t in ["Shorts"] + pauta["tags"][:4]))
    return "\n".join(linhas)


def descricao_longo3d(cfg, ep, roteiro, segs):
    """Descrição do vídeo longo animado (os capítulos com minuto entram na hora de publicar)."""
    f = ep["fonte"]
    tipo = "vídeo" if ep.get("tipo") == "video" else "episódio"
    linhas = [roteiro["descricao"], "", "{CAPITULOS}", ""]
    linhas.append(f"Animação original do canal, baseada no {tipo} \"{ep['titulo']}\" ({f['nome']}).")
    if ep.get("link"):
        linhas.append(f"{tipo.capitalize()} completo (em inglês): {ep['link']}")
    linhas.append(f"{f['credito']}. Licença: {f['licenca']}.")
    linhas.append("Narração com voz sintética; roteiro e animação 3D feitos pelo canal.")
    linhas += ["", cfg["canal"]["aviso"].split(". ")[0].rstrip(".") + ".", ""]
    linhas.append(" ".join("#" + t.replace(" ", "") for t in roteiro["tags"][:5]))
    return "\n".join(linhas)


def _duracao_mp4(caminho):
    import subprocess
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", caminho],
                       capture_output=True, text=True)
    return float(r.stdout.strip() or 0)


def montar_longo(pasta, it):
    """Junta os capítulos renderizados num vídeo só e escreve os capítulos (com minuto) na descrição."""
    import subprocess
    caps = [c for c in it["capitulos"] if os.path.exists(os.path.join(pasta, c["video"]))]
    faltam = [c["nome"] for c in it["capitulos"] if c not in caps]
    if faltam:
        print(f"[longo] capítulos que não ficaram prontos: {', '.join(faltam)}", flush=True)
    if len(caps) < max(3, int(len(it["capitulos"]) * 0.6)):
        print("[longo] capítulos de menos; o vídeo longo não sai hoje.", flush=True)
        return None
    lista = os.path.join(pasta, "capitulos.txt")
    with open(lista, "w", encoding="utf-8") as f:
        for c in caps:
            f.write(f"file '{os.path.abspath(os.path.join(pasta, c['video']))}'\n")
    destino = os.path.join(pasta, it["video"])
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lista,
                    "-c", "copy", "-movflags", "+faststart", destino], check=True)
    t, marcas = 0.0, []
    for c in caps:
        marcas.append(f"{mmss(t)} {c['titulo']}")
        t += _duracao_mp4(os.path.join(pasta, c["video"]))
    it["descricao"] = it["descricao"].replace("{CAPITULOS}", "Capítulos:\n" + "\n".join(marcas))
    it["duracao"] = round(t, 1)
    print(f"[longo] {len(caps)} capítulos, {t / 60:.1f} min -> {destino}", flush=True)
    return it


def _cfg():
    with open(os.path.join(RAIZ, "config.yaml"), encoding="utf-8") as f:
        return yaml.safe_load(f)


def _pasta(hoje):
    p = os.path.join(RAIZ, "saida", hoje)
    os.makedirs(p, exist_ok=True)
    return p


def _hoje():
    return os.environ.get("DATA_LOTE") or dt.datetime.now().strftime("%Y-%m-%d")


DIAS_SEMANA = ["segunda", "terca", "quarta", "quinta", "sexta", "sabado", "domingo"]


def _dia_alvo(estado, hoje):
    """Dia em que este lote vai ao ar: hoje, ou o dia seguinte ao último já agendado."""
    d = dt.date.fromisoformat(hoje)
    ultimo = estado.get("ultimo_dia_agendado")
    if ultimo and dt.date.fromisoformat(ultimo) >= d:
        d = dt.date.fromisoformat(ultimo) + dt.timedelta(days=1)
    return d


def _dia_de_longo(cfg, estado, hoje):
    dias = [x.lower().replace("ç", "c").replace("á", "a") for x in cfg["video_longo"].get("dias", DIAS_SEMANA)]
    return DIAS_SEMANA[_dia_alvo(estado, hoje).weekday()] in dias


def pedacos_de(itens, seg):
    """Lista de pedaços para o render em paralelo: 'nome@i' (cada um com `seg` segundos)."""
    import math
    out = []
    for it in itens:
        for p in it.get("capitulos", [it]) if (it.get("capitulos") or it.get("projeto")) else []:
            n = max(1, math.ceil(p["duracao_render"] / seg))
            out += [f"{p['nome']}@{i}" for i in range(n)]
    return out


def montar_de_pedacos(pasta, p, seg):
    """Junta os pedaços renderizados de um projeto (sem som) e põe a narração inteira por cima."""
    import math
    import subprocess
    n = max(1, math.ceil(p["duracao_render"] / seg))
    arqs = [os.path.join(pasta, "pedacos", f"{p['nome']}@{i}.mp4") for i in range(n)]
    faltam = [os.path.basename(x) for x in arqs if not os.path.exists(x)]
    if faltam:
        print(f"[montar] {p['nome']}: faltam pedaços {', '.join(faltam)}", flush=True)
        return None
    lista = os.path.join(pasta, "pedacos", f"{p['nome']}.txt")
    with open(lista, "w", encoding="utf-8") as f:
        for x in arqs:
            f.write(f"file '{os.path.abspath(x)}'\n")
    audio = os.path.join(RAIZ, "kit3d", p["projeto"], "narracao.wav")
    destino = os.path.join(pasta, p["video"])
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lista, "-i", audio,
                    "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-af", "apad",
                    "-t", f"{p['duracao_render']:.3f}", "-movflags", "+faststart", destino], check=True)
    return destino


def _saida_github(**kv):
    """Repassa valores para os próximos passos do GitHub Actions."""
    arq = os.environ.get("GITHUB_OUTPUT")
    if arq:
        with open(arq, "a", encoding="utf-8") as f:
            for k, v in kv.items():
                f.write(f"{k}={v}\n")


def _conectar_youtube():
    from . import youtube
    return youtube.servico(os.environ["YT_CLIENT_ID"], os.environ["YT_CLIENT_SECRET"], os.environ["YT_REFRESH_TOKEN"])


def _marcar_ja_publicados(yt, cfg, estado):
    """Lê as descrições dos vídeos do canal e marca como usadas as fontes que já viraram vídeo,
    mesmo que o estado.json não tenha registrado (ex.: uma execução que caiu no meio da publicação)."""
    import re
    import urllib.parse
    links = set()
    try:
        up = yt.channels().list(part="contentDetails", mine=True).execute()["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
        tok = None
        for _ in range(40):
            r = yt.playlistItems().list(part="snippet", playlistId=up, maxResults=50, pageToken=tok).execute()
            for i in r.get("items", []):
                links.update(l.rstrip(").,;") for l in re.findall(r"https?://\S+", i["snippet"].get("description", "")))
            tok = r.get("nextPageToken")
            if not tok:
                break
    except Exception as e:
        print(f"[canal] não consegui ler os vídeos do canal: {e}", flush=True)
        return
    n = 0
    descartados = estado.setdefault("descartados", [])
    for l in links:
        m = re.match(r"https://images\.nasa\.gov/details/(.+)", l)
        if m:
            g = "nasa-video:" + urllib.parse.unquote(m.group(1))
            if g not in estado["processados"] and g not in descartados:
                descartados.append(g)
                n += 1
    try:
        for e in fontes.listar_episodios(cfg):
            if e.get("link") and e["link"] in links and e["guid"] not in estado["processados"]:
                estado["processados"][e["guid"]] = {"data": "", "titulo": e["titulo"], "fonte": e["fonte"]["nome"],
                                                    "videos": [], "sem_upload": False}
                n += 1
    except Exception as e:
        print(f"[canal] não consegui conferir os podcasts: {e}", flush=True)
    print(f"[canal] {len(links)} links nas descrições do canal; {n} fonte(s) já publicada(s) marcada(s) como usada(s).", flush=True)


# ============================================================ 1. preparar
def preparar(a, cfg, hoje):
    estado_path = os.path.join(RAIZ, "estado.json")
    estado = fontes.carregar_estado(estado_path)
    pasta = _pasta(hoje)
    modo3d = cfg["shorts"].get("modo", "recorte") == "3d"
    longo3d = cfg["video_longo"].get("modo", "recorte") == "3d"

    # Execução agendada de reserva: se o lote de hoje já foi feito, não faz de novo
    if os.environ.get("GITHUB_EVENT_NAME") == "schedule" and any(
            p.get("data") == hoje and not p.get("sem_upload") for p in estado.get("processados", {}).values()):
        print("Lote de hoje já foi gerado e agendado. Nada a fazer.", flush=True)
        _saida_github(continuar="false", shorts="[]")
        return None

    # Confere o acesso ao YouTube logo no início (falha rápido se o token estiver inválido)
    if not a.sem_upload:
        yt = _conectar_youtube()
        canal = yt.channels().list(part="snippet", mine=True).execute()["items"][0]["snippet"]["title"]
        print(f"[youtube] conectado ao canal: {canal}", flush=True)
        _marcar_ja_publicados(yt, cfg, estado)

    # 1. Episódio — prioridade para vídeos (pessoas filmadas); podcast de áudio é o plano B
    segs = None
    if a.audio:
        ep = {"guid": f"teste-{hoje}", "titulo": "Episódio de teste", "link": "", "resumo": "",
              "fonte": cfg["fontes"][0], "audio": a.audio}
        if a.video:
            ep.update({"tipo": "video", "video": a.audio, "fonte": videos_nasa.FONTE_VIDEO})
        audio = a.audio
    else:
        ep = None
        if cfg.get("videos", {}).get("ativo"):
            ep, segs = videos_nasa.proximo(
                cfg, estado, pasta,
                lambda arq, cache: transcricao.transcrever(arq, cfg["modelos"]["whisper"], "en", cache=cache))
            if not ep:
                print("[videos] nenhum vídeo adequado hoje; usando podcast.", flush=True)
        if not ep:
            ep = fontes.proximo_episodio(cfg, estado)
            if not ep:
                print("Nenhum episódio novo ou no acervo. Nada a fazer hoje.")
                _saida_github(continuar="false", shorts="[]")
                return None
            ep["audio"] = fontes.baixar(ep["audio"], os.path.join(pasta, "episodio.mp3"))
        print(f"[episódio] {ep['titulo']} — {ep['fonte']['nome']}", flush=True)
        audio = ep["audio"]

    # 2. Transcrição
    if segs is None:
        segs = transcricao.transcrever(audio, cfg["modelos"]["whisper"], ep["fonte"].get("idioma", "en"),
                                       cache=a.transcricao or os.path.join(pasta, "transcricao.json"))
    print(f"[transcrição] {len(segs)} segmentos")

    # 3. Curadoria (só para o que é recorte do episódio)
    chave = cerebro.chave_api(cfg, os.environ)
    if not a.plano_simulado and not chave:
        sys.exit("Chave da IA não definida (GEMINI_API_KEY ou ANTHROPIC_API_KEY).")
    plano = {"video_longo": None, "shorts": []}
    if not (longo3d and modo3d):
        plano = cerebro.plano_simulado(segs, cfg) if a.plano_simulado else cerebro.planejar(segs, ep, cfg, chave)
        if modo3d:
            plano["shorts"] = []
        if longo3d:
            plano["video_longo"] = None
        with open(os.path.join(pasta, "plano.json"), "w", encoding="utf-8") as f:
            json.dump(plano, f, ensure_ascii=False, indent=2)

    # 4. Tradução (cada segmento usado é traduzido uma vez)
    usados = sorted({i for t in [plano["video_longo"], *plano["shorts"]] if t
                     for i in range(t["seg_inicio"], t["seg_fim"] + 1)})
    if a.plano_simulado or not usados:
        trad = {i: segs[i]["texto"] for i in usados}
    else:
        pt = cerebro.traduzir([segs[i]["texto"] for i in usados], cfg, chave,
                              contexto=f"{ep['titulo']} ({ep['fonte']['nome']})")
        trad = dict(zip(usados, pt))

    # 5. Renderização do vídeo longo (e dos Shorts no modo "recorte")
    handle = cfg["canal"]["handle"]
    usar_nasa = cfg["imagens"]["usar_nasa_images"] and not a.sem_imagens_nasa
    usadas = set()
    itens = []
    trechos = ([("longo", plano["video_longo"])] if plano["video_longo"] else []) + [(f"short{k+1}", t) for k, t in enumerate(plano["shorts"])]
    for nome, t in trechos:
        curto = nome != "longo"
        ini, fim = segs[t["seg_inicio"]]["inicio"], segs[t["seg_fim"]]["fim"]
        falas = [(segs[i]["inicio"], segs[i]["fim"], trad[i]) for i in range(t["seg_inicio"], t["seg_fim"] + 1)]
        ass = legendas.gerar_ass(falas, ini, fim, os.path.join(pasta, f"{nome}.ass"), vertical=curto)
        thumb = None
        if ep.get("tipo") == "video":
            img = {}
            if curto:
                camada = arte.sobreposicao_short(t["gancho"], handle, os.path.join(pasta, f"{nome}_camada.png"))
            else:
                camada = arte.sobreposicao_longo(ep["fonte"]["credito"], handle, os.path.join(pasta, f"{nome}_camada.png"))
                quadro = render.quadro_do_video(ep["video"], ini + (fim - ini) * 0.3, os.path.join(pasta, "quadro_thumb.jpg"))
                thumb = arte.thumbnail(quadro, t["gancho"], os.path.join(pasta, "thumbnail.jpg"))
            video = render.renderizar_video(ep["video"], ini, fim, ass, camada, os.path.join(pasta, f"{nome}.mp4"),
                                            vertical=curto)
        else:
            img = imagens.obter(t["busca_imagem"], os.path.join(pasta, f"{nome}_img.jpg"), usar_nasa, usadas)
            if img.get("nasa_id"):
                usadas.add(img["nasa_id"])
            if curto:
                quadro = arte.quadro_short(img["arquivo"], t["gancho"], handle, os.path.join(pasta, f"{nome}_quadro.png"))
            else:
                quadro = arte.quadro_longo(img["arquivo"], t["titulo"], ep["fonte"]["credito"], handle,
                                           os.path.join(pasta, f"{nome}_quadro.png"))
                thumb = arte.thumbnail(img["arquivo"], t["gancho"], os.path.join(pasta, "thumbnail.jpg"))
            video = render.renderizar(quadro, audio, ini, fim, ass, os.path.join(pasta, f"{nome}.mp4"), vertical=curto)
        titulo = t["titulo"] + (" #Shorts" if curto and "#shorts" not in t["titulo"].lower() else "")
        itens.append({"nome": nome, "video": os.path.basename(video), "thumb": thumb and os.path.basename(thumb),
                      "titulo": titulo, "descricao": descricao(cfg, ep, t, ini, fim, img, curto), "tags": t["tags"],
                      "duracao": round(fim - ini, 1)})
        print(f"[render] {nome}: {fim-ini:.0f}s -> {video}")

    shorts = []  # projetos 3D a renderizar (capítulos do longo + Shorts)
    from . import shorts3d
    shorts3d.iniciar_prazo(cfg)
    recentes = [v["titulo"] for p in list(estado.get("processados", {}).values())[-10:] for v in p.get("videos", [])]

    # 6a. Vídeo longo animado: roteiro em capítulos -> um projeto 3D horizontal por capítulo
    #     Só nos dias da semana escolhidos (config video_longo.dias), contando o dia em que o lote vai ao ar.
    if longo3d and not _dia_de_longo(cfg, estado, hoje) and not a.audio:
        print("[longo] hoje não é dia de vídeo longo.", flush=True)
        longo3d = False
    if longo3d:
        roteiro = shorts3d.roteiro_simulado() if a.plano_simulado else cerebro.roteiro_longo(segs, ep, cfg, chave, evitar=recentes)
        with open(os.path.join(pasta, "roteiro_longo.json"), "w", encoding="utf-8") as f:
            json.dump(roteiro, f, ensure_ascii=False, indent=2)
        pautas_c = [{"titulo": c["titulo"], "gancho": c["titulo"].upper(), "pergunta_final": "", "cenario": c["cenario"],
                     "narracao": c["narracao"], "descricao": "", "tags": roteiro["tags"]} for c in roteiro["capitulos"]]
        caps = shorts3d.preparar(pautas_c, hoje, cfg, chave, usar_ia=not a.plano_simulado,
                                 prefixo="longo-c", formato=shorts3d.HORIZONTAL,
                                 limite=float(cfg["video_longo"].get("segundos_capitulo_max", 150)))
        if len(caps) >= 3:
            thumb = None
            try:
                quadro = shorts3d.capa(caps[0]["projeto"], caps[0]["duracao"] * 0.45, os.path.join(pasta, "quadro_thumb.png"))
                thumb = arte.thumbnail(quadro, roteiro["thumb"], os.path.join(pasta, "thumbnail.jpg"), selo="ANIMAÇÃO")
            except Exception as e:
                print(f"[longo] thumbnail falhou: {e}", flush=True)
            itens.append({"nome": "longo", "video": "longo.mp4", "thumb": thumb and os.path.basename(thumb),
                          "titulo": roteiro["titulo"], "descricao": descricao_longo3d(cfg, ep, roteiro, segs),
                          "tags": roteiro["tags"], "duracao": round(sum(c["duracao"] for c in caps), 1), "idioma_audio": "pt-BR",
                          "capitulos": [{"nome": c["nome"], "titulo": pautas_c[c["indice"] - 1]["titulo"],
                                         "video": f"{c['nome']}.mp4", "projeto": c["projeto"], "duracao_render": c["duracao"]} for c in caps]})
            shorts += [c["nome"] for c in caps]
        else:
            print("[longo] capítulos de menos ficaram prontos; hoje sai sem vídeo longo.", flush=True)

    # 6b. Shorts em animação 3D: roteiro + voz + storyboard (o render vem depois, em paralelo)
    if modo3d:

        if a.plano_simulado:
            pautas = [shorts3d.pauta_simulada(k) for k in range(1, cfg["shorts"]["quantidade"] + 1)]
        else:
            pautas = cerebro.pautas_3d(segs, ep, cfg, chave, evitar=recentes)
        with open(os.path.join(pasta, "pautas.json"), "w", encoding="utf-8") as f:
            json.dump(pautas, f, ensure_ascii=False, indent=2)
        prontos = shorts3d.preparar(pautas, hoje, cfg, chave, usar_ia=not a.plano_simulado)
        for p in prontos:
            pauta = pautas[int(p["nome"][5:]) - 1]
            titulo = pauta["titulo"] + ("" if "#shorts" in pauta["titulo"].lower() else " #Shorts")
            itens.append({"nome": p["nome"], "video": f"{p['nome']}.mp4", "thumb": None, "titulo": titulo,
                          "descricao": descricao_3d(cfg, ep, pauta, segs), "tags": pauta["tags"],
                          "duracao": p["duracao"], "duracao_render": p["duracao"], "projeto": p["projeto"], "idioma_audio": "pt-BR"})
            shorts.append(p["nome"])

    seg = float(cfg.get("render", {}).get("segundos_pedaco", 12))
    lote = {"data": hoje, "sem_upload": a.sem_upload, "teste": bool(a.audio), "segundos_pedaco": seg,
            "episodio": {k: ep[k] for k in ("guid", "titulo", "link", "tipo", "fonte") if k in ep},
            "itens": itens}
    with open(os.path.join(pasta, "lote.json"), "w", encoding="utf-8") as f:
        json.dump(lote, f, ensure_ascii=False, indent=2)
    fontes.salvar_estado(os.path.join(pasta, "estado.json"), estado)  # inclui o que a busca de vídeos atualizou
    pedacos = pedacos_de(itens, seg)
    print(f"[render] {len(pedacos)} pedaços de até {seg:.0f}s para renderizar em paralelo", flush=True)
    _saida_github(continuar="true", shorts=json.dumps(pedacos), pedaco_seg=str(seg))
    return lote


# ============================================================ 2. render de um Short 3D
def render_short(nome, hoje):
    from . import shorts3d

    pasta = _pasta(hoje)
    with open(os.path.join(pasta, "lote.json"), encoding="utf-8") as f:
        lote = json.load(f)
    todos = lote["itens"] + [c for i in lote["itens"] for c in i.get("capitulos", [])]
    it = next(i for i in todos if i["nome"] == nome)
    print(f"[3d] renderizando {nome}: {it['titulo']}", flush=True)
    inicio = dt.datetime.now()
    shorts3d.renderizar(it["projeto"], os.path.join(pasta, it["video"]))
    print(f"[3d] {nome} pronto em {(dt.datetime.now() - inicio).seconds // 60} min", flush=True)


# ============================================================ 3. publicar
def publicar(a, cfg, hoje):
    pasta = _pasta(hoje)
    with open(os.path.join(pasta, "lote.json"), encoding="utf-8") as f:
        lote = json.load(f)
    estado_path = os.path.join(RAIZ, "estado.json")
    snap = os.path.join(pasta, "estado.json")
    estado = fontes.carregar_estado(snap if os.path.exists(snap) else estado_path)
    ep = lote["episodio"]

    seg = lote.get("segundos_pedaco", 12)
    if os.path.isdir(os.path.join(pasta, "pedacos")):
        for it in lote["itens"]:
            for p in it.get("capitulos", []) + ([it] if it.get("projeto") else []):
                if not os.path.exists(os.path.join(pasta, p["video"])):
                    try:
                        montar_de_pedacos(pasta, p, seg)
                    except Exception as e:
                        print(f"[montar] {p['nome']} falhou: {e}", flush=True)
    itens = []
    for it in lote["itens"]:
        if it.get("capitulos"):
            if montar_longo(pasta, it):
                itens.append(it)
            continue
        if os.path.exists(os.path.join(pasta, it["video"])):
            itens.append(it)
        else:
            print(f"[publicar] {it['nome']} não ficou pronto; segue sem ele.", flush=True)
    with open(os.path.join(pasta, "publicacoes.json"), "w", encoding="utf-8") as f:
        json.dump(itens, f, ensure_ascii=False, indent=2)

    ids = []
    falhou = False
    if not a.sem_upload:
        from . import youtube

        yt = _conectar_youtube()
        pub = cfg["publicacao"]
        horarios = {"longo": pub["horario_video_longo"]}
        horarios.update({f"short{k+1}": h for k, h in enumerate(pub["horarios_shorts"])})
        # não agenda dois lotes no mesmo dia: começa no dia seguinte ao último já agendado
        ultimo = estado.get("ultimo_dia_agendado")
        if not ultimo:  # estados antigos: deduz pelas publicações já registradas
            tz = youtube.ZoneInfo(cfg["publicacao"]["fuso"])
            datas = [dt.datetime.fromisoformat(v["publica_em"].replace(".000Z", "+00:00")).astimezone(tz).date().isoformat()
                     for p in estado["processados"].values() for v in p.get("videos", [])]
            ultimo = max(datas) if datas else None
        dia_minimo = (dt.date.fromisoformat(ultimo) + dt.timedelta(days=1)) if ultimo else None
        dias = []
        for it in itens:
            quando = youtube.horario_publicacao(horarios.get(it["nome"], "20:00"), pub["fuso"], dia_minimo=dia_minimo)
            dias.append(dt.datetime.fromisoformat(quando.replace(".000Z", "+00:00"))
                        .astimezone(youtube.ZoneInfo(pub["fuso"])).date())
            try:
                vid = youtube.enviar(yt, os.path.join(pasta, it["video"]), it["titulo"], it["descricao"], it["tags"], quando,
                                     pub["categoria_id"], it["thumb"] and os.path.join(pasta, it["thumb"]),
                                     idioma_audio=it.get("idioma_audio", "en"))
            except Exception as e:  # ex.: cota diária do YouTube esgotada — guarda o que já subiu
                print(f"[publicar] {it['nome']} não foi enviado: {e}", flush=True)
                falhou = True
                break
            ids.append({"nome": it["nome"], "id": vid, "publica_em": quando, "titulo": it["titulo"]})
            if not lote.get("teste"):  # registra a cada envio: se algo cair depois, a fonte não se repete amanhã
                estado["processados"][ep["guid"]] = {"data": hoje, "titulo": ep["titulo"], "fonte": ep["fonte"]["nome"],
                                                     "videos": ids, "sem_upload": a.sem_upload}
                estado["ultimo_dia_agendado"] = max(dias).isoformat()
                fontes.salvar_estado(estado_path, estado)
        if dias:
            estado["ultimo_dia_agendado"] = max(dias).isoformat()

    if not lote.get("teste"):
        estado["processados"][ep["guid"]] = {"data": hoje, "titulo": ep["titulo"], "fonte": ep["fonte"]["nome"],
                                             "videos": ids, "sem_upload": a.sem_upload}
        if ep.get("tipo") != "video":
            estado["ultima_fonte"] = ep["fonte"]["nome"]
        fontes.salvar_estado(estado_path, estado)
    print(f"Concluído: {len(itens)} vídeo(s) {'gerados' if a.sem_upload else 'agendados'}.")
    if falhou:
        sys.exit("Parte dos vídeos não subiu (veja acima); o que subiu ficou registrado no estado.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--etapa", choices=["tudo", "preparar", "render-short", "publicar"], default="tudo")
    ap.add_argument("--short", help="com --etapa render-short: qual (short1, short2...)")
    ap.add_argument("--sem-upload", action="store_true")
    ap.add_argument("--audio")
    ap.add_argument("--transcricao")
    ap.add_argument("--plano-simulado", action="store_true")
    ap.add_argument("--sem-imagens-nasa", action="store_true")
    ap.add_argument("--video", action="store_true", help="com --audio: trata o arquivo como vídeo (teste)")
    a = ap.parse_args()
    cfg = _cfg()
    hoje = _hoje()

    if a.etapa == "preparar":
        preparar(a, cfg, hoje)
    elif a.etapa == "render-short":
        render_short(a.short, hoje)
    elif a.etapa == "publicar":
        publicar(a, cfg, hoje)
    else:
        lote = preparar(a, cfg, hoje)
        if lote is None:
            return
        for it in lote["itens"] + [c for i in lote["itens"] for c in i.get("capitulos", [])]:
            if it.get("projeto"):
                try:
                    render_short(it["nome"], hoje)
                except Exception as e:
                    print(f"[3d] {it['nome']} falhou no render: {e}", flush=True)
        publicar(a, cfg, hoje)


if __name__ == "__main__":
    main()
