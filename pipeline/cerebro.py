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

    cliente = genai.Client(api_key=api_key)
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
