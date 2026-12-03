"""Curadoria editorial e tradução com IA (Gemini ou Claude, conforme o config.yaml)."""
import json
import time


def _fmt(seg):
    m, s = divmod(int(seg), 60)
    return f"{m:02d}:{s:02d}"


def _claude(cfg, api_key, sistema, prompt, nome, schema, max_tokens):
    import anthropic

    cliente = anthropic.Anthropic(api_key=api_key)
    resp = cliente.messages.create(
        model=cfg["modelos"]["claude"],
        max_tokens=max_tokens,
        system=sistema,
        tools=[{"name": nome, "description": "Registra o resultado.", "input_schema": schema}],
        tool_choice={"type": "tool", "name": nome},
        messages=[{"role": "user", "content": prompt}],
    )
    for bloco in resp.content:
        if bloco.type == "tool_use":
            return bloco.input
    raise RuntimeError("Claude não retornou o resultado estruturado")


def _gemini(cfg, api_key, sistema, prompt, nome, schema, max_tokens):
    from google import genai
    from google.genai import types

    # sem limite de tempo, uma chamada travada no Gemini sobrecarregado segura a rotina por horas
    cliente = genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=240_000))
    config = types.GenerateContentConfig(
        system_instruction=sistema,
        response_mime_type="application/json",
        response_json_schema=schema,
        max_output_tokens=max(max_tokens, 16000),
        temperature=0.4,
    )
    modelos = cfg["modelos"]["gemini"]
    modelos = [modelos] if isinstance(modelos, str) else list(modelos)
    ultimo = None
    # Cada modelo do plano grátis tem cota própria: se um esgotar (429), passa para o próximo.
    for modelo in modelos:
        for tentativa in range(4):
            try:
                resp = cliente.models.generate_content(model=modelo, contents=prompt, config=config)
                return json.loads(resp.text)
            except Exception as e:
                ultimo = e
                msg = str(e)
                print(f"[gemini] {modelo} tentativa {tentativa + 1} falhou: {msg[:160]}", flush=True)
                if "429" in msg or "RESOURCE_EXHAUSTED" in msg or "404" in msg or "NOT_FOUND" in msg:
                    break  # cota do dia acabou (ou modelo indisponível): tenta o próximo modelo
                time.sleep(15 * (tentativa + 1))
    raise RuntimeError(f"Gemini falhou em todos os modelos: {ultimo}")


def _ia(cfg, api_key, sistema, prompt, nome, schema, max_tokens=8000):
    provedor = cfg["modelos"].get("provedor", "gemini")
    fn = _claude if provedor == "claude" else _gemini
    return fn(cfg, api_key, sistema, prompt, nome, schema, max_tokens)


def _extrair_json(texto):
    """Pega o primeiro objeto JSON de um texto (tolera ```json ... ``` em volta)."""
    i = texto.find("{")
    j = texto.rfind("}")
    if i < 0 or j <= i:
        raise ValueError("a resposta não tem JSON")
    return json.loads(texto[i:j + 1])


def gerar_json(cfg, api_key, sistema, prompt, max_tokens=32000):
    """Pede à IA um objeto JSON sem schema fixo (usado para o storyboard das animações)."""
    provedor = cfg["modelos"].get("provedor", "gemini")
    if provedor == "claude":
        import anthropic

        cliente = anthropic.Anthropic(api_key=api_key)
        with cliente.messages.stream(model=cfg["modelos"]["claude"], max_tokens=max_tokens, system=sistema,
                                     messages=[{"role": "user", "content": prompt}]) as st:
            resp = st.get_final_message()
        return _extrair_json("".join(b.text for b in resp.content if b.type == "text"))

    from google import genai
    from google.genai import types

    # sem limite de tempo, uma chamada travada no Gemini sobrecarregado segura a rotina por horas
    cliente = genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=240_000))
    config = types.GenerateContentConfig(system_instruction=sistema, response_mime_type="application/json",
                                         max_output_tokens=max(max_tokens, 16000), temperature=0.5)
    modelos = cfg["modelos"]["gemini"]
    modelos = [modelos] if isinstance(modelos, str) else list(modelos)
    ultimo = None
    for modelo in modelos:
        for tentativa in range(3):
            try:
                resp = cliente.models.generate_content(model=modelo, contents=prompt, config=config)
                return _extrair_json(resp.text)
            except Exception as e:
                ultimo = e
                msg = str(e)
                print(f"[gemini] {modelo} tentativa {tentativa + 1} falhou: {msg[:160]}", flush=True)
                if "404" in msg or "NOT_FOUND" in msg:
                    break
                if "429" in msg or "RESOURCE_EXHAUSTED" in msg:
                    if "PerDay" in msg or tentativa >= 1:
                        break  # cota do dia (ou insistente): tenta o próximo modelo
                    time.sleep(65)  # cota por minuto: espera ela liberar
                    continue
                time.sleep(20 * (tentativa + 1))
    raise RuntimeError(f"Gemini falhou em todos os modelos: {ultimo}")


def chave_api(cfg, ambiente):
    """Lê a chave certa do ambiente conforme o provedor escolhido."""
    if cfg["modelos"].get("provedor", "gemini") == "claude":
        return ambiente.get("ANTHROPIC_API_KEY")
    return ambiente.get("GEMINI_API_KEY")


TRECHO = {
    "type": "object",
    "properties": {
        "seg_inicio": {"type": "integer", "description": "índice do primeiro segmento"},
        "seg_fim": {"type": "integer", "description": "índice do último segmento (inclusivo)"},
        "titulo": {"type": "string", "description": "título em PT-BR, curioso e fiel, até 70 caracteres, sem clickbait enganoso"},
        "descricao": {"type": "string", "description": "2-4 frases em PT-BR contextualizando o trecho"},
        "tags": {"type": "array", "items": {"type": "string"}},
        "gancho": {"type": "string", "description": "frase curtíssima (até 7 palavras) para a tela/thumbnail"},
        "busca_imagem": {"type": "string", "description": "termo em inglês para buscar imagem na NASA Image Library; prefira objetos, lugares e fenômenos (ex.: 'lunar surface', 'SLS launch', 'nebula'), NUNCA pessoas"},
    },
    "required": ["seg_inicio", "seg_fim", "titulo", "descricao", "tags", "gancho", "busca_imagem"],
}


def planejar(segs, episodio, cfg, api_key):
    vl, sh = cfg["video_longo"], cfg["shorts"]
    transcricao = "\n".join(f"[{s['i']}] {_fmt(s['inicio'])} {s['texto']}" for s in segs)
    sistema = (
        "Você é o editor-chefe de um canal brasileiro de divulgação científica no YouTube. "
        "Seleciona trechos de podcasts científicos (áudio em inglês, legendado em português). "
        "Critérios: o trecho precisa fazer sentido sozinho (começo e fim naturais, sem cortar frase), "
        "ter uma ideia forte, curiosa ou emocionante, e ser fiel ao que foi dito. "
        "Títulos honestos: nada de afirmar o que o trecho não diz. Não use a marca NASA como se o canal fosse oficial."
    )
    if sh.get("modo") == "3d":
        prompt = (
            f"Episódio: {episodio['titulo']} — {episodio['fonte']['nome']}\n"
            f"Resumo do episódio: {episodio.get('resumo','')}\n\n"
            f"Escolha UM trecho para vídeo longo entre {vl['minutos_min']} e {vl['minutos_max']} minutos — "
            "a melhor conversa contínua do episódio.\n"
            "Use os índices [n] dos segmentos. A duração é calculada do início do seg_inicio ao fim do seg_fim.\n\n"
            f"TRANSCRIÇÃO:\n{transcricao}"
        )
        schema = {"type": "object", "properties": {"video_longo": TRECHO}, "required": ["video_longo"]}
        plano = _ia(cfg, api_key, sistema, prompt, "registrar_plano", schema)
        plano["shorts"] = []
        return _validar(plano, segs, cfg)
    prompt = (
        f"Episódio: {episodio['titulo']} — {episodio['fonte']['nome']}\n"
        f"Resumo do episódio: {episodio.get('resumo','')}\n\n"
        f"Escolha:\n"
        f"1) UM trecho para vídeo longo entre {vl['minutos_min']} e {vl['minutos_max']} minutos — a melhor conversa contínua do episódio.\n"
        f"2) {sh['quantidade']} trechos para Shorts, cada um entre {sh['segundos_min']} e {sh['segundos_max']} segundos, "
        f"com gancho forte logo no começo. Shorts não podem se sobrepor entre si.\n"
        "Use os índices [n] dos segmentos. A duração é calculada do início do seg_inicio ao fim do seg_fim.\n\n"
        f"TRANSCRIÇÃO:\n{transcricao}"
    )
    schema = {
        "type": "object",
        "properties": {
            "video_longo": TRECHO,
            "shorts": {"type": "array", "items": TRECHO},
        },
        "required": ["video_longo", "shorts"],
    }
    plano = _ia(cfg, api_key, sistema, prompt, "registrar_plano", schema)
    return _validar(plano, segs, cfg)


def _dur(t, segs):
    return segs[t["seg_fim"]]["fim"] - segs[t["seg_inicio"]]["inicio"]


def _validar(plano, segs, cfg):
    n = len(segs)
    sh = cfg["shorts"]
    for t in [plano["video_longo"], *plano["shorts"]]:
        t["seg_inicio"] = max(0, min(n - 1, int(t["seg_inicio"])))
        t["seg_fim"] = max(t["seg_inicio"], min(n - 1, int(t["seg_fim"])))
    # Vídeo longo curto demais (a IA errou o trecho): usa a maior conversa contínua desde o começo, até o máximo
    vl = cfg["video_longo"]
    lv = plano["video_longo"]
    if _dur(lv, segs) < vl["minutos_min"] * 60 * 0.75:
        print(f"[plano] trecho do vídeo longo com {_dur(lv, segs):.0f}s; usando o começo do episódio.", flush=True)
        ini = 0
        fim = ini
        while fim + 1 < n and segs[fim + 1]["fim"] - segs[ini]["inicio"] <= vl["minutos_max"] * 60:
            fim += 1
        lv["seg_inicio"], lv["seg_fim"] = ini, fim
    # Ajusta Shorts longos demais cortando segmentos do fim (limite de 60 s para garantir formato Short)
    for t in plano["shorts"]:
        while _dur(t, segs) > sh["segundos_max"] + 1 and t["seg_fim"] > t["seg_inicio"]:
            t["seg_fim"] -= 1
    plano["shorts"] = [t for t in plano["shorts"] if _dur(t, segs) >= 15][: sh["quantidade"]]
    return plano


def traduzir(textos, cfg, api_key, contexto=""):
    """Traduz uma lista de falas para PT-BR mantendo a mesma quantidade de itens."""
    saida = []
    lote = 250  # menos chamadas = menos cota usada
    for k in range(0, len(textos), lote):
        parte = textos[k:k + lote]
        numerado = "\n".join(f"{j}: {t}" for j, t in enumerate(parte))
        schema = {
            "type": "object",
            "properties": {"traducoes": {"type": "array", "items": {"type": "string"},
                                         "minItems": len(parte), "maxItems": len(parte)}},
            "required": ["traducoes"],
        }
        for _ in range(3):
            r = _ia(
                cfg, api_key,
                "Você traduz legendas de podcasts científicos do inglês para português do Brasil. "
                "Tradução natural, fiel e concisa (legenda), termos técnicos corretos. "
                "Mantenha exatamente uma tradução por item, na mesma ordem.",
                f"Contexto: {contexto}\n\nTraduza cada item ({len(parte)} itens):\n{numerado}",
                "registrar_traducoes", schema, max_tokens=8000,
            )["traducoes"]
            if len(r) == len(parte):
                break
        if len(r) != len(parte):
            r = (r + parte)[: len(parte)]
        saida.extend(r)
    return saida


def plano_simulado(segs, cfg):
    """Plano sem IA, só para testar a renderização."""
    n = len(segs)

    def ate(i, seg_max):
        j = i
        while j + 1 < n and segs[j + 1]["fim"] - segs[i]["inicio"] <= seg_max:
            j += 1
        return j

    def t(i, j, nome):
        return {"seg_inicio": i, "seg_fim": j, "titulo": f"Teste {nome}", "descricao": "Descrição de teste.",
                "tags": ["ciência"], "gancho": "Como é voltar da Lua?", "busca_imagem": "moon"}

    passo = max(1, n // (cfg["shorts"]["quantidade"] + 1))
    shorts = [t(i, ate(i, cfg["shorts"]["segundos_max"]), f"short {k+1}")
              for k, i in enumerate(range(0, n, passo))][: cfg["shorts"]["quantidade"]]
    return {"video_longo": t(0, ate(0, cfg["video_longo"]["minutos_max"] * 60), "longo"), "shorts": shorts}


PAUTA = {
    "type": "object",
    "properties": {
        "titulo": {"type": "string", "description": "título em PT-BR, curioso e fiel, até 70 caracteres, sem clickbait enganoso"},
        "descricao": {"type": "string", "description": "2-3 frases em PT-BR sobre o que o short explica"},
        "tags": {"type": "array", "items": {"type": "string"}},
        "gancho": {"type": "string", "description": "pergunta ou frase curtíssima (até 6 palavras, MAIÚSCULAS) que aparece escrita no começo"},
        "pergunta_final": {"type": "string", "description": "pergunta fácil de responder nos comentários (até 8 palavras)"},
        "narracao": {"type": "string", "description": "texto falado em PT-BR, só a fala, sem marcações"},
        "fatos": {"type": "array", "items": {"type": "string"}, "description": "fatos do episódio usados (em PT-BR)"},
        "segmentos": {"type": "array", "items": {"type": "integer"}, "description": "índices [n] da transcrição de onde vêm os fatos"},
        "cenario": {"type": "string", "enum": ["espaco", "marte", "campo", "litoral", "interior", "cidade", "deserto", "floresta", "industrial"],
                    "description": "onde a animação acontece"},
    },
    "required": ["titulo", "descricao", "tags", "gancho", "pergunta_final", "narracao", "fatos", "segmentos", "cenario"],
}


def pautas_3d(segs, episodio, cfg, api_key, evitar=()):
    """Escolhe N ideias do episódio para Shorts animados em 3D e escreve a narração de cada um."""
    sh = cfg["shorts"]
    palavras_min = int(sh["segundos_min"] * 2.5)
    palavras_max = int((sh["segundos_max"] - 4) * 2.5)
    transcricao = "\n".join(f"[{s['i']}] {s['texto']}" for s in segs)
    sistema = (
        "Você é o roteirista-chefe de um canal brasileiro de divulgação científica que faz Shorts de ANIMAÇÃO 3D "
        "(bonequinhos low-poly, foguetes, planetas) narrados em português. Cada Short explica UMA ideia que aparece no "
        "episódio indicado. Regras: (1) só use fatos ditos no episódio ou conhecimento científico básico e consensual; "
        "nada inventado, nada de números que não estejam na transcrição; (2) gancho nas primeiras 15 palavras, "
        "frases curtas (até 15 palavras), fale com o espectador (você), cada frase puxa a próxima, uma virada perto do fim, "
        "e termine pagando o gancho e fazendo a pergunta final; (3) escrito para ser falado por voz sintética: números por "
        "extenso, sem siglas difíceis, sem parênteses, travessões ou emojis; nomes em inglês só se forem indispensáveis; "
        "(4) não diga 'oi pessoal', nome do canal, nem que o vídeo é da NASA; pode citar que a informação vem de "
        "astronautas, cientistas ou engenheiros da NASA; (5) cada ideia tem que ser visual: algo que dá para MOSTRAR "
        "acontecendo em animação (foguete subindo, astronauta andando na Lua, planeta girando, satélite em órbita, "
        "rover em Marte, comparação de tamanhos)."
    )
    prompt = (
        f"Episódio: {episodio['titulo']} — {episodio['fonte']['nome']}\n"
        f"Resumo do episódio: {episodio.get('resumo', '')}\n\n"
        f"Crie {sh['quantidade']} Shorts DIFERENTES entre si (ideias que não se repetem), cada um com narração de "
        f"{palavras_min} a {palavras_max} palavras (≈ {sh['segundos_min']} a {sh['segundos_max'] - 4} segundos).\n"
        + (f"Não repita estes temas já publicados: {'; '.join(evitar)}\n" if evitar else "")
        + f"\nTRANSCRIÇÃO (inglês):\n{transcricao}"
    )
    schema = {"type": "object", "properties": {"shorts": {"type": "array", "items": PAUTA}}, "required": ["shorts"]}
    r = _ia(cfg, api_key, sistema, prompt, "registrar_pautas", schema, max_tokens=12000)
    pautas = [p for p in r["shorts"] if len(p.get("narracao", "").split()) >= 40][: sh["quantidade"]]
    for p in pautas:
        p["segmentos"] = sorted({int(i) for i in p.get("segmentos", []) if 0 <= int(i) < len(segs)})
    return pautas


def encurtar(narracao, segundos_alvo, cfg, api_key):
    """Reescreve uma narração longa demais mantendo gancho, virada e pergunta final."""
    alvo = int(segundos_alvo * 2.5)
    schema = {"type": "object", "properties": {"narracao": {"type": "string"}}, "required": ["narracao"]}
    r = _ia(cfg, api_key,
            "Você edita roteiros de Shorts narrados em português. Corte sem perder o gancho, a virada e a pergunta final. "
            "Mantenha o estilo falado, números por extenso.",
            f"Reduza para no máximo {alvo} palavras:\n\n{narracao}", "registrar_narracao", schema, max_tokens=4000)
    return r["narracao"]


CAPITULO = {
    "type": "object",
    "properties": {
        "titulo": {"type": "string", "description": "título curto do capítulo (até 40 caracteres), aparece escrito no começo dele"},
        "narracao": {"type": "string", "description": "texto falado do capítulo em PT-BR, só a fala"},
        "cenario": {"type": "string", "enum": ["espaco", "marte", "campo", "litoral", "interior", "cidade", "deserto", "floresta", "industrial"]},
    },
    "required": ["titulo", "narracao", "cenario"],
}


def roteiro_longo(segs, episodio, cfg, api_key, evitar=()):
    """Roteiro do vídeo longo animado: uma explicação completa, dividida em capítulos narrados."""
    vl = cfg["video_longo"]
    n = int(vl.get("capitulos", 6))
    pmin, pmax = vl.get("palavras_capitulo", [150, 200])
    transcricao = "\n".join(f"[{s['i']}] {s['texto']}" for s in segs)
    sistema = (
        "Você é o roteirista-chefe de um canal brasileiro de divulgação científica que faz vídeos longos de ANIMAÇÃO 3D "
        "(bonequinhos low-poly, astronautas, foguetes, planetas) narrados em português. O vídeo conta uma história "
        "completa a partir do episódio indicado, como um bom documentário curto: abre com uma pergunta forte, explica "
        "passo a passo com exemplos concretos, tem viradas, e fecha com uma conclusão e uma pergunta para os comentários. "
        "Regras: (1) só fatos ditos no episódio ou conhecimento científico básico e consensual; nada inventado, nada de "
        "números que não estejam na transcrição; (2) frases curtas, fale com o espectador (você), cada capítulo termina "
        "puxando o próximo; (3) escrito para voz sintética: números por extenso, sem siglas difíceis, sem parênteses, "
        "travessões ou emojis; (4) não diga 'oi pessoal' nem o nome do canal, e não diga que o vídeo é da NASA; pode citar "
        "que a informação vem de astronautas, cientistas ou engenheiros da NASA; (5) cada capítulo precisa ser visual: "
        "algo que dá para MOSTRAR acontecendo em animação."
    )
    prompt = (
        f"Episódio: {episodio['titulo']} — {episodio['fonte']['nome']}\n"
        f"Resumo do episódio: {episodio.get('resumo', '')}\n\n"
        f"Escreva o vídeo longo em EXATAMENTE {n} capítulos, cada um com {pmin} a {pmax} palavras de narração "
        f"(o vídeo todo fica com uns {n * (pmin + pmax) // 2 // 150} minutos). O primeiro capítulo abre com o gancho; "
        "o último termina com a conclusão e a pergunta para os comentários.\n"
        + (f"Evite repetir estes temas recentes: {'; '.join(evitar)}\n" if evitar else "")
        + f"\nTRANSCRIÇÃO (inglês):\n{transcricao}"
    )
    schema = {
        "type": "object",
        "properties": {
            "titulo": {"type": "string", "description": "título do vídeo em PT-BR, curioso e fiel, até 70 caracteres"},
            "descricao": {"type": "string", "description": "3-5 frases em PT-BR sobre o que o vídeo explica"},
            "tags": {"type": "array", "items": {"type": "string"}},
            "thumb": {"type": "string", "description": "texto da thumbnail, 2 a 4 palavras de impacto"},
            "segmentos": {"type": "array", "items": {"type": "integer"}, "description": "índices [n] de onde vêm os fatos"},
            "capitulos": {"type": "array", "items": CAPITULO},
        },
        "required": ["titulo", "descricao", "tags", "thumb", "segmentos", "capitulos"],
    }
    r = _ia(cfg, api_key, sistema, prompt, "registrar_roteiro", schema, max_tokens=16000)
    r["capitulos"] = [c for c in r["capitulos"] if len(c.get("narracao", "").split()) >= 40][:n]
    r["segmentos"] = sorted({int(i) for i in r.get("segmentos", []) if 0 <= int(i) < len(segs)})
    if len(r["capitulos"]) < 3:
        raise RuntimeError("roteiro do vídeo longo veio com capítulos de menos")
    return r
