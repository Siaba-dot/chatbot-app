"""🏷 Paminėti logotipai: kai ištariate įrankio ar prekės ženklo pavadinimą, kadre iššoka jo logotipas (3D).

Logotipų studija neturi – kiekvienas vartotojas įsikelia oficialius failus pats („Mano logotipai“), todėl jie
identiški originalams, o studija svetimų prekių ženklų neplatina. Kiekvienam logotipui – žodžiai, kuriuos ištarus
jis parodomas. Žodis atpažįstamas pagal pradžią (lietuviškos galūnės): „automatiz“ -> automatizavimas, automatizuoti.

Biblioteka – vartotojo aplanke: index.json + {id}.png (paruošti, be svetimo failo vardo).
"""
import io
import json
import math
import os
import re
import uuid

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import accents
import video_editor

KIND = "logo3d"
LEN = 2.4               # s
MAX_LOGOS = 20
MAX_BYTES = 8 * 1024 * 1024
SIDE = 800              # paruošto logotipo didžiausia kraštinė
SAME_GAP = 8.0          # tas pats logotipas ne dažniau kaip kas 8 s
MAX_PER_VIDEO = 6
ID_RE = re.compile(r"^[0-9a-f]{10}$")

# Greitas užpildymas („Mano logotipai“): pavadinimas ir žodžiai. Failą vartotojas įkelia pats.
PRESETS = [
    {"name": "ChatGPT", "words": "ChatGPT, chat GPT, čatGPT, čat GPT, GPT"},
    {"name": "Claude", "words": "Claude, Klod, Klaud"},
    {"name": "Claude Code", "words": "Claude Code, automatizav, automatizuot, automatizacij"},
]

_FOLD = str.maketrans("ąčęėįšųūž", "aceeisuuz")


def norm(text):
    """Palyginimui: mažosios raidės, be diakritikos, tik raidės ir skaičiai."""
    return re.sub(r"[^a-z0-9]", "", str(text).lower().translate(_FOLD))


def parse_words(text):
    """„ChatGPT, chat GPT“ -> ['chatgpt'] (be pasikartojimų, ne trumpesni kaip 3 ženklai)."""
    out = []
    for part in re.split(r"[,;\n]", str(text or ""))[:20]:
        w = norm(part)[:40]
        if len(w) >= 3 and w not in out:
            out.append(w)
    return out


# ---------- paminėjimų paieška ----------
def find_mentions(words, logos, limit=MAX_PER_VIDEO):
    """Kur kadre rodyti logotipus: [{"kind", "t", "logo", "path"}] (montažo laiku).
    words – [(žodis, pradžia, pabaiga)]; logos – [{"id", "words", "path"}]. Ilgesnis atitikmuo laimi
    („Claude Code“ – robotukas, ne „Claude“)."""
    toks = [(norm(video_editor.plain(w)), a) for w, a, _ in words or []]
    out, last = [], {}
    i = 0
    while i < len(toks):
        best = None  # (ilgis, žodžių skaičius, logotipas)
        for k in (1, 2, 3):
            if i + k > len(toks) or not toks[i][0]:
                break
            joined = "".join(t for t, _ in toks[i:i + k])
            prev = len(joined) - len(toks[i + k - 1][0])  # alias turi apimti visus k žodžių
            for lg in logos:
                for alias in lg["words"]:  # žodis gali turėti galūnę: „ChatGPT'ui“, „automatizavimas“
                    if joined.startswith(alias) and len(alias) > prev and (best is None or len(alias) > best[0]):
                        best = (len(alias), k, lg)
        if best:
            t, lg = toks[i][1], best[2]
            free = all(abs(t - m["t"]) >= LEN + 0.3 for m in out)
            if free and t - last.get(lg["id"], -1e9) >= SAME_GAP:
                out.append({"kind": KIND, "t": round(t, 2), "logo": lg["id"], "path": lg["path"]})
                last[lg["id"]] = t
                if len(out) >= limit:
                    break
            i += best[1]
        else:
            i += 1
    return out


# ---------- biblioteka ----------
def _index(d):
    try:
        with open(os.path.join(d, "index.json"), encoding="utf-8") as f:
            return [x for x in json.load(f) if ID_RE.match(str(x.get("id", "")))]
    except (OSError, ValueError):
        return []


def _write(d, items):
    os.makedirs(d, exist_ok=True)
    tmp = os.path.join(d, "index.json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False)
    os.replace(tmp, os.path.join(d, "index.json"))


def prepare(data):
    """Įkeltas paveikslėlis -> RGBA PNG: be tuščių permatomų kraštų, ne didesnis nei SIDE. ValueError – ne paveikslėlis."""
    try:
        im = Image.open(io.BytesIO(data))
        if im.format not in ("PNG", "JPEG", "WEBP", "GIF"):
            raise ValueError
        im.load()
    except Exception:
        raise ValueError("Įkelkite logotipą PNG, JPG arba WEBP formatu (SVG išsaugokite kaip PNG)")
    im = im.convert("RGBA")
    box = im.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox()
    if not box:
        raise ValueError("Logotipas tuščias (visiškai permatomas)")
    im = im.crop(box)
    k = min(1.0, SIDE / max(im.size))
    if k < 1:
        im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
    return im


def add(d, data, name, words):
    items = _index(d)
    if len(items) >= MAX_LOGOS:
        raise ValueError(f"Daugiausia {MAX_LOGOS} logotipų – ištrinkite nereikalingą")
    ws = parse_words(words)
    if not ws:
        raise ValueError("Įrašykite bent vieną žodį (3+ raidės), kurį ištarus rodomas logotipas")
    name = re.sub(r"[^\w .+&()-]", "", str(name or ""))[:40].strip() or "Logotipas"
    im = prepare(data)
    lid = uuid.uuid4().hex[:10]
    os.makedirs(d, exist_ok=True)
    im.save(os.path.join(d, lid + ".png"))
    item = {"id": lid, "name": name, "words": ws, "text": str(words)[:300]}
    _write(d, items + [item])
    return item


def remove(d, lid):
    items = _index(d)
    if not ID_RE.match(str(lid)) or not any(x["id"] == lid for x in items):
        return False
    _write(d, [x for x in items if x["id"] != lid])
    p = os.path.join(d, lid + ".png")
    if os.path.exists(p):
        os.unlink(p)
    return True


def image_path(d, lid):
    p = os.path.join(d, str(lid) + ".png")
    return p if ID_RE.match(str(lid)) and os.path.exists(p) else None


def public(d):
    """Naršyklei: be kelių diske."""
    return [{"id": x["id"], "name": x["name"], "words": x.get("text") or ", ".join(x["words"])} for x in _index(d)]


def mentions(d):
    """Kūrimui: [{"id", "words", "path"}] tik su esančiais failais."""
    return [dict(id=x["id"], words=x["words"], path=p) for x in _index(d) if (p := image_path(d, x["id"]))]


# ---------- 3D animacija ----------
def tile(logo_path, side):
    """Logotipas ant baltos apvalių kampų plytelės (kaip programėlės ženkliukas) – matosi ant bet kokio fono."""
    lg = Image.open(logo_path).convert("RGBA")
    m = Image.new("L", (side, side), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, side - 1, side - 1), radius=round(side * 0.22), fill=255)
    face = Image.new("RGBA", (side, side), (255, 255, 255, 255))
    inner = round(side * 0.72)
    k = inner / max(lg.size)
    lg = lg.resize((max(1, round(lg.width * k)), max(1, round(lg.height * k))), Image.LANCZOS)
    face.alpha_composite(lg, ((side - lg.width) // 2, (side - lg.height) // 2))
    face.putalpha(m)
    side_im = Image.new("RGBA", (side, side), (214, 214, 220, 255))
    side_im.putalpha(m)
    arr = np.asarray(lg)[..., :3][np.asarray(lg)[..., 3] > 128]
    glow = tuple(int(c) for c in (arr.mean(0) if len(arr) else (233, 162, 59)))
    return face, side_im, m, glow


def place(img, W, H):
    """Vieta kadre: šalia veido (priešingoje pusėje), kitaip – viršutinė dalis per vidurį."""
    fs = accents.faces(img)
    if not fs:
        return 0.5, 0.3
    x0, y0, x1, y1 = max(fs, key=lambda f: (f[2] - f[0]) * (f[3] - f[1]))
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    return (0.76 if cx < 0.5 else 0.24), min(0.6, max(0.22, cy))


def draw(it, W, H, frames, n, fps):
    """Plytelė su logotipu: įsisuka (pusė apsisukimo), plūduriuoja su švytėjimu, susitraukia ir dingsta."""
    path = it.get("path")
    if not path or not os.path.exists(path):
        return lambda fr, u: fr
    size = float(it.get("size") or 1.0)
    side = max(40, round(min(W, H) * 0.3 * size))
    face, side_im, mask, glow_rgb = tile(path, side)
    first = Image.frombytes("RGB", (W, H), frames[0])
    px, py = place(first, W, H) if it.get("x") is None else (float(it["x"]), float(it.get("y", 0.3)))
    X, Y = px * W, py * H
    light = accents.light_dir(first)
    sh = (-light[0] * side * 0.1, -light[1] * side * 0.1 + side * 0.05, side * 0.06, 0.5)
    gpad = round(side * 0.35)
    glow = Image.new("RGBA", (side + 2 * gpad, side + 2 * gpad), glow_rgb + (0,))
    gm = Image.new("L", glow.size, 0)
    gm.paste(mask, (gpad, gpad))
    glow.putalpha(gm.filter(ImageFilter.GaussianBlur(side * 0.12)))

    def frame(fr, u):
        a = accents.back_out(u / 0.24)
        b = accents.ease((u - 0.82) / 0.18)
        if u <= 0 or b >= 1:
            return fr
        cv = fr.convert("RGBA")
        sc = max(0.05, (0.3 + 0.7 * min(1.2, a)) * (1 - 0.9 * b))
        bob = math.sin(2 * math.pi * u * 1.3) * side * 0.04 * (1 - b)
        ry = math.radians(-180) * (1 - min(1.0, a)) + math.radians(12) * math.sin(2 * math.pi * u) * (1 - b) \
            + math.radians(70) * b
        pulse = (0.55 + 0.25 * math.sin(2 * math.pi * u * 2)) * min(1.0, u / 0.2) * (1 - b)
        g = glow.resize((max(2, round(glow.width * sc)), max(2, round(glow.height * sc))), Image.BILINEAR)
        cv.alpha_composite(accents.fade(g, pulse), (round(X - g.width / 2), round(Y + bob - g.height / 2)))
        accents.sprite3d(cv, face, side_im, mask, X, Y + bob, side * sc, side * sc, rx=math.radians(8), ry=ry,
                         depth=side * sc * 0.08, alpha=min(1.0, u / 0.08) * (1 - b), shadow=sh, D=H * 2.0)
        return cv.convert("RGB")
    return frame


def sfx(it, t, d):
    return [(t, "whoosh"), (t + d * 0.2, "pop")]
