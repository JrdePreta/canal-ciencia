"""Gera legendas .ass (queimadas no vídeo) a partir das falas traduzidas."""


def _ts(t):
    t = max(0.0, t)
    h, r = divmod(t, 3600)
    m, s = divmod(r, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def _limpar(txt):
    return txt.replace("{", "(").replace("}", ")").replace("\n", " ").strip()


def _blocos(texto, max_palavras):
    palavras = texto.split()
    if not palavras:
        return []
    n = max(1, round(len(palavras) / max_palavras + 0.49))
    tam = -(-len(palavras) // n)
    return [" ".join(palavras[i:i + tam]) for i in range(0, len(palavras), tam)]


CABECALHO = """[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Leg,Anton,{fs},&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,0,0,0,0,100,100,1,0,1,{ol},2,{al},{ml},{ml},{mv},1
Style: Dest,Anton,{fs},&H0000E1FF,&H0000E1FF,&H00000000,&H64000000,0,0,0,0,100,100,1,0,1,{ol},2,{al},{ml},{ml},{mv},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def gerar_ass(falas, inicio_clip, fim_clip, caminho, vertical):
    """falas: lista de (inicio, fim, texto_pt) em segundos absolutos do episódio."""
    if vertical:
        w, h, fs, ol, al, ml, mv, maxp = 1080, 1920, 96, 7, 5, 70, 0, 4
    else:
        w, h, fs, ol, al, ml, mv, maxp = 1920, 1080, 58, 4, 2, 160, 50, 11
    linhas = [CABECALHO.format(w=w, h=h, fs=fs, ol=ol, al=al, ml=ml, mv=mv)]
    # Nos verticais a legenda fica no centro-baixo (abaixo da imagem)
    pos = r"{\pos(540,1560)}" if vertical else ""
    for k, (ini, fim, txt) in enumerate(falas):
        blocos = _blocos(_limpar(txt), maxp)
        if not blocos:
            continue
        total = sum(len(b) for b in blocos)
        t = ini
        for b in blocos:
            d = (fim - ini) * len(b) / total
            a, z = max(t, inicio_clip), min(t + d, fim_clip)
            t += d
            if z - a < 0.05:
                continue
            estilo = "Dest" if vertical and k % 2 else "Leg"
            texto = b.upper() if vertical else b
            linhas.append(
                f"Dialogue: 0,{_ts(a - inicio_clip)},{_ts(z - inicio_clip)},{estilo},,0,0,0,,{pos}{texto}\n"
            )
    with open(caminho, "w", encoding="utf-8") as f:
        f.writelines(linhas)
    return caminho
