"""Imagens de fundo: NASA Image Library (domínio público) com fallback gerado."""
import random

import requests
from PIL import Image, ImageDraw, ImageFilter

API = "https://images-api.nasa.gov"
PROIBIDO = ("©", "copyright", "courtesy of", "used with permission", "getty", "reuters", "ap photo")


def buscar_nasa(termo, destino, ja_usadas=()):
    try:
        r = requests.get(f"{API}/search", params={"q": termo, "media_type": "image"}, timeout=30)
        r.raise_for_status()
        itens = r.json()["collection"]["items"][:40]
    except Exception as e:
        print(f"[imagens] busca falhou ({termo}): {e}")
        return None
    random.shuffle(itens)
    for it in itens:
        d = it["data"][0]
        nid = d.get("nasa_id")
        texto = " ".join(str(d.get(k, "")) for k in ("description", "title", "photographer", "secondary_creator")).lower()
        if not nid or nid in ja_usadas or any(p in texto for p in PROIBIDO):
            continue
        try:
            arquivos = requests.get(f"{API}/asset/{nid}", timeout=30).json()["collection"]["items"]
            hrefs = [a["href"] for a in arquivos if a["href"].lower().endswith(".jpg")]
            href = next((h for h in hrefs if "~large" in h), None) or next((h for h in hrefs if "~orig" in h), None)
            if not href:
                continue
            img = requests.get(href.replace("http://", "https://"), timeout=60)
            img.raise_for_status()
            with open(destino, "wb") as f:
                f.write(img.content)
            im = Image.open(destino)
            if im.width < 900 or im.height < 500:
                continue
            im.convert("RGB").save(destino, quality=92)
            return {"arquivo": destino, "nasa_id": nid, "titulo": d.get("title", "")}
        except Exception as e:
            print(f"[imagens] falha em {nid}: {e}")
    return None


def fundo_gerado(destino, w=1920, h=1080, semente=None):
    """Céu estrelado com nebulosa — usado quando não há imagem disponível."""
    rnd = random.Random(semente)
    base = Image.new("RGB", (w, h), (6, 8, 22))
    neb = Image.new("RGB", (w, h), (0, 0, 0))
    d = ImageDraw.Draw(neb)
    paleta = [(90, 40, 160), (20, 90, 170), (170, 50, 120), (30, 140, 150)]
    for _ in range(9):
        cx, cy = rnd.randint(0, w), rnd.randint(0, h)
        r = rnd.randint(h // 5, h // 2)
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=rnd.choice(paleta))
    neb = neb.filter(ImageFilter.GaussianBlur(h // 6))
    img = Image.blend(base, neb, 0.55)
    d = ImageDraw.Draw(img)
    for _ in range(w * h // 1800):
        x, y = rnd.randint(0, w - 1), rnd.randint(0, h - 1)
        b = rnd.randint(120, 255)
        s = rnd.choice([0, 0, 0, 1])
        d.ellipse([x - s, y - s, x + s, y + s], fill=(b, b, min(255, b + 20)))
    img.save(destino, quality=92)
    return {"arquivo": destino, "nasa_id": None, "titulo": "Fundo gerado"}


def obter(termo, destino, usar_nasa=True, ja_usadas=()):
    res = buscar_nasa(termo, destino, ja_usadas) if usar_nasa else None
    if not res and usar_nasa:
        res = buscar_nasa(termo.split()[0] if termo else "galaxy", destino, ja_usadas)
    return res or fundo_gerado(destino, semente=termo)
