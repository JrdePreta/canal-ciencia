"""Rotina diária: escolhe episódio -> transcreve -> seleciona trechos -> traduz ->
renderiza 1 vídeo longo + N Shorts -> thumbnails -> agenda no YouTube.

Uso:
  python -m pipeline.main                 # execução completa (com upload)
  python -m pipeline.main --sem-upload    # gera tudo em saida/ sem publicar
  python -m pipeline.main --audio x.mp3 --transcricao t.json --plano-simulado --sem-upload   # teste offline
"""
import argparse
import datetime as dt
import json
import os
import sys

import yaml

from . import arte, cerebro, fontes, imagens, legendas, render, transcricao

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def mmss(t):
    m, s = divmod(int(t), 60)
    return f"{m:02d}:{s:02d}"


def descricao(cfg, ep, trecho, ini, fim, img, curto):
    f = ep["fonte"]
    linhas = [trecho["descricao"], ""]
    linhas.append(f"Trecho do episódio \"{ep['titulo']}\" ({f['nome']}), de {mmss(ini)} a {mmss(fim)}.")
    if ep.get("link"):
        linhas.append(f"Episódio completo (em inglês): {ep['link']}")
    linhas.append(f"{f['credito']}. Licença: {f['licenca']}.")
    if img.get("nasa_id"):
        linhas.append(f"Imagem: NASA Image Library ({img['nasa_id']}), domínio público.")
    linhas += ["", cfg["canal"]["aviso"], ""]
    linhas.append(" ".join("#" + t.replace(" ", "") for t in (["Shorts"] if curto else []) + trecho["tags"][:4]))
    return "\n".join(linhas)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sem-upload", action="store_true")
    ap.add_argument("--audio")
    ap.add_argument("--transcricao")
    ap.add_argument("--plano-simulado", action="store_true")
    ap.add_argument("--sem-imagens-nasa", action="store_true")
    a = ap.parse_args()

    with open(os.path.join(RAIZ, "config.yaml"), encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    estado_path = os.path.join(RAIZ, "estado.json")
    estado = fontes.carregar_estado(estado_path)
    hoje = dt.datetime.now().strftime("%Y-%m-%d")

    # Execução agendada de reserva: se o lote de hoje já foi feito, não faz de novo
    if os.environ.get("GITHUB_EVENT_NAME") == "schedule" and any(
            p.get("data") == hoje and not p.get("sem_upload") for p in estado.get("processados", {}).values()):
        print("Lote de hoje já foi gerado e agendado. Nada a fazer.", flush=True)
        return

    # Confere o acesso ao YouTube logo no início (falha rápido se o token estiver inválido)
    yt = None
    if not a.sem_upload:
        from . import youtube
        yt = youtube.servico(os.environ["YT_CLIENT_ID"], os.environ["YT_CLIENT_SECRET"], os.environ["YT_REFRESH_TOKEN"])
        canal = yt.channels().list(part="snippet", mine=True).execute()["items"][0]["snippet"]["title"]
        print(f"[youtube] conectado ao canal: {canal}", flush=True)
    pasta = os.path.join(RAIZ, "saida", hoje)
    os.makedirs(pasta, exist_ok=True)

    # 1. Episódio
    if a.audio:
        ep = {"guid": f"teste-{hoje}", "titulo": "Episódio de teste", "link": "", "resumo": "",
              "fonte": cfg["fontes"][0], "audio": a.audio}
        audio = a.audio
    else:
        ep = fontes.proximo_episodio(cfg, estado)
        if not ep:
            print("Nenhum episódio novo ou no acervo. Nada a fazer hoje.")
            return
        print(f"[episódio] {ep['titulo']} — {ep['fonte']['nome']}")
        audio = fontes.baixar(ep["audio"], os.path.join(pasta, "episodio.mp3"))

    # 2. Transcrição
    segs = transcricao.transcrever(audio, cfg["modelos"]["whisper"], ep["fonte"].get("idioma", "en"),
                                   cache=a.transcricao or os.path.join(pasta, "transcricao.json"))
    print(f"[transcrição] {len(segs)} segmentos")

    # 3. Curadoria
    chave = cerebro.chave_api(cfg, os.environ)
    if a.plano_simulado or not chave:
        if not a.plano_simulado:
            sys.exit("Chave da IA não definida (GEMINI_API_KEY ou ANTHROPIC_API_KEY).")
        plano = cerebro.plano_simulado(segs, cfg)
    else:
        plano = cerebro.planejar(segs, ep, cfg, chave)
    with open(os.path.join(pasta, "plano.json"), "w", encoding="utf-8") as f:
        json.dump(plano, f, ensure_ascii=False, indent=2)

    # 4. Tradução (cada segmento usado é traduzido uma vez)
    usados = sorted({i for t in [plano["video_longo"], *plano["shorts"]]
                     for i in range(t["seg_inicio"], t["seg_fim"] + 1)})
    if a.plano_simulado:
        trad = {i: segs[i]["texto"] for i in usados}
    else:
        pt = cerebro.traduzir([segs[i]["texto"] for i in usados], cfg, chave,
                              contexto=f"{ep['titulo']} ({ep['fonte']['nome']})")
        trad = dict(zip(usados, pt))

    # 5. Renderização
    handle = cfg["canal"]["handle"]
    usar_nasa = cfg["imagens"]["usar_nasa_images"] and not a.sem_imagens_nasa
    usadas = set()
    itens = []
    trechos = [("longo", plano["video_longo"])] + [(f"short{k+1}", t) for k, t in enumerate(plano["shorts"])]
    for nome, t in trechos:
        curto = nome != "longo"
        ini, fim = segs[t["seg_inicio"]]["inicio"], segs[t["seg_fim"]]["fim"]
        img = imagens.obter(t["busca_imagem"], os.path.join(pasta, f"{nome}_img.jpg"), usar_nasa, usadas)
        if img.get("nasa_id"):
            usadas.add(img["nasa_id"])
        falas = [(segs[i]["inicio"], segs[i]["fim"], trad[i]) for i in range(t["seg_inicio"], t["seg_fim"] + 1)]
        ass = legendas.gerar_ass(falas, ini, fim, os.path.join(pasta, f"{nome}.ass"), vertical=curto)
        if curto:
            quadro = arte.quadro_short(img["arquivo"], t["gancho"], handle, os.path.join(pasta, f"{nome}_quadro.png"))
            thumb = None
        else:
            quadro = arte.quadro_longo(img["arquivo"], t["titulo"], ep["fonte"]["credito"], handle,
                                       os.path.join(pasta, f"{nome}_quadro.png"))
            thumb = arte.thumbnail(img["arquivo"], t["gancho"], os.path.join(pasta, "thumbnail.jpg"))
        video = render.renderizar(quadro, audio, ini, fim, ass, os.path.join(pasta, f"{nome}.mp4"), vertical=curto)
        titulo = t["titulo"] + (" #Shorts" if curto and "#shorts" not in t["titulo"].lower() else "")
        itens.append({"nome": nome, "video": video, "thumb": thumb, "titulo": titulo,
                      "descricao": descricao(cfg, ep, t, ini, fim, img, curto), "tags": t["tags"],
                      "duracao": round(fim - ini, 1)})
        print(f"[render] {nome}: {fim-ini:.0f}s -> {video}")

    with open(os.path.join(pasta, "publicacoes.json"), "w", encoding="utf-8") as f:
        json.dump(itens, f, ensure_ascii=False, indent=2)

    # 6. Upload agendado
    ids = []
    if not a.sem_upload:
        from . import youtube
        # reconecta: a conexão aberta no início cai depois de muito tempo ociosa
        yt = youtube.servico(os.environ["YT_CLIENT_ID"], os.environ["YT_CLIENT_SECRET"], os.environ["YT_REFRESH_TOKEN"])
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
            vid = youtube.enviar(yt, it["video"], it["titulo"], it["descricao"], it["tags"], quando,
                                 pub["categoria_id"], it["thumb"])
            ids.append({"nome": it["nome"], "id": vid, "publica_em": quando, "titulo": it["titulo"]})
        if dias:
            estado["ultimo_dia_agendado"] = max(dias).isoformat()

    if not a.audio:
        estado["processados"][ep["guid"]] = {"data": hoje, "titulo": ep["titulo"], "fonte": ep["fonte"]["nome"],
                                             "videos": ids, "sem_upload": a.sem_upload}
        estado["ultima_fonte"] = ep["fonte"]["nome"]
        fontes.salvar_estado(estado_path, estado)
    print("Concluído.")


if __name__ == "__main__":
    main()
