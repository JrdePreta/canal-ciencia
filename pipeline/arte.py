"""Quadros de fundo dos vídeos e thumbnails (Pillow)."""
import os

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONTE = os.path.join(RAIZ, "assets", "fonts", "Anton-Regular.ttf")
AMARELO = (255, 225, 0)
BRANCO = (255, 255, 255)


def _f(tam):
    return ImageFont.truetype(FONTE, tam)


def _cobrir(img, w, h):
    r = max(w / img.width, h / img.height)
    img = img.resize((int(img.width * r) + 1, int(img.height * r) + 1), Image.LANCZOS)
    x, y = (img.width - w) // 2, (img.height - h) // 2
    return img.crop((x, y, x + w, y + h))


def _quebrar(texto, fonte, largura, draw):
    linhas, atual = [], ""
    for p in texto.split():
        teste = f"{atual} {p}".strip()
        if draw.textlength(teste, font=fonte) <= largura:
            atual = teste
        else:
            if atual:
                linhas.append(atual)
            atual = p
    if atual:
        linhas.append(atual)
    return linhas


def _texto_ajustado(draw, texto, largura, altura_max, tam_max, tam_min=40, max_linhas=3):
    tam = tam_max
    while tam > tam_min:
        f = _f(tam)
        linhas = _quebrar(texto, f, largura, draw)
        alt = len(linhas) * int(tam * 1.12)
        if len(linhas) <= max_linhas and alt <= altura_max:
            return f, linhas, tam
        tam -= 4
    f = _f(tam_min)
    return f, _quebrar(texto, f, largura, draw)[:max_linhas], tam_min


def _pill(draw, xy, texto, tam, fundo, cor=BRANCO):
    f = _f(tam)
    x, y = xy
    w = draw.textlength(texto, font=f)
    draw.rounded_rectangle([x, y, x + w + tam, y + tam * 1.45], radius=tam // 3, fill=fundo)
    draw.text((x + tam / 2, y + tam * 0.12), texto, font=f, fill=cor)


def quadro_short(img_path, gancho, handle, destino):
    W, H = 1080, 1920
    src = Image.open(img_path).convert("RGB")
    fundo = _cobrir(src, W, H).filter(ImageFilter.GaussianBlur(40))
    fundo = ImageEnhance.Brightness(fundo).enhance(0.35)
    foto = _cobrir(src, W, 700)
    fundo.paste(foto, (0, 560))
    d = ImageDraw.Draw(fundo)
    f, linhas, tam = _texto_ajustado(d, gancho.upper(), W - 140, 360, 120, 60)
    y = 520 - len(linhas) * int(tam * 1.12)
    for i, ln in enumerate(linhas):
        w = d.textlength(ln, font=f)
        d.text(((W - w) / 2, y + i * tam * 1.12), ln, font=f, fill=AMARELO if i % 2 == 0 else BRANCO,
               stroke_width=6, stroke_fill=(0, 0, 0))
    _pill(d, (40, 590), "LEGENDADO PT-BR", 30, (220, 30, 40))
    fh = _f(40)
    w = d.textlength(handle, font=fh)
    d.text(((W - w) / 2, 1790), handle, font=fh, fill=(255, 255, 255, 200))
    fundo.save(destino)
    return destino


def quadro_longo(img_path, titulo, credito, handle, destino):
    W, H = 1920, 1080
    src = Image.open(img_path).convert("RGB")
    base = ImageEnhance.Brightness(_cobrir(src, W, H)).enhance(0.75)
    grad = Image.new("L", (1, H))
    for y in range(H):
        grad.putpixel((0, y), int(230 * max(0, (y - H * 0.55) / (H * 0.45)) ** 1.2))
    preto = Image.new("RGB", (W, H), (0, 0, 0))
    base = Image.composite(preto, base, grad.resize((W, H)))
    d = ImageDraw.Draw(base)
    _pill(d, (50, 40), "LEGENDADO PT-BR", 30, (220, 30, 40))
    f = _f(34)
    d.text((50, 110), titulo[:90], font=f, fill=BRANCO, stroke_width=3, stroke_fill=(0, 0, 0))
    fc = _f(24)
    w = d.textlength(credito, font=fc)
    d.text((W - w - 40, 40), credito, font=fc, fill=(230, 230, 230), stroke_width=2, stroke_fill=(0, 0, 0))
    w = d.textlength(handle, font=fc)
    d.text((W - w - 40, 80), handle, font=fc, fill=(230, 230, 230), stroke_width=2, stroke_fill=(0, 0, 0))
    base.save(destino)
    return destino


def thumbnail(img_path, texto, destino, selo="LEGENDADO"):
    W, H = 1280, 720
    src = Image.open(img_path).convert("RGB")
    base = ImageEnhance.Contrast(_cobrir(src, W, H)).enhance(1.15)
    mask = Image.new("L", (W, 1))
    for x in range(W):
        mask.putpixel((x, 0), int(235 * max(0, 1 - x / (W * 0.72)) ** 0.9))
    base = Image.composite(Image.new("RGB", (W, H), (0, 0, 0)), base, mask.resize((W, H)))
    d = ImageDraw.Draw(base)
    f, linhas, tam = _texto_ajustado(d, texto.upper(), int(W * 0.6), 520, 150, 70)
    y = (H - len(linhas) * tam * 1.1) / 2 + 20
    for i, ln in enumerate(linhas):
        d.text((55, y + i * tam * 1.1), ln, font=f, fill=AMARELO if i == len(linhas) - 1 else BRANCO,
               stroke_width=7, stroke_fill=(0, 0, 0))
    if selo:
        _pill(d, (55, 40), selo, 34, (220, 30, 40))
    base.save(destino, quality=90)
    return destino


def sobreposicao_short(gancho, handle, destino):
    """Camada transparente 1080x1920 para Shorts feitos de vídeo: título no topo, selo e @ do canal."""
    W, H = 1080, 1920
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    f, linhas, tam = _texto_ajustado(d, gancho.upper(), W - 140, 330, 116, 60)
    y = 560 - len(linhas) * int(tam * 1.12)
    for i, ln in enumerate(linhas):
        w = d.textlength(ln, font=f)
        d.text(((W - w) / 2, y + i * tam * 1.12), ln, font=f, fill=AMARELO if i % 2 == 0 else BRANCO,
               stroke_width=6, stroke_fill=(0, 0, 0))
    _pill(d, (40, 120), "LEGENDADO PT-BR", 30, (220, 30, 40))
    fh = _f(40)
    w = d.textlength(handle, font=fh)
    d.text(((W - w) / 2, 1790), handle, font=fh, fill=(255, 255, 255, 210), stroke_width=2, stroke_fill=(0, 0, 0))
    img.save(destino)
    return destino


def sobreposicao_longo(credito, handle, destino):
    """Camada transparente 1920x1080 para o vídeo longo: selo discreto e créditos no canto."""
    W, H = 1920, 1080
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    _pill(d, (40, 32), "LEGENDADO PT-BR", 26, (220, 30, 40, 230))
    fc = _f(24)
    for k, txt in enumerate((handle, credito)):
        w = d.textlength(txt, font=fc)
        d.text((W - w - 36, 34 + k * 36), txt, font=fc, fill=(240, 240, 240, 220), stroke_width=2,
               stroke_fill=(0, 0, 0))
    img.save(destino)
    return destino
