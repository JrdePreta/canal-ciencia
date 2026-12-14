"""Diretor de cenas: monta storyboards bonitos a partir de cenas-modelo.

A IA (ou a regra automática, se a IA falhar) só escolhe, para cada pedaço da narração, QUAL tipo de cena
mostrar, o que aparece nela (sujeito), um rótulo curto, o humor e um ícone. Toda a "cinematografia"
(posição de câmera, enquadramento, movimento contínuo, personagem de frente, efeitos) fica aqui, testada,
para vertical (Shorts) e horizontal (vídeo longo).
"""
import json
import re

# ---------------------------------------------------------------- vocabulário que a IA pode usar
MODELOS = {
    "apresentador": "o apresentador fala olhando para você, com uma miniatura do assunto girando ao lado",
    "objeto": "close cinematográfico do sujeito (câmera girando em volta), com rótulo",
    "lancamento": "foguete decolando: fogo, fumaça, tremor e câmera baixa",
    "orbita": "a Terra grande e o sujeito passando em órbita, sinal de rádio indo e vindo",
    "estacao": "astronautas flutuando dentro da Estação Espacial, um explica e o outro reage",
    "lua": "astronauta andando na Lua, com o módulo lunar, crateras e a Terra no céu",
    "marte": "rover andando em Marte levantando poeira",
    "comparacao": "dois ou três sujeitos (planetas, naves) aparecendo um a um lado a lado, com rótulos",
    "alerta": "alarme vermelho piscando dentro da estação e astronautas assustados",
    "conversa": "dois personagens conversando: um explica, o outro reage (surpresa, risada, dúvida)",
    "destaque": "um número ou palavra grande na tela com um ícone, e o personagem reagindo",
    "pensando": "personagem pensativo, câmera fechada no rosto, ícone de interrogação ou lâmpada",
}
SUJEITOS = ["foguete", "capsula", "estacao_espacial", "satelite", "telescopio_espacial", "rover", "modulo_lunar",
            "antena_parabolica", "asteroide", "terra", "lua", "marte", "jupiter", "saturno", "sol", "netuno", "venus"]
HUMORES = ["neutral", "happy", "surprised", "worried", "thinking", "laugh", "sad"]
ICONES = ["", "alerta", "interrogacao", "exclamacao", "lampada", "estrela", "fogo", "relogio", "coracao", "v", "x", "raio"]
PLANETAS = {"terra", "lua", "marte", "jupiter", "saturno", "sol", "netuno", "venus"}

# tamanho "de mesa" (miniatura ao lado do apresentador) e tamanho "herói" de cada sujeito
MINI = {"foguete": 0.05, "capsula": 0.26, "estacao_espacial": 0.045, "satelite": 0.11, "telescopio_espacial": 0.08,
        "rover": 0.3, "modulo_lunar": 0.17, "antena_parabolica": 0.2, "asteroide": 0.22}
ORBITAIS = {"capsula", "estacao_espacial", "satelite", "telescopio_espacial", "asteroide"}
HEROI = {"foguete": 0.55, "capsula": 1.4, "estacao_espacial": 0.38, "satelite": 1.3, "telescopio_espacial": 0.7,
         "rover": 1.6, "modulo_lunar": 1.1, "antena_parabolica": 1.0, "asteroide": 1.6}


def _obj_sujeito(sid, sujeito, pos, mini=True, extra=None):
    """Objeto do catálogo para um sujeito (planetas viram o asset 'planeta' com a variante certa)."""
    if sujeito in PLANETAS:
        o = {"id": sid, "asset": "planeta", "variante": sujeito, "pos": pos,
             "params": {"raio": 0.26 if mini else 2.6, "velocidade": 25}}
    else:
        o = {"id": sid, "asset": sujeito, "pos": pos, "escala": (MINI if mini else HEROI).get(sujeito, 0.5)}
    if extra:
        o.update(extra)
    return o


# ---------------------------------------------------------------- escolha automática (sem IA)
REGRAS = [
    (r"\b(lan[cç]a|decol|foguete|motor(es)?|propuls)", "lancamento", "foguete"),
    (r"\b(alarm|vazament|perig|emerg[eê]ncia|descompress|risco)", "alerta", None),
    (r"\b(esta[cç][aã]o espacial|m[oó]dulo|a bordo|tripula[cç][aã]o|dentro da (nave|esta))", "estacao", None),
    (r"\b(gravidade zero|flutu|microgravidade)", "estacao", None),
    (r"\b(lua|lunar|cratera|artemis)", "lua", "modulo_lunar"),
    (r"\b(marte|marciano|rover)", "marte", "rover"),
    (r"\b([oó]rbita|sat[eé]lite|volta na terra)", "orbita", "satelite"),
    (r"\b(c[aá]psula|retorno|reentrada|pouso|amerissa)", "objeto", "capsula"),
    (r"\b(telesc[oó]pio|gal[aá]xia|estrela)", "objeto", "telescopio_espacial"),
    (r"\b(j[uú]piter|saturno|planetas|sistema solar)", "comparacao", "jupiter"),
    (r"\d|\b(mil|milh[oõ]es|bilh[oõ]es|cem|vezes)\b", "destaque", None),
    (r"\?$", "pensando", None),
]


def escolher_heuristico(texto, i, total):
    t = texto.lower().strip()
    if i == 0:
        return {"modelo": "apresentador", "sujeito": _sujeito_do_texto(t) or "terra", "rotulo": "", "humor": "surprised", "icone": ""}
    if i == total - 1:
        return {"modelo": "apresentador", "sujeito": _sujeito_do_texto(t) or "terra", "rotulo": "", "humor": "happy", "icone": ""}
    for pad, modelo, suj in REGRAS:
        if re.search(pad, t):
            return {"modelo": modelo, "sujeito": _sujeito_do_texto(t) or suj or "estacao_espacial",
                    "rotulo": _numero(t) if modelo == "destaque" else "", "humor": "surprised" if modelo in ("alerta", "destaque") else "happy",
                    "icone": "alerta" if modelo == "alerta" else ("interrogacao" if modelo == "pensando" else "")}
    ciclo = ["apresentador", "conversa", "objeto", "apresentador", "estacao", "orbita"]
    return {"modelo": ciclo[i % len(ciclo)], "sujeito": _sujeito_do_texto(t) or ["estacao_espacial", "terra", "capsula", "satelite"][i % 4],
            "rotulo": "", "humor": ["happy", "neutral", "surprised", "thinking"][i % 4], "icone": ""}


def _sujeito_do_texto(t):
    for pal, suj in [("foguete", "foguete"), ("cápsula", "capsula"), ("capsula", "capsula"), ("estação", "estacao_espacial"),
                     ("satélite", "satelite"), ("telescópio", "telescopio_espacial"), ("rover", "rover"), ("lua", "lua"),
                     ("marte", "marte"), ("júpiter", "jupiter"), ("saturno", "saturno"), ("sol ", "sol"), ("terra", "terra"),
                     ("asteroide", "asteroide"), ("antena", "antena_parabolica")]:
        if pal in t:
            return suj
    return None


def _numero(t):
    m = re.search(r"(\d[\d.,]*\s*\w+)", t)
    if m:
        return m.group(1)[:18].upper()
    m = re.search(r"\b((um|dois|tr[eê]s|quatro|cinco|seis|sete|oito|nove|dez|cem|mil)\s+\w+)", t)
    return m.group(1)[:18].upper() if m else ""


# ---------------------------------------------------------------- divisão em cenas
def cenas_por_frase(frases, duracao, minimo, maximo):
    """Agrupa frases curtas e divide as longas: um corte a cada `minimo`–`maximo` segundos."""
    blocos, ini, textos = [], 0.0, []
    for i, f in enumerate(frases):
        textos.append(f["texto"])
        fim = duracao if i == len(frases) - 1 else (f["fim"] + frases[i + 1]["inicio"]) / 2
        if fim - ini < minimo and i < len(frases) - 1:
            continue
        partes = max(1, round((fim - ini) / maximo + 0.49)) if fim - ini > maximo * 1.15 else 1
        passo = (fim - ini) / partes
        for p in range(partes):
            blocos.append((round(ini + p * passo, 2), round(ini + (p + 1) * passo, 2), " ".join(textos)))
        ini, textos = fim, []
    if len(blocos) > 1 and blocos[-1][1] - blocos[-1][0] < minimo * 0.6:
        a, b = blocos.pop(), blocos.pop()
        blocos.append((b[0], a[1], b[2] + " " + a[2]))
    return blocos


# ---------------------------------------------------------------- cenas-modelo
class Ctx:
    def __init__(self, formato, espacial):
        self.v = formato["altura"] > formato["largura"]  # vertical?
        self.espacial = espacial
        self.host = "astronauta" if espacial else "cientista"
        self.par = "astronauta_laranja" if espacial else "cientista_mulher"


def _fala(pid, preset, pos, a, b, gesto=None, olha="camera", flutua=None, humor=None):
    acoes = [{"clip": "talk", "de": a, "ate": b, "fala": True}]
    if gesto:
        acoes = [{"clip": gesto, "de": round(a + 0.2, 2), "ate": round(min(b, a + 2.4), 2), "camada": 1, "mascara": ["armR", "armL"]},
                 {"clip": "talk", "de": a, "ate": b, "fala": True}]
    p = {"id": pid, "preset": preset, "pos": pos, "viraPara": [{"em": a, "alvo": olha}], "acoes": acoes}
    if flutua is not None:
        p["flutua"] = flutua
    if humor:
        p["humor"] = humor
    return p


def _reage(pid, preset, pos, a, b, reacao, olha):
    return {"id": pid, "preset": preset, "pos": pos, "viraPara": [{"em": a, "alvo": olha}],
            "acoes": [{"clip": reacao, "de": round(a + 0.6, 2), "ate": round(min(b, a + 2.8), 2), "expressao": {"surprised": "surprised", "nod": "happy", "think": "thinking", "cheer": "laugh", "shrug": "neutral"}.get(reacao, "happy")}]}


def _fundo_espacial(ctx, sujeito):
    if sujeito in ORBITAIS:
        return "orbita"
    if sujeito in ("rover", "marte"):
        return "marte"
    if sujeito in ("modulo_lunar", "lua"):
        return "espaco"
    return "espaco" if ctx.espacial else "interior"


def m_apresentador(a, b, k, beat, ctx):
    suj = beat["sujeito"]
    lado = 1 if k % 2 == 0 else -1
    fundo = ["estacao", "espaco", "orbita"][k % 3] if ctx.espacial else "interior"
    mini = _obj_sujeito("mini", suj, [lado * (0.62 if ctx.v else 1.2), 1.55 if ctx.v else 1.3, -0.5],
                        extra={"anim": {"gira": 30, "oscila": {"eixo": "y", "amp": 0.08, "freq": 0.4}}, "aparece": round(a + 0.4, 2)})
    cena = {
        "ambiente": {"fundo": fundo},
        "objetos": [mini],
        "personagens": [_fala("host", ctx.host, [0, 0, 0], a, b, gesto="point" if k % 2 else None, flutua=False)],
        "camera": {"tipo": "enquadrar", "alvo": "host", "plano": "medio", "angulo": [12, -16, 6, -8][k % 4],
                   "elevacao": 7, "deriva": [-9, 9][k % 2], "aproxima": 0.86,
                   "olhaDesloca": [lado * (0.0 if ctx.v else 0.45), 0.15, 0]},
    }
    if beat.get("rotulo"):
        cena["elementos"] = [{"tipo": "etiqueta", "texto": beat["rotulo"], "ancora": "mini", "alturaRel": 1.25, "de": round(a + 0.6, 2), "ate": b}]
    return cena


def m_objeto(a, b, k, beat, ctx):
    suj = beat["sujeito"]
    fundo = "orbita" if suj in ORBITAIS or suj in PLANETAS - {"lua", "marte"} else _fundo_espacial(ctx, suj)
    pos = [0, 1.2 if fundo == "orbita" else 0, 0]
    obj = _obj_sujeito("heroi", suj, pos, mini=False,
                       extra={"anim": {"oscila": {"eixo": "y", "amp": 0.15, "freq": 0.25}}} if pos[1] else None)
    cena = {
        "ambiente": {"fundo": fundo},
        "objetos": [obj, {"id": "rc", "asset": "rocha", "pos": [-4, 0, 3], "variante": "marte" if fundo == "marte" else None}],
        "camera": {"tipo": "enquadrar", "alvo": "heroi", "plano": "geral", "angulo": [30, -35, 50][k % 3],
                   "elevacao": [10, 18, 6][k % 3], "deriva": [-35, 35, -25][k % 3], "aproxima": 0.8},
        "efeitos": [{"tipo": "zoom", "de": a, "ate": b, "para": 1.06}],
    }
    if fundo != "espaco":
        cena["objetos"] = cena["objetos"][:1]
    if beat.get("rotulo"):
        cena["elementos"] = [{"tipo": "etiqueta", "texto": beat["rotulo"], "ancora": "heroi", "alturaRel": 1.1, "de": round(a + 0.5, 2), "ate": b}]
    return cena


def m_lancamento(a, b, k, beat, ctx):
    sobe = round(a + (b - a) * 0.3, 2)
    return {
        "ambiente": {"fundo": "litoral" if k % 2 else "campo", "horario": "tarde" if k % 2 else "dia"},
        "objetos": [{"id": "torre", "asset": "torre_lancamento", "pos": [0, 0, 0]},
                    {"id": "fog", "asset": "foguete", "pos": [0, 1, 0], "params": {"acesa": True},
                     "anim": {"pos": [[sobe, [0, 1, 0]], [b, [0, 30, 0]]]}}],
        "fluxos": [{"material": "fumaca", "origem": [0, 1, 0], "taxa": 40, "dispersao": 4, "tamanho": 0.8, "de": a, "ate": b},
                   {"material": "fogo", "origem": {"ancora": "fog", "desloca": [0, 0, 0]}, "taxa": 30, "de": a, "ate": b}],
        "efeitos": [{"tipo": "tremor", "de": sobe, "ate": round(min(b, sobe + 1.5), 2), "intensidade": 0.45}],
        "camera": {"tipo": "enquadrar", "alvo": "fog", "plano": "geral", "angulo": [25, -30][k % 2], "elevacao": 3,
                   "deriva": [-12, 12][k % 2], "aproxima": 1.25},
    }


def m_orbita(a, b, k, beat, ctx):
    suj = beat["sujeito"] if beat["sujeito"] in ("estacao_espacial", "satelite", "capsula", "telescopio_espacial", "lua") else "estacao_espacial"
    x0, x1 = (-7, 7) if k % 2 == 0 else (7, -7)
    nave = _obj_sujeito("nave", suj, [x0, 6.5, 2], mini=True,
                        extra={"escala": HEROI.get(suj, 0.5) * 0.45, "anim": {"pos": [[a, [x0, 6.5, 2]], [b, [x1, 7.2, 1]]], "gira": 12}})
    if suj == "lua":
        nave["params"] = {"raio": 1.0, "velocidade": 10}
    return {
        "ambiente": {"fundo": "orbita"},
        "objetos": [nave],
        "camera": {"tipo": "fixa", "pos": [[0, 8, 17], [5, 6, 16], [-5, 10, 16]][k % 3], "olha": [0, 6.5, 0]},
        "elementos": [{"tipo": "etiqueta", "texto": beat["rotulo"], "ancora": "nave", "alturaRel": 1.4, "de": round(a + 0.6, 2), "ate": b}] if beat.get("rotulo") else [],
    }


def m_estacao(a, b, k, beat, ctx):
    suj = beat["sujeito"] if beat["sujeito"] not in ("foguete", "estacao_espacial", "rover") else "terra"
    flut = _obj_sujeito("flut", suj, [-2.1, 2.4, -1.4], extra={"anim": {"gira": 40, "eixo": "x", "oscila": {"eixo": "y", "amp": 0.2, "freq": 0.3}}})
    reacao = ["surprised", "nod", "cheer", "think"][k % 4]
    return {
        "ambiente": {"fundo": "estacao"},
        "objetos": [flut, {"id": "cx", "asset": "caixa_madeira", "pos": [2.2, 0.9, -1.6], "escala": 0.4,
                           "anim": {"gira": 25, "eixo": "z", "oscila": {"eixo": "y", "amp": 0.25, "freq": 0.2}}}],
        "personagens": [_fala("host", ctx.host, [-0.3, 0, 0.6], a, b, gesto=None if k % 2 else "point", flutua=True),
                        _reage("par", ctx.par, [1.5, 0, -0.9], a, b, reacao, "host")],
        "camera": {"tipo": "enquadrar", "alvo": "host", "plano": "geral", "angulo": [18, -14][k % 2],
                   "elevacao": 5, "deriva": [-10, 10][k % 2], "aproxima": 0.9, "olhaDesloca": [0.8, 0.4, -0.3]},
    }


def m_lua(a, b, k, beat, ctx):
    return {
        "ambiente": {"fundo": "espaco"},
        "objetos": [{"id": "lm", "asset": "modulo_lunar", "pos": [-4, 0, -4]}, {"id": "cr", "asset": "cratera", "pos": [4, 0, -2]},
                    {"id": "rc", "asset": "rocha", "pos": [3, 0, 3]}],
        "personagens": [{"id": "ast", "preset": "astronauta", "pos": [-2.5, 0, 2.5], "flutua": False,
                         "movimentos": [{"de": a, "ate": round(b - 0.6, 2), "para": [1.5, 2.8]}],
                         "acoes": [{"clip": "wave", "de": round(b - 0.6, 2), "ate": b, "expressao": "happy"}]}],
        "camera": {"tipo": "enquadrar", "alvo": "ast", "plano": "geral", "angulo": [35, -30][k % 2], "elevacao": 4, "deriva": [-15, 15][k % 2]},
    }


def m_marte(a, b, k, beat, ctx):
    return {
        "ambiente": {"fundo": "marte"},
        "objetos": [{"id": "rv", "asset": "rover", "variante": "dourado", "pos": [-5, 0, 0], "movimentos": [{"de": a, "ate": b, "para": [2, 2]}]},
                    {"id": "rc", "asset": "rocha", "variante": "marte", "pos": [4, 0, -2]},
                    {"id": "cr", "asset": "cratera", "variante": "marte", "pos": [-2, 0, -6]}],
        "fluxos": [{"material": "poeira", "origem": {"ancora": "rv", "desloca": [0, 0.2, -1.4]}, "taxa": 9, "tamanho": 0.3, "de": a, "ate": b}],
        "camera": {"tipo": "enquadrar", "alvo": "rv", "plano": "geral", "angulo": [40, -30][k % 2], "elevacao": 7, "deriva": 18},
        "elementos": [{"tipo": "etiqueta", "texto": beat["rotulo"], "ancora": "rv", "alturaRel": 1.6, "de": round(a + 0.5, 2), "ate": b}] if beat.get("rotulo") else [],
    }


def m_comparacao(a, b, k, beat, ctx):
    base = beat["sujeito"] if beat["sujeito"] in PLANETAS else "terra"
    grupo = [base] + [p for p in ["terra", "marte", "lua", "jupiter", "saturno"] if p != base][:2]
    passo = (b - a) / 4
    objs, elems = [], []
    for i, p in enumerate(grupo):
        # vertical: um em cima do outro (em zigue-zague); horizontal: lado a lado
        pos = [(-0.55, 0.0, 0.55)[i], 3.2 - i * 1.6, 0] if ctx.v else [(i - 1) * 3.2, 0.6, 0]
        objs.append({"id": f"p{i}", "asset": "planeta", "variante": p, "pos": pos,
                     "params": {"raio": [0.5, 0.65, 0.42][i] if ctx.v else [0.9, 1.2, 0.7][i], "velocidade": 20},
                     "aparece": round(a + 0.2 + i * passo, 2)})
        elems.append({"tipo": "etiqueta", "texto": p.upper(), "ancora": f"p{i}", "alturaRel": 1.0, "dx": 0.18 if ctx.v else 0, "de": round(a + 0.4 + i * passo, 2), "ate": b})
    return {
        "ambiente": {"fundo": "espaco"},
        "objetos": objs, "elementos": elems,
        "camera": {"tipo": "fixa", "pos": [0, 2.6, 9.5] if ctx.v else [0, 2.2, 9], "olha": [0, 2.3, 0] if ctx.v else [0, 1.2, 0]},
        "efeitos": [{"tipo": "zoom", "de": a, "ate": b, "para": 1.08}],
    }


def m_alerta(a, b, k, beat, ctx):
    return {
        "ambiente": {"fundo": "estacao"},
        "personagens": [_fala("host", ctx.host, [-0.4, 0, 0.5], a, b, flutua=True, humor="worried"),
                        _reage("par", ctx.par, [1.4, 0, -0.6], a, b, "surprised", "camera")],
        "objetos": [{"id": "cx", "asset": "caixa_madeira", "pos": [1.8, 1.6, 1], "escala": 0.4, "anim": {"gira": 60, "eixo": "x"}}],
        "efeitos": [{"tipo": "alarme", "de": a, "ate": b}, {"tipo": "tremor", "de": a, "ate": round(min(b, a + 0.8), 2), "intensidade": 0.3}],
        "elementos": [{"tipo": "icone", "icone": "alerta", "pos": [0.5, 0.22 if ctx.v else 0.2], "tamanho": 0.18 if ctx.v else 0.1, "de": round(a + 0.2, 2), "ate": b}],
        "camera": {"tipo": "enquadrar", "alvo": "host", "plano": "medio", "angulo": -12, "elevacao": 5, "deriva": 8, "aproxima": 0.85, "olhaDesloca": [0.5, 0.2, 0]},
    }


def m_conversa(a, b, k, beat, ctx):
    fundo = ["estacao", "orbita", "espaco"][k % 3] if ctx.espacial else "interior"
    reacao = ["surprised", "nod", "think", "cheer"][k % 4]
    flut = fundo == "estacao"
    return {
        "ambiente": {"fundo": fundo},
        "personagens": [_fala("host", ctx.host, [-0.8, 0, 0], a, b, gesto="point", olha="par", flutua=flut or fundo == "orbita"),
                        _reage("par", ctx.par, [0.9, 0, 0.2], a, b, reacao, "host")],
        "camera": {"tipo": "enquadrar", "alvo": "host", "plano": "geral", "angulo": [28, -28][k % 2] * (-1 if k % 4 > 1 else 1),
                   "elevacao": 6, "deriva": [-8, 8][k % 2], "olhaDesloca": [0.85, 0.2, 0]},
        "elementos": [{"tipo": "icone", "icone": beat["icone"], "ancora": "par", "alturaRel": 1.25, "tamanho": 0.12 if ctx.v else 0.07,
                       "de": round(a + 0.8, 2), "ate": b}] if beat.get("icone") else [],
    }


def m_destaque(a, b, k, beat, ctx):
    texto = (beat.get("rotulo") or "").strip() or "!"
    fundo = ["orbita", "estacao"][k % 2] if ctx.espacial else "interior"
    return {
        "ambiente": {"fundo": fundo},
        "personagens": [_reage("host", ctx.host, [0, 0, 0], a, b, "surprised" if k % 2 == 0 else "cheer", "camera")],
        "textos": [{"texto": texto.upper()[:22], "de": round(a + 0.2, 2), "ate": b, "estilo": "destaque"}],
        "elementos": [{"tipo": "icone", "icone": beat.get("icone") or "estrela", "pos": [0.78, 0.28 if ctx.v else 0.25], "tamanho": 0.14 if ctx.v else 0.08,
                       "de": round(a + 0.4, 2), "ate": b}],
        "camera": {"tipo": "enquadrar", "alvo": "host", "plano": "geral", "angulo": [-10, 10][k % 2], "elevacao": 4, "aproxima": 0.9,
                   "olhaDesloca": [0, 0.6, 0]},
        "efeitos": [{"tipo": "zoom", "de": a, "ate": round(min(b, a + 0.6), 2), "para": 1.08}],
    }


def m_pensando(a, b, k, beat, ctx):
    fundo = "estacao" if ctx.espacial and k % 2 else ("espaco" if ctx.espacial else "interior")
    return {
        "ambiente": {"fundo": fundo},
        "personagens": [{"id": "host", "preset": ctx.host, "pos": [0, 0, 0], "flutua": fundo == "estacao",
                         "viraPara": [{"em": a, "alvo": "camera"}],
                         "acoes": [{"clip": "think", "de": a, "ate": b, "expressao": "thinking"},
                                   {"clip": "talk", "de": a, "ate": b, "fala": True, "camada": 1, "mascara": ["head", "face"]}]}],
        "elementos": [{"tipo": "icone", "icone": beat.get("icone") or "interrogacao", "ancora": "host", "alturaRel": 1.08,
                       "dx": 0.12 if ctx.v else 0.06, "tamanho": 0.13 if ctx.v else 0.07, "de": round(a + 0.4, 2), "ate": b}],
        "camera": {"tipo": "enquadrar", "alvo": "host", "plano": "medio", "angulo": [15, -15][k % 2], "elevacao": 4, "deriva": [-6, 6][k % 2], "aproxima": 0.85},
    }


MONTADORES = {"apresentador": m_apresentador, "objeto": m_objeto, "lancamento": m_lancamento, "orbita": m_orbita,
              "estacao": m_estacao, "lua": m_lua, "marte": m_marte, "comparacao": m_comparacao, "alerta": m_alerta,
              "conversa": m_conversa, "destaque": m_destaque, "pensando": m_pensando}


def _limpo(beat):
    b = dict(beat or {})
    if b.get("modelo") not in MODELOS:
        b["modelo"] = "apresentador"
    if b.get("sujeito") not in SUJEITOS:
        b["sujeito"] = "terra"
    if b.get("humor") not in HUMORES:
        b["humor"] = "happy"
    if b.get("icone") not in ICONES:
        b["icone"] = ""
    b["rotulo"] = re.sub(r"\s+", " ", str(b.get("rotulo") or ""))[:26]
    return b


def montar(frases, duracao, pauta, formato, beats=None, espacial=True):
    """Monta o storyboard completo. `beats` é a lista de escolhas por cena (da IA); se faltar, usa a regra automática."""
    ctx = Ctx(formato, espacial)
    blocos = cenas_por_frase(frases, duracao, *((2.4, 4.2) if ctx.v else (3.0, 5.5)))
    usados = {}
    cenas, humores = [], []
    for i, (a, b, texto) in enumerate(blocos):
        beat = _limpo(beats[i] if beats and i < len(beats) else escolher_heuristico(texto, i, len(blocos)))
        # não repete o mesmo tipo de cena em seguida
        if cenas and beat["modelo"] == cenas[-1]["_modelo"] and beat["modelo"] not in ("apresentador",):
            beat["modelo"] = "apresentador" if beat["modelo"] != "conversa" else "pensando"
        k = usados.get(beat["modelo"], 0) + i
        usados[beat["modelo"]] = usados.get(beat["modelo"], 0) + 1
        c = MONTADORES[beat["modelo"]](a, b, k, beat, ctx)
        c["_modelo"] = beat["modelo"]
        c.update({"inicio": a, "fim": b})
        c["objetos"] = [{kk: vv for kk, vv in o.items() if vv is not None} for o in c.get("objetos", [])]
        if i:
            c["transicao"] = "flash" if beat["modelo"] in ("lancamento", "alerta") else "corte"
        humores.append([a, beat["humor"]])
        cenas.append(c)
    if pauta.get("gancho"):
        cenas[0].setdefault("textos", []).insert(0, {"texto": pauta["gancho"].upper()[:40], "de": 0.15, "ate": round(min(cenas[0]["fim"], 3.2), 2), "estilo": "titulo"})
    if pauta.get("pergunta_final"):
        u = cenas[-1]
        u["textos"] = [t for t in u.get("textos", []) if t.get("estilo") != "destaque"]
        u["textos"].append({"texto": pauta["pergunta_final"].upper(), "de": u["inicio"], "ate": u["fim"], "estilo": "pergunta"})
    for c in cenas:
        c.pop("_modelo", None)
        for k in ("elementos", "textos", "fluxos", "efeitos"):
            if k in c and not c[k]:
                c.pop(k)
    return {
        "versao": 1, "titulo": pauta.get("titulo", ""), "formato": dict(formato), "duracao": round(duracao, 2),
        "audio": "narracao.wav", "palavras": "palavras.json", "boca": "boca.json",
        "legendas": {"ativo": True, "palavrasPorBloco": 1}, "ambiente": {"horario": "dia"},
        "humores": humores, "cenas": cenas,
    }


# ---------------------------------------------------------------- escolha pela IA (Gemini/Claude)
def pedir_beats(cerebro, cfg, chave, pauta, blocos):
    """Pede à IA o tipo de cena de cada pedaço. Resposta pequena e estruturada (gasta pouca cota)."""
    lista = "\n".join(f"{i}: [{a:.1f}–{b:.1f}s] {t}" for i, (a, b, t) in enumerate(blocos))
    modelos = "\n".join(f"- {k}: {v}" for k, v in MODELOS.items())
    schema = {"type": "object", "properties": {"cenas": {"type": "array", "items": {
        "type": "object",
        "properties": {
            "modelo": {"type": "string", "enum": list(MODELOS)},
            "sujeito": {"type": "string", "enum": SUJEITOS},
            "rotulo": {"type": "string", "description": "texto curtíssimo na tela (até 3 palavras) ou vazio"},
            "humor": {"type": "string", "enum": HUMORES},
            "icone": {"type": "string", "enum": ICONES},
        },
        "required": ["modelo", "sujeito", "rotulo", "humor", "icone"]}}}, "required": ["cenas"]}
    r = cerebro._ia(
        cfg, chave,
        "Você é o diretor de um canal de animação 3D de ciência. Para cada pedaço da narração, escolha o TIPO de cena "
        "que melhor MOSTRA o que está sendo dito, o sujeito que aparece, um rótulo curtíssimo (dado concreto, nome, número) "
        "ou vazio, o humor de quem fala e um ícone opcional. Varie: não repita o mesmo tipo duas vezes seguidas, use "
        "'apresentador' no começo e no fim, prefira cenas de ação (lancamento, orbita, estacao, lua, marte, alerta) quando "
        "o texto descreve algo acontecendo, e 'destaque' quando há um número marcante.",
        f"Vídeo: {pauta.get('titulo', '')}\n\nTipos de cena:\n{modelos}\n\nPedaços da narração (responda com {len(blocos)} cenas, na ordem):\n{lista}",
        "registrar_cenas", schema, max_tokens=4000)
    return r["cenas"][:len(blocos)]


def dirigir(frases, duracao, pauta, formato, cfg=None, chave=None, cerebro=None, espacial=True):
    """Storyboard final: tenta as escolhas da IA; se a IA falhar, usa a regra automática (sempre funciona)."""
    v = formato["altura"] > formato["largura"]
    blocos = cenas_por_frase(frases, duracao, *((2.4, 4.2) if v else (3.0, 5.5)))
    beats = None
    if cerebro and chave:
        try:
            beats = pedir_beats(cerebro, cfg, chave, pauta, blocos)
            print(f"[diretor] IA escolheu {len(beats)} cenas: {', '.join(b.get('modelo', '?') for b in beats)}", flush=True)
        except Exception as e:
            print(f"[diretor] IA não respondeu ({str(e)[:120]}); usando a escolha automática", flush=True)
    return montar(frases, duracao, pauta, formato, beats, espacial)


def eh_espacial(texto):
    return bool(re.search(r"espa[cç]|astronaut|nasa|[oó]rbita|lua|marte|foguete|esta[cç][aã]o|planeta|sat[eé]lite|gal[aá]x|estrela", texto.lower()))
