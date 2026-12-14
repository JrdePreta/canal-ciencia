"""Shorts em animação 3D (kit3d/): narração em PT-BR -> voz -> storyboard (IA + validador) -> render.

O kit fica em kit3d/ (motor em Three.js renderizado num Chrome sem janela). Este módulo só conversa com ele
pela linha de comando (node tools/...), sem mexer no motor.

Etapas por Short:
  1. narracao.txt (escrita pela IA em cerebro.pautas_3d)
  2. voz: node tools/voz.mjs gerar  -> narracao.wav, palavras.json, frases.json, voz.json
  3. storyboard.json: a IA escreve a partir do catálogo e das frases; o validador confere; se reprovar,
     a IA corrige com a lista de erros; se ainda falhar, entra um storyboard de reserva montado aqui.
  4. teste rápido do motor (render de 1 quadro) e, depois, o render do vídeo.
"""
import json
import os
import shutil
import subprocess
import time

from . import cerebro

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KIT = os.path.join(RAIZ, "kit3d")
VERTICAL = {"largura": 1080, "altura": 1920, "fps": 24}   # Shorts (HD)
HORIZONTAL = {"largura": 1920, "altura": 1080, "fps": 24}  # vídeo longo (HD)


# ---------------------------------------------------------------- utilidades
def _node(*args, timeout=600):
    r = subprocess.run(["node", *args], cwd=KIT, capture_output=True, text=True, timeout=timeout)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def _ler(caminho):
    with open(caminho, encoding="utf-8") as f:
        return f.read()


def _json(caminho):
    with open(caminho, encoding="utf-8") as f:
        return json.load(f)


def _salvar(caminho, obj):
    with open(caminho, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)


def validar(projeto):
    """Roda o validador do kit. Devolve (ok, erros, avisos)."""
    _, saida = _node("tools/validar.mjs", projeto, "--json", timeout=180)
    i = saida.find('{\n  "ok"')
    if i < 0:
        return False, [saida.strip()[-600:] or "validador não respondeu"], []
    r = json.loads(saida[i:saida.index("\n}", i) + 2])
    return r["ok"], r["erros"], r["avisos"]


def testar_motor(projeto):
    """Desenha 2 quadros de cada cena no navegador para pegar erros que só aparecem no motor."""
    cod, saida = _node("tools/render.mjs", projeto, "--quadros", "--cpu", timeout=600)
    return cod == 0, saida.strip()[-600:]


# ---------------------------------------------------------------- voz
def gerar_voz(projeto, narracao, cfg, ajustar=None, limite=None):
    """Gera a narração; se passar do limite, acelera um pouco e, em último caso, pede à IA para encurtar."""
    sh = cfg["shorts"]
    limite = limite or sh["segundos_max"] - 0.8
    pasta = os.path.join(KIT, projeto)
    texto = narracao
    velocidade = float(sh.get("velocidade", 1.0))
    for tentativa in range(4):
        with open(os.path.join(pasta, "narracao.txt"), "w", encoding="utf-8") as f:
            f.write(texto.strip() + "\n")
        cod, saida = _node("tools/voz.mjs", "gerar", projeto, "--voz", sh.get("voz", "pf_dora"),
                           "--velocidade", f"{velocidade:.2f}", timeout=900)
        if cod != 0:
            raise RuntimeError(f"voz falhou: {saida[-800:]}")
        dur = _json(os.path.join(pasta, "voz.json"))["duracao"]
        if dur <= limite:
            return dur
        print(f"[3d] narração com {dur:.1f}s (limite {limite:.0f}s)", flush=True)
        if dur <= limite * 1.12 and velocidade < 1.12:
            velocidade = min(1.15, velocidade * dur / limite + 0.01)
        elif ajustar:
            texto = ajustar(texto, limite - 3)
            velocidade = float(sh.get("velocidade", 1.0))
        else:
            break
    raise RuntimeError(f"narração continua longa demais ({dur:.1f}s)")


# ---------------------------------------------------------------- storyboard pela IA
_GUIA = None


def _guia():
    """Manual que a IA lê para dirigir as cenas (catálogo + formato + receitas + um exemplo)."""
    global _GUIA
    if _GUIA is None:
        partes = [
            "# CATÁLOGO (só existe o que está aqui)\n" + _ler(os.path.join(KIT, "catalog", "RESUMO.md")),
            "# FORMATO DO STORYBOARD\n" + _ler(os.path.join(KIT, "docs", "storyboard.md")),
            "# COMO ANIMAR O PROCESSO\n" + _ler(os.path.join(KIT, "docs", "processos.md")),
            "# EXEMPLO DE STORYBOARD VÁLIDO (cenas no espaço)\n" + _ler(os.path.join(KIT, "templates", "storyboard.espaco.json")),
        ]
        _GUIA = "\n\n".join(partes)
    return _GUIA


SISTEMA_SB = (
    "Você é o diretor de animação de um canal de ciência. Você escreve o storyboard.json de um Short vertical "
    "renderizado por um motor 3D próprio (low-poly, colorido). Responda APENAS com o objeto JSON do storyboard. "
    "Regras inegociáveis: (1) use só assets, variantes, presets, clips, materiais de fluxo, ícones e estilos do catálogo; "
    "(2) cada cena acompanha uma ou duas frases da narração (3 a 6 s), cobre o tempo sem buracos e mostra na tela o que "
    "a frase diz; (3) toda cena tem pelo menos 2 tipos de animação entre movimento, fluxo, transformação (aparece/etapa/anim), "
    "máquina (assets que se mexem sozinhos) e ação de personagem; (4) sempre um ambiente.fundo real; temas de espaço usam "
    "'espaco' ou 'marte'; (5) quem fala para o público usa clip talk com fala:true e viraPara camera; (6) a primeira cena "
    "tem o texto de abertura (se houver) estilo titulo; a última tem a pergunta final (se houver) estilo pergunta; (7) varie ângulos e "
    "planos a cada corte e confira ids: alvo da câmera, ancora de fluxo e elementos precisam existir na mesma cena.\n\n"
)


def _pedido(pauta, frases, duracao, erros=None, anterior=None):
    linhas = [f"[{f['inicio']:.2f}–{f['fim']:.2f}s] {f['texto']}" for f in frases]
    formato = pauta.get("formato", VERTICAL)
    tipo = "Short vertical" if formato["altura"] > formato["largura"] else "Capítulo de vídeo longo horizontal (16:9)"
    txt = (
        f"{tipo}: {pauta['titulo']}\n"
        f"Cenário principal sugerido: {pauta.get('cenario', 'espaco')}\n"
        + (f"Texto de abertura (estilo titulo, na primeira cena): {pauta['gancho']}\n" if pauta.get("gancho") else "Sem texto de abertura.\n")
        + (f"Pergunta final (estilo pergunta, na última cena): {pauta['pergunta_final']}\n" if pauta.get("pergunta_final") else "Sem pergunta final.\n")
        + f"Duração total: {duracao:.2f} s (a última cena termina exatamente aí)\n"
        f"Formato fixo: {json.dumps(formato)}; audio 'narracao.wav'; palavras 'palavras.json'; "
        "legendas {\"ativo\": true, \"palavrasPorBloco\": 1}.\n\n"
        "FRASES DA NARRAÇÃO (com o tempo exato de cada uma):\n" + "\n".join(linhas)
    )
    if erros:
        txt += (
            "\n\nO storyboard abaixo foi REPROVADO pelo validador. Corrija TODOS os erros e devolva o storyboard completo.\n"
            "ERROS:\n- " + "\n- ".join(erros) + "\n\nSTORYBOARD REPROVADO:\n" + json.dumps(anterior, ensure_ascii=False)
        )
    return txt


def _arrumar(sb, duracao, formato=VERTICAL):
    """Correções mecânicas que não precisam da IA: formato, áudio, encaixe das cenas e duração."""
    sb["versao"] = 1
    sb["formato"] = dict(formato)
    sb["duracao"] = round(duracao, 2)
    sb["audio"] = "narracao.wav"
    sb["palavras"] = "palavras.json"
    sb.setdefault("legendas", {"ativo": True, "palavrasPorBloco": 1})
    sb["legendas"]["ativo"] = True
    cenas = [c for c in sb.get("cenas", []) if isinstance(c, dict)]
    cenas.sort(key=lambda c: float(c.get("inicio", 0)))
    if cenas:
        cenas[0]["inicio"] = 0
        for a, b in zip(cenas, cenas[1:]):
            b["inicio"] = a["fim"] = round(float(b.get("inicio", a.get("fim", 0))), 2)
        cenas[-1]["fim"] = sb["duracao"]
        cenas = [c for c in cenas if c["fim"] - c["inicio"] > 0.05]
    sb["cenas"] = cenas
    return sb


_CAT = None


def _catalogo():
    global _CAT
    if _CAT is None:
        c = _json(os.path.join(KIT, "catalog", "catalog.json"))
        _CAT = {
            "assets": {a["id"]: a for a in c["scenery"]},
            "presets": {p["id"] for p in c["characters"]},
            "clips": {k["id"] for k in c["clips"]},
            "expressoes": set(c["expressions"]),
        }
    return _CAT


_SINONIMOS_EXPR = {"serious": "neutral", "calm": "neutral", "curious": "thinking", "excited": "happy", "smile": "happy",
                   "smiling": "happy", "amazed": "surprised", "shocked": "surprised", "scared": "worried",
                   "confused": "thinking", "proud": "happy", "tired": "sleepy", "concerned": "worried"}
_SINONIMOS_CLIP = {"speak": "talk", "explain": "talk", "talking": "talk", "jump": "cheer", "celebrate": "cheer",
                   "look": "look_around", "kneel": "crouch", "pointing": "point", "waving": "wave", "thinking": "think",
                   "stand": "idle", "float": "idle", "fly": "idle"}
_PESADOS = {"casa_simples", "casa_colonial", "sobrado", "casa_moderna", "predio_apartamentos", "arranha_ceu", "loja",
            "galpao", "ponte_viga", "rua_reta", "cruzamento", "chao", "campo_futebol", "torre_lancamento", "cratera"}


def _sem_nulos(x):
    """Tira campos null/vazios que a IA às vezes escreve (o motor quebra ao ler um null)."""
    if isinstance(x, dict):
        return {k: _sem_nulos(v) for k, v in x.items() if v is not None}
    if isinstance(x, list):
        return [_sem_nulos(v) for v in x if v is not None]
    return x


def _vet(v, tamanhos=(2, 3)):
    return isinstance(v, list) and len(v) in tamanhos and all(isinstance(n, (int, float)) for n in v)


def _limpar_listas(x):
    """Remove movimentos, viradas e keyframes malformados (o motor lê x[0] e quebra)."""
    if "pos" in x and not _vet(x["pos"]):
        x["pos"] = [0, 0, 0]
    for m in x.get("movimentos", []):
        if isinstance(m, dict) and _vet(m.get("para"), (3,)):
            m["para"] = [m["para"][0], m["para"][2]]  # [x, y, z] -> [x, z]
    x["movimentos"] = [m for m in x.get("movimentos", []) if isinstance(m, dict) and _vet(m.get("para"), (2,))
                       and isinstance(m.get("de"), (int, float)) and isinstance(m.get("ate"), (int, float)) and m["ate"] > m["de"]]
    if not x["movimentos"]:
        x.pop("movimentos")
    if "viraPara" in x:
        x["viraPara"] = [v for v in x["viraPara"] if isinstance(v, dict) and "em" in v and v.get("alvo") is not None]
    for k in ("etapa",):
        if k in x and not (isinstance(x[k], list) and x[k] and all(isinstance(p, list) and len(p) == 2 for p in x[k])):
            x.pop(k)
    an = x.get("anim")
    if isinstance(an, dict):
        if "pos" in an and not (isinstance(an["pos"], list) and an["pos"] and all(isinstance(p, list) and len(p) == 2 and _vet(p[1], (3,)) for p in an["pos"])):
            an.pop("pos")
        for k in ("giro", "escala"):
            if k in an and not (isinstance(an[k], list) and an[k] and all(isinstance(p, list) and len(p) == 2 for p in an[k])):
                an.pop(k)
        if not an:
            x.pop("anim")
    elif "anim" in x:
        x.pop("anim")


def _consertar(sb):
    """Corrige sozinho os erros bobos mais comuns da IA (nome inexistente, alvo perdido, cena parada, null),
    para gastar menos chamadas da IA (e menos cota)."""
    sb.update(_sem_nulos(sb))
    cat = _catalogo()
    for c in sb.get("cenas", []):
        a, b = float(c["inicio"]), float(c["fim"])
        objs = [o for o in c.get("objetos", []) if isinstance(o, dict) and o.get("asset") in cat["assets"]]
        for o in objs:
            if o.get("variante") and o["variante"] not in cat["assets"][o["asset"]].get("variants", []):
                o.pop("variante")
        c["objetos"] = objs
        chars = [p for p in c.get("personagens", []) if isinstance(p, dict)]
        for p in chars:
            if p.get("preset") not in cat["presets"]:
                p["preset"] = "cientista"
            for ac in p.get("acoes", []):
                if ac.get("clip") not in cat["clips"]:
                    ac["clip"] = _SINONIMOS_CLIP.get(str(ac.get("clip")).lower(), "idle")
                if ac.get("expressao") and ac["expressao"] not in cat["expressoes"]:
                    ac["expressao"] = _SINONIMOS_EXPR.get(str(ac["expressao"]).lower(), "neutral")
        c["personagens"] = chars
        for x in objs + chars:
            _limpar_listas(x)
        ids = [x.get("id") for x in objs + chars if x.get("id")]
        cam = c.get("camera") or {}
        if cam.get("tipo", "enquadrar") == "enquadrar" and cam.get("alvo") not in ids and ids:
            cam.update({"tipo": "enquadrar", "alvo": (chars or objs)[0]["id"]})
            cam.setdefault("plano", "medio" if chars else "geral")
            c["camera"] = cam
        for f in c.get("fluxos", []):
            for k in ("origem", "destino"):
                if isinstance(f.get(k), dict) and f[k].get("ancora") not in ids:
                    f.pop(k)
        for f in c.get("fluxos", []):
            if "caminho" in f:
                pts = [p if _vet(p, (3,)) else [p[0], 0.3, p[1]] for p in f["caminho"] if _vet(p)] if isinstance(f["caminho"], list) else []
                if len(pts) >= 2:
                    f["caminho"] = pts
                else:
                    f.pop("caminho")
            if f.get("modo") == "caminho" and "caminho" not in f:
                f.pop("modo")
            for k in ("origem", "destino"):
                if k in f and not isinstance(f[k], dict) and not _vet(f[k]):
                    f.pop(k)
        c["fluxos"] = [f for f in c.get("fluxos", []) if f.get("origem") or f.get("caminho")]
        c["elementos"] = [e for e in c.get("elementos", []) if (e.get("ancora") in ids) or (not e.get("ancora") and _vet(e.get("pos"), (2,)))]

        # densidade: cada cena precisa de pelo menos 2 tipos de animação (mesma conta do validador)
        tipos = set()
        if any(o.get("movimentos") for o in objs) or any(p.get("movimentos") for p in chars):
            tipos.add("movimento")
        if c.get("fluxos") or c.get("rastros"):
            tipos.add("fluxo")
        if any(o.get("anim") or "aparece" in o or "some" in o or o.get("etapa") for o in objs):
            tipos.add("transformação")
        if any(cat["assets"][o["asset"]].get("update") for o in objs):
            tipos.add("máquina")
        if any(ac.get("clip") not in ("talk", "idle", "look_around") for p in chars for ac in p.get("acoes", [])):
            tipos.add("ação")
        if len(tipos) < 2 and chars and "ação" not in tipos:
            chars[0].setdefault("acoes", []).append({"clip": "point", "de": round(a + 0.3, 2), "ate": round(min(b, a + 2.6), 2),
                                                     "camada": 1, "mascara": ["armR"]})
            tipos.add("ação")
        if len(tipos) < 2:
            leve = next((o for o in objs if o["asset"] not in _PESADOS and not o.get("anim")), None)
            if leve:
                leve["anim"] = {"oscila": {"eixo": "y", "amp": 0.15, "freq": 0.35}}
                tipos.add("transformação")
        if isinstance(c.get("camera"), dict) and c["camera"].get("tipo", "enquadrar") == "enquadrar" and not c["camera"].get("deriva"):
            c["camera"]["deriva"] = 10 if int(a) % 2 else -10
    return sb


PRAZO = {"fim": None}  # hora-limite para usar a IA nos storyboards (depois disso, só reserva)


def storyboard_ia(projeto, pauta, duracao, cfg, chave, tentativas=3):
    pasta = os.path.join(KIT, projeto)
    frases = _json(os.path.join(pasta, "frases.json"))
    sb, erros = None, None
    for k in range(tentativas):
        if PRAZO["fim"] and time.time() > PRAZO["fim"]:
            print("[3d] tempo da IA esgotado; segue com o storyboard de reserva", flush=True)
            break
        try:
            sb = cerebro.gerar_json(cfg, chave, SISTEMA_SB + _guia(), _pedido(pauta, frases, duracao, erros, sb))
        except Exception as e:  # resposta quebrada: tenta de novo do zero
            print(f"[3d] storyboard tentativa {k + 1}: {str(e)[:200]}", flush=True)
            sb, erros = None, None
            continue
        sb = _consertar(_arrumar(sb, duracao, pauta.get("formato", VERTICAL)))
        _salvar(os.path.join(pasta, "storyboard.json"), sb)
        ok, erros, _ = validar(projeto)
        if ok:
            ok, msg = testar_motor(projeto)
            if ok:
                print(f"[3d] storyboard aprovado na tentativa {k + 1} ({len(sb['cenas'])} cenas)", flush=True)
                return True
            erros = [f"O motor falhou ao desenhar: {msg}"]
        print(f"[3d] storyboard tentativa {k + 1} reprovado: {len(erros)} erro(s): {erros[:3]}", flush=True)
    if sb is not None and erros and "motor" in str(erros[0]):
        # registra o storyboard que travou o motor (sem segredos), para dar para corrigir o motor depois
        print("[3d] storyboard que travou o motor: " + json.dumps(sb, ensure_ascii=False, separators=(",", ":"))[:12000], flush=True)
    return False


# ---------------------------------------------------------------- storyboard de reserva (sem IA)
def _cenas_por_frase(frases, duracao, minimo=3.0, maximo=6.0):
    """Agrupa frases curtas e divide as longas, para cenas de 3 a 6 s."""
    blocos, ini = [], 0.0
    for i, f in enumerate(frases):
        fim = duracao if i == len(frases) - 1 else (f["fim"] + frases[i + 1]["inicio"]) / 2
        if fim - ini < minimo and i < len(frases) - 1:
            continue
        while fim - ini > maximo + 1.5:
            blocos.append((ini, ini + maximo * 0.75))
            ini += maximo * 0.75
        blocos.append((ini, fim))
        ini = fim
    if len(blocos) > 1 and blocos[-1][1] - blocos[-1][0] < 1.5:
        a, b = blocos.pop(), blocos.pop()
        blocos.append((b[0], a[1]))
    return [(round(a, 2), round(b, 2)) for a, b in blocos]


def _moldes(cenario):
    """Cenas-modelo (cada uma com máquina + ação, ou movimento + fluxo). i, a, b = índice, início, fim."""
    def fala(pid, preset, pos, a, b, acao=None, expr="happy"):
        acoes = [{"clip": "talk", "de": a, "ate": b, "fala": True, "expressao": expr}]
        if acao:
            acoes = [{"clip": acao, "de": a, "ate": b - 0.2},
                     {"clip": "talk", "de": a, "ate": b, "fala": True, "camada": 1, "mascara": ["head", "face"]}]
        return {"id": pid, "preset": preset, "pos": pos, "viraPara": [{"em": a, "alvo": "camera"}], "acoes": acoes}

    def lua(a, b, k):
        return {
            "ambiente": {"fundo": "espaco"},
            "objetos": [
                {"id": "lm", "asset": "modulo_lunar", "pos": [-3, 0, -3]},
                {"id": "cr", "asset": "cratera", "pos": [5, 0, -1]},
                {"id": "rc", "asset": "rocha", "pos": [-6, 0, 2]},
                {"id": "rv", "asset": "rover", "pos": [7, 0, 4], "movimentos": [{"de": a, "ate": b, "para": [3, 6]}]},
            ],
            "personagens": [fala("ast", "astronauta", [1.5, 0, 4], a, b, ["point", "wave", None][k % 3])],
            "fluxos": [{"material": "poeira", "origem": {"ancora": "rv", "desloca": [0, 0.2, -1.4]}, "taxa": 12, "de": a, "ate": b}],
            "camera": {"tipo": "enquadrar", "alvo": "ast", "plano": ["medio", "geral", "medio"][k % 3],
                       "angulo": [15, -25, 35][k % 3], "elevacao": 6, "deriva": [-12, 10, -8][k % 3], "aproxima": 0.9},
        }

    def orbita(a, b, k):
        return {
            "ambiente": {"fundo": "espaco"},
            "objetos": [
                {"id": "terra", "asset": "planeta", "variante": "terra", "params": {"raio": 4}, "pos": [-2, 0, -12]},
                {"id": "sat", "asset": ["satelite", "capsula", "estacao_espacial"][k % 3], "pos": [3, 7, 2],
                 "escala": [1.2, 1, 0.35][k % 3], "anim": {"oscila": {"eixo": "y", "amp": 0.5, "freq": 0.25}}},
                {"id": "ant", "asset": "antena_parabolica", "pos": [-7, 0, 4], "aparece": a + 0.3},
            ],
            "fluxos": [{"material": "luz", "origem": {"ancora": "ant", "desloca": [0, 4, 0]}, "destino": {"ancora": "sat", "desloca": [0, 1, 0]}, "taxa": 14, "de": a + 0.5, "ate": b}],
            "camera": {"tipo": "fixa", "pos": [[3, 3, 24], [-7, 2.5, 22], [9, 4, 23]][k % 3], "olha": [0, 6, -3]},
        }

    def lancamento(a, b, k):
        meio = a + (b - a) * 0.35
        return {
            "ambiente": {"fundo": "litoral" if k % 2 else "campo"},
            "objetos": [
                {"id": "torre", "asset": "torre_lancamento", "pos": [0, 0, 0]},
                {"id": "fog", "asset": "foguete", "pos": [0, 1, 0], "params": {"acesa": True},
                 "anim": {"pos": [[meio, [0, 1, 0]], [b, [0, 22, 0]]]}},
            ],
            "fluxos": [{"material": "fumaca", "origem": [0, 1, 0], "taxa": 45, "dispersao": 3, "de": a, "ate": b},
                       {"material": "fogo", "origem": {"ancora": "fog", "desloca": [0, 0, 0]}, "taxa": 30, "de": a, "ate": b}],
            "efeitos": [{"tipo": "tremor", "de": a, "ate": min(b, a + 1.2), "intensidade": 0.4}],
            "camera": {"tipo": "enquadrar", "alvo": "torre", "plano": "geral", "angulo": [30, -20][k % 2], "elevacao": 6, "aproxima": 1.15},
        }

    def laboratorio(a, b, k):
        return {
            "ambiente": {"fundo": "interior"},
            "objetos": [
                {"id": "p1", "asset": "planeta", "variante": ["saturno", "marte", "jupiter", "lua"][k % 4], "params": {"raio": 0.5}, "pos": [1.5, 0.9, 0.4]},
                {"id": "p2", "asset": "planeta", "variante": "terra", "params": {"raio": 0.5}, "pos": [-1.8, 1.2, 0], "aparece": a + 0.6},
                {"id": "mesa", "asset": "forma", "params": {"tipo": "caixa", "tamanho": [5, 0.9, 1.6], "cor": "#a9743f"}, "pos": [0, 0, 0.3]},
            ],
            "personagens": [fala("cie", ["cientista", "cientista_mulher"][k % 2], [0, 0, 2.2], a, b, ["point", None, "think"][k % 3])],
            "camera": {"tipo": "enquadrar", "alvo": "cie", "plano": "medio", "angulo": [10, -20, 25][k % 3], "elevacao": 8, "deriva": [-10, 12, -6][k % 3]},
        }

    def marte(a, b, k):
        return {
            "ambiente": {"fundo": "marte"},
            "objetos": [
                {"id": "rv", "asset": "rover", "variante": "dourado", "pos": [-5, 0, 0], "movimentos": [{"de": a, "ate": b, "para": [2, 2]}]},
                {"id": "rc", "asset": "rocha", "variante": "marte", "pos": [4, 0, -2]},
                {"id": "cr", "asset": "cratera", "variante": "marte", "pos": [-2, 0, -6]},
            ],
            "fluxos": [{"material": "poeira", "origem": {"ancora": "rv", "desloca": [0, 0.2, -1.4]}, "taxa": 18, "de": a, "ate": b}],
            "camera": {"tipo": "enquadrar", "alvo": "rv", "plano": ["geral", "medio"][k % 2], "angulo": [40, -30][k % 2], "elevacao": 10, "deriva": 15},
        }

    ordem = {
        "marte": [marte, laboratorio, marte, orbita, lancamento],
        "interior": [laboratorio, orbita, laboratorio, lua, lancamento],
        "campo": [lancamento, laboratorio, orbita, lua],
        "litoral": [lancamento, laboratorio, orbita, lua],
    }.get(cenario, [lua, orbita, laboratorio, lancamento, lua, marte])
    return ordem


def storyboard_reserva(projeto, pauta, duracao):
    pasta = os.path.join(KIT, projeto)
    frases = _json(os.path.join(pasta, "frases.json"))
    moldes = _moldes(pauta.get("cenario", "espaco"))
    cenas = []
    for i, (a, b) in enumerate(_cenas_por_frase(frases, duracao)):
        c = moldes[i % len(moldes)](a, b, i // len(moldes) + i)
        c.update({"inicio": a, "fim": b})
        if i:
            c["transicao"] = "flash" if i % 4 == 0 else "corte"
        cenas.append(c)
    if pauta.get("gancho"):
        cenas[0].setdefault("textos", []).append({"texto": pauta["gancho"].upper()[:34], "de": 0.2, "ate": min(cenas[0]["fim"], 3.5), "estilo": "titulo"})
    u = cenas[-1]
    if pauta.get("pergunta_final"):
        u.setdefault("textos", []).append({"texto": pauta["pergunta_final"].upper(), "de": u["inicio"], "ate": u["fim"], "estilo": "pergunta"})
    sb = _arrumar({"titulo": pauta["titulo"], "ambiente": {"horario": "dia"}, "cenas": cenas}, duracao, pauta.get("formato", VERTICAL))
    _salvar(os.path.join(pasta, "storyboard.json"), sb)
    ok, erros, _ = validar(projeto)
    if not ok:
        raise RuntimeError(f"storyboard de reserva reprovado: {erros}")
    ok, msg = testar_motor(projeto)
    if not ok:
        raise RuntimeError(f"storyboard de reserva não desenhou: {msg}")
    return True


# ---------------------------------------------------------------- orquestração
def iniciar_prazo(cfg):
    PRAZO["fim"] = time.time() + 60 * float(cfg["shorts"].get("minutos_ia", 90))


def preparar(pautas, hoje, cfg, chave, usar_ia=True, prefixo="short", formato=VERTICAL, limite=None):
    """Para cada pauta: voz + storyboard validado. Devolve a lista de projetos prontos para renderizar.
    Shorts: prefixo "short", vertical. Vídeo longo: prefixo "longo-c" (um projeto por capítulo), horizontal."""
    os.makedirs(os.path.join(KIT, "projects"), exist_ok=True)
    if PRAZO["fim"] is None:
        iniciar_prazo(cfg)
    prontos = []
    for k, pauta in enumerate(pautas, 1):
        pauta["formato"] = formato
        nome = f"{prefixo}{k}"
        projeto = f"projects/{hoje}-{nome}"
        pasta = os.path.join(KIT, projeto)
        shutil.rmtree(pasta, ignore_errors=True)
        os.makedirs(pasta)
        try:
            ajustar = (lambda t, s: cerebro.encurtar(t, s, cfg, chave)) if usar_ia else None
            dur = gerar_voz(projeto, pauta["narracao"], cfg, ajustar, limite)
            duracao = round(dur + 0.6, 2)
            envelope_boca(projeto)
            dirigir_projeto(projeto, pauta, duracao, formato, cfg, chave if usar_ia else None)
            _salvar(os.path.join(pasta, "pauta.json"), pauta)
            prontos.append({"nome": nome, "projeto": projeto, "duracao": duracao, "indice": k})
            print(f"[3d] {nome} pronto para renderizar ({duracao:.1f}s): {pauta['titulo']}", flush=True)
        except Exception as e:
            print(f"[3d] {nome} descartado: {e}", flush=True)
    return prontos


def renderizar(projeto, destino):
    """Render final de um projeto (Short ou capítulo). Leva vários minutos sem placa de vídeo."""
    cod, saida = _node("tools/render.mjs", projeto, "--cpu", "--saida", os.path.abspath(destino), timeout=3 * 3600)
    if cod != 0:
        raise RuntimeError(f"render falhou: {saida[-800:]}")
    return destino


def pauta_simulada(k):
    """Pauta de teste (sem IA)."""
    temas = [
        ("Por que a Lua tem tantas crateras?", "espaco"), ("Como um rover anda em Marte?", "marte"),
        ("Como um foguete sai do chão?", "campo"), ("O que um satélite faz lá em cima?", "espaco"),
        ("Por que Saturno tem anéis?", "interior"),
    ]
    t, c = temas[(k - 1) % len(temas)]
    return {
        "titulo": t, "descricao": "Teste.", "tags": ["ciência", "espaço"], "gancho": t, "pergunta_final": "Você sabia disso?",
        "narracao": f"{t} A resposta é mais simples do que parece. Primeiro, pense no tamanho do espaço. "
                    "Lá não existe ar para frear nada. Então tudo que chega bate com muita força. "
                    "E nada apaga as marcas com o tempo. É por isso que a resposta surpreende tanta gente. "
                    "E você, já sabia disso? Conta aqui nos comentários.",
        "fatos": [], "segmentos": [], "cenario": c,
    }



def capa(projeto, instante, destino):
    """Desenha um quadro do projeto, sem legendas nem textos (fundo da thumbnail do vídeo longo)."""
    copia = projeto.rstrip("/") + "-capa"
    pasta = os.path.join(KIT, copia)
    shutil.rmtree(pasta, ignore_errors=True)
    os.makedirs(pasta)
    sb = _json(os.path.join(KIT, projeto, "storyboard.json"))
    sb["legendas"] = {"ativo": False}
    for c in sb.get("cenas", []):
        c.pop("textos", None)
        c.pop("elementos", None)
    sb.pop("audio", None)
    sb.pop("palavras", None)
    _salvar(os.path.join(pasta, "storyboard.json"), sb)
    cod, saida = _node("tools/render.mjs", copia, "--capa", f"{instante:.2f}", "--cpu", "--saida", os.path.abspath(destino), timeout=300)
    shutil.rmtree(pasta, ignore_errors=True)
    if cod != 0:
        raise RuntimeError(f"capa falhou: {saida[-400:]}")
    return destino


def roteiro_simulado():
    """Roteiro de vídeo longo de teste (sem IA)."""
    caps = [("Uma casa no céu", "espaco"), ("Como se come lá em cima", "interior"), ("Dormir flutuando", "espaco"),
            ("O corpo muda", "interior"), ("A volta para casa", "campo")]
    return {
        "titulo": "Como é morar no espaço?", "descricao": "Teste do vídeo longo animado.", "tags": ["espaço"],
        "thumb": "MORAR NO ESPAÇO", "segmentos": [],
        "capitulos": [{"titulo": t, "cenario": c, "narracao": (
            f"{t}. Imagine acordar flutuando, longe de tudo que você conhece. Lá em cima, cada detalhe do dia muda. "
            "A água não cai, a comida pode escapar do prato e até dormir exige amarrar o saco de dormir na parede. "
            "Os astronautas treinam anos para isso, e mesmo assim se surpreendem. Mas tem uma coisa que ninguém conta.")}
            for t, c in caps],
    }


def envelope_boca(projeto, fps=30):
    """Volume da voz quadro a quadro (0..1) -> boca.json, para a boca dos personagens seguir a fala de verdade."""
    import wave
    import numpy as np
    pasta = os.path.join(KIT, projeto)
    with wave.open(os.path.join(pasta, "narracao.wav"), "rb") as w:
        taxa, canais, larg = w.getframerate(), w.getnchannels(), w.getsampwidth()
        bruto = w.readframes(w.getnframes())
    x = np.frombuffer(bruto, dtype={2: np.int16, 4: np.int32}.get(larg, np.int16)).astype(np.float32)
    if canais > 1:
        x = x.reshape(-1, canais).mean(axis=1)
    janela = max(1, taxa // fps)
    n = len(x) // janela
    rms = np.sqrt((x[: n * janela].reshape(n, janela) ** 2).mean(axis=1)) if n else np.zeros(1)
    ref = np.percentile(rms, 95) or 1.0
    v = np.clip(rms / ref, 0, 1) ** 0.8
    _salvar(os.path.join(pasta, "boca.json"), {"fps": fps, "v": [round(float(a), 3) for a in v]})


def dirigir_projeto(projeto, pauta, duracao, formato, cfg, chave):
    """Storyboard pelas cenas-modelo (diretor.py). A IA só escolhe o tipo de cena; se ela falhar,
    vale a escolha automática. Confere com o validador e desenhando um quadro de cada cena."""
    from . import diretor
    pasta = os.path.join(KIT, projeto)
    frases = _json(os.path.join(pasta, "frases.json"))
    espacial = diretor.eh_espacial(pauta.get("titulo", "") + " " + pauta.get("narracao", ""))
    tentativas = [chave, None] if chave else [None]
    ultimo = None
    for ch in tentativas:
        sb = diretor.dirigir(frases, duracao, pauta, formato, cfg, ch, cerebro if ch else None, espacial)
        _salvar(os.path.join(pasta, "storyboard.json"), sb)
        ok, erros, _ = validar(projeto)
        if ok:
            ok, msg = testar_motor(projeto)
            if ok:
                return sb
            erros = [msg]
        ultimo = erros
        print(f"[3d] {projeto}: storyboard reprovado ({erros[:2]}); tentando a escolha automática", flush=True)
    raise RuntimeError(f"storyboard reprovado: {ultimo}")
