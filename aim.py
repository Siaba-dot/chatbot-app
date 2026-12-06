"""🎯 Rodoma detalė: kur kadre yra daiktas, į kurį turi rodyti žiedas, rodyklė ar kortelė, ir kaip jis juda.

  find()    – be AI: daiktas, kuris išsiskiria iš savo aplinkos (spalva, ryškumas, judesys), ne ant veido,
              ne prie kraštų, ne titrų juostoje; pirmenybė – kadro viduriui ir vietai po veidu (ten laikomi daiktai);
  ai_find() – su AI: modelis pažiūri į kadrą ir tai, kas tuo metu sakoma, ir pasako, ar rodomas konkretus daiktas
              ir kur jis yra (arba kad nieko nerodoma – tada akcento nesiūlome);
  track()   – daikto sekimas per akcento kadrus, kad žiedas ar rodyklė judėtų kartu su juo.
Koordinatės – 0..1 nuo kadro pločio / aukščio.
"""
import base64
import io
import json

import numpy as np
from PIL import Image

AI_MODELS = ("gpt-4.1-mini", "gpt-4o-mini")   # supranta vaizdą; pigūs ir greiti
_GRID = 96                                     # analizės tinklelis (ilgoji kraštinė) – nepriklauso nuo video dydžio


def _small(img):
    k = _GRID / max(img.size)
    return img.convert("RGB").resize((max(8, round(img.width * k)), max(8, round(img.height * k))), Image.BILINEAR)


def _blur(a, r):
    import cv2
    return cv2.GaussianBlur(np.ascontiguousarray(a, np.float32), (0, 0), r)


def _norm(a):
    return a / (float(a.max()) + 1e-6)


def _components(mask):
    """Sujungtos sritys [(plotas, ys, xs)] (4-kaimynystė)."""
    seen = np.zeros_like(mask, bool)
    h, w = mask.shape
    out = []
    for y0, x0 in zip(*np.nonzero(mask)):
        if seen[y0, x0]:
            continue
        stack, ys, xs = [(y0, x0)], [], []
        seen[y0, x0] = True
        while stack:
            y, x = stack.pop()
            ys.append(y)
            xs.append(x)
            for yy, xx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                if 0 <= yy < h and 0 <= xx < w and mask[yy, xx] and not seen[yy, xx]:
                    seen[yy, xx] = True
                    stack.append((yy, xx))
        out.append((len(ys), np.array(ys), np.array(xs)))
    return out


def find(img, face_boxes=(), subs_y=None, after=None):
    """Labiausiai iš aplinkos išsiskiriantis daiktas: {"x", "y", "w", "h", "score"} arba None.
    after – kadras šiek tiek vėliau: judantis daiktas (paimamas, rodomas į kamerą) gauna pirmenybę."""
    sm = _small(img)
    a = np.asarray(sm, np.float32)
    h, w = a.shape[:2]
    lab = np.stack([a.mean(axis=2), a[..., 0] - a[..., 1], (a[..., 0] + a[..., 1]) / 2 - a[..., 2]], axis=2)
    # išsiskyrimas iš aplinkos: smulki sritis prieš platesnį jos foną (ne pavieniai kraštai ar raštuotas fonas)
    cs = np.zeros((h, w), np.float32)
    for k, wt in ((0, 1.0), (1, 1.3), (2, 1.3)):
        cs += wt * np.abs(_blur(lab[..., k], 1.2) - _blur(lab[..., k], 7))
    lum = lab[..., 0]
    gy, gx = np.gradient(lum)
    edges = _blur(np.hypot(gx, gy), 1.5)
    sal = _norm(cs) * 0.75 + _norm(edges) * 0.25
    if after is not None:  # judesys tarp kadrų – rodomas daiktas dažnai juda, fonas stovi
        b = np.asarray(_small(after).resize((w, h)), np.float32)
        mv = _blur(np.abs(b - a).mean(axis=2), 2)
        if mv.max() > 12:
            sal = sal * (0.7 + 0.6 * _norm(mv))
    ys, xs = np.mgrid[0:h, 0:w]
    yn, xn = (ys + 0.5) / h, (xs + 0.5) / w
    prior = np.exp(-((xn - 0.5) ** 2) / 0.18 - ((yn - 0.52) ** 2) / 0.22)   # vidurys ir vieta po veidu
    sal = sal * (0.55 + 0.45 * prior)
    mask = (xn > 0.06) & (xn < 0.94) & (yn > 0.07) & (yn < 0.93)
    if subs_y is not None:
        mask &= np.abs(yn - subs_y) > 0.07
    for x0, y0, x1, y1 in face_boxes or ():
        fw, fh = x1 - x0, y1 - y0  # tik veidas su plaukais – daiktas dažnai laikomas prie pat skruosto
        mask &= ~((xn > x0 - fw * 0.06) & (xn < x1 + fw * 0.06) & (yn > y0 - fh * 0.35) & (yn < y1 + fh * 0.1))
    if not mask.any():
        return None
    s = np.where(mask, sal, 0)
    peak = float(s.max())
    if peak <= 0:
        return None
    blobs = _components(s >= peak * 0.5)
    py, px = divmod(int(np.argmax(s)), w)
    _, by, bx = next(b for b in blobs if ((b[1] == py) & (b[2] == px)).any())
    x0, x1, y0, y1 = bx.min() / w, (bx.max() + 1) / w, by.min() / h, (by.max() + 1) / h
    wt = s[by, bx]
    cx, cy = float((xn[by, bx] * wt).sum() / wt.sum()), float((yn[by, bx] * wt).sum() / wt.sum())
    score = peak / (float(sal[mask].mean()) + 1e-6)
    return {"x": round(cx, 3), "y": round(cy, 3), "w": round(float(x1 - x0), 3), "h": round(float(y1 - y0), 3),
            "score": round(score, 2)}


def size_for(box, W, H):
    """Akcento dydis (1.0 – žiedas ~22 % kadro pločio), kad apgaubtų daiktą."""
    ext = max(box["w"], box["h"] * H / W)
    return round(min(1.8, max(0.6, ext / 0.2)), 2)


# ======================= 🤖 AI: ar rodomas daiktas ir kur jis =======================
PROMPT = (
    "This is a frame from a short social video. At this moment the speaker says: \"{said}\". Is a specific object, "
    "product, screen element or detail being shown or pointed at in the frame (NOT the speaker's face or the whole "
    "person, NOT the background)? Answer JSON only: {{\"found\": true|false, \"label\": \"short name\", "
    "\"x\": centre x 0..1, \"y\": centre y 0..1, \"w\": width 0..1, \"h\": height 0..1}} with the box tightly around "
    "that object. If nothing specific is shown, answer {{\"found\": false}}.")


def _jpeg(img, side=512):
    im = img.convert("RGB")
    k = side / max(im.size)
    if k < 1:
        im = im.resize((round(im.width * k), round(im.height * k)), Image.BILINEAR)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=80)
    return base64.b64encode(buf.getvalue()).decode()


def parse_ai(j):
    """AI atsakymas -> {"x","y","w","h","label"} arba None (nieko nerodoma / netinkamos reikšmės)."""
    if not isinstance(j, dict) or j.get("found") is not True:
        return None
    try:
        x, y, w, h = (float(j[k]) for k in ("x", "y", "w", "h"))
    except (KeyError, TypeError, ValueError):
        return None
    if not (0.02 <= x <= 0.98 and 0.02 <= y <= 0.98 and 0.02 <= w <= 0.9 and 0.02 <= h <= 0.9):
        return None
    return {"x": round(x, 3), "y": round(y, 3), "w": round(w, 3), "h": round(h, 3),
            "label": str(j.get("label") or "")[:40], "score": 9.0}


def ai_find(client, img, said=""):
    """Rodomas daiktas pagal AI. Grąžina dėžutę arba None (nieko konkretaus). Nepavykus – išimtis (naudojamas find)."""
    content = [{"type": "text", "text": PROMPT.format(said=str(said)[:200].replace('"', "'"))},
               {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + _jpeg(img), "detail": "low"}}]
    last = None
    for m in AI_MODELS:
        try:
            r = client.chat.completions.create(model=m, temperature=0, response_format={"type": "json_object"},
                                               messages=[{"role": "user", "content": content}])
            return parse_ai(json.loads(r.choices[0].message.content))
        except Exception as e:  # modelis nepasiekiamas ar atsakymas ne JSON – bandom kitą
            last = e
    raise RuntimeError(f"AI neatsakė: {last}")


# ======================= 👣 sekimas =======================
def track(frames, W, H, x, y, box_w=0.2, at=0):
    """Daikto centras kiekviename kadre [(x, y) 0..1]: šablonas iš kadro `at`, ieškoma šalia ankstesnės vietos.
    Nepatikimas atitikimas – liekama vietoje (geriau stovėti, nei nušokti ant kito daikto)."""
    import cv2
    n = len(frames)
    if n == 0:
        return []
    k = 200 / max(W, H)
    w_, h_ = max(8, round(W * k)), max(8, round(H * k))
    gray = [cv2.resize(cv2.cvtColor(np.frombuffer(f, np.uint8).reshape(H, W, 3), cv2.COLOR_RGB2GRAY), (w_, h_),
                       interpolation=cv2.INTER_AREA) for f in frames]
    half = int(min(max(box_w * w_ * 0.6, 7), w_ * 0.22))
    search = max(6, int(w_ * 0.08))
    at = min(n - 1, max(0, at))
    pos = [None] * n
    pos[at] = (x * w_, y * h_)

    def patch(g, cx, cy):
        x0, y0 = int(round(cx)) - half, int(round(cy)) - half
        if x0 < 0 or y0 < 0 or x0 + 2 * half > w_ or y0 + 2 * half > h_:
            return None
        return g[y0:y0 + 2 * half, x0:x0 + 2 * half]

    tpl0 = patch(gray[at], *pos[at])
    for rng in (range(at + 1, n), range(at - 1, -1, -1)):
        tpl, prev = tpl0, pos[at]
        for i in rng:
            cx, cy = prev
            if tpl is not None:
                x0, y0 = max(0, int(cx) - half - search), max(0, int(cy) - half - search)
                x1, y1 = min(w_, int(cx) + half + search), min(h_, int(cy) + half + search)
                win = gray[i][y0:y1, x0:x1]
                if win.shape[0] > tpl.shape[0] and win.shape[1] > tpl.shape[1]:
                    res = cv2.matchTemplate(win, tpl, cv2.TM_CCOEFF_NORMED)
                    _, best, _, loc = cv2.minMaxLoc(res)
                    if best > 0.55:
                        nx, ny = x0 + loc[0] + half, y0 + loc[1] + half
                        cx, cy = cx + (nx - cx) * 0.7, cy + (ny - cy) * 0.7   # švelniai – be drebėjimo
                        if best > 0.8:  # daiktas pasisuka / keičia apšvietimą – šablonas atnaujinamas
                            nt = patch(gray[i], cx, cy)
                            tpl = tpl if nt is None else nt
            pos[i] = prev = (cx, cy)
    return [(round(px / w_, 4), round(py / h_, 4)) for px, py in pos]
