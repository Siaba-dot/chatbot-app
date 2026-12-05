"""📺 3D ekrano efektai laiko juostoje: visas grojantis klipas tampa 3D objektu ir grįžta į pilną ekraną.

Rūšys (vartotoja pati pasirenka vietą laiko juostoje ir trukmę):
  tvscreen  – 📺 išgaubtas ekranas: senojo televizoriaus stiklas su apvaliais kampais, blizgiu juodu rėmu,
              lengvu išgaubimu kraštuose (centre proporcijos natūralios) ir stiklo atspindžiu
  glasspass – 🪟 stiklo perėjimas: pakrypęs permatomas stiklas pervažiuoja kadrą iš dešinės į kairę; už stiklo
              vaizdas šiek tiek pasislenka (lūžta), stiklo kraštu slysta šviesos blyksnis
  filmcurve – 🎞 kino juosta 3D: kadras virsta vertikalia kino juosta (tamsūs kraštai, perforacija), kuri
              išlinksta erdvėje ir slenka (artimas kadras didesnis, tolimi – mažesni), pabaigoje grįžta į pilną ekraną
  cardspin  – 🃏 pasukama 3D kortelė: visas klipas atitolsta ir pasisuka kaip standi kortelė su apvaliais kampais,
              matomas plonas kraštas ir tamsus fonas; tada sklandžiai grįžta į pilną ekraną

Kiekviena rūšis – piešėjas DRAW[rūšis](it, W, H, n, fps) -> draw(kadras, u). render() kadrus skaito srautu iš to
paties video (klipas groja toliau, atmintis nepriklauso nuo trukmės), garsas nekeičiamas, titrai uždedami vėliau.
Pirmas ir paskutinis efekto kadrai sutampa su originalu, todėl įėjimas ir išėjimas – be šuolio.
"""
import math
import subprocess

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

import officefx
from accents import ease, persp, rot, warp

KINDS = {"tvscreen": "📺 Išgaubtas ekranas", "glasspass": "🪟 Stiklo perėjimas",
         "filmcurve": "🎞 Kino juosta 3D", "cardspin": "🃏 Pasukama 3D kortelė", officefx.KIND: officefx.TITLE}
LEN = {"tvscreen": 2.0, "glasspass": 1.2, "filmcurve": 2.4, "cardspin": 2.2, officefx.KIND: officefx.length({})}
CALM_KINDS = (officefx.KIND,)            # kol rodoma, žodžių „įšokimai“ neperkelia kadro (skaitoma)
DESC = {
    "tvscreen": "Klipas groja išgaubtame senojo televizoriaus ekrane su blizgiu rėmu ir stiklo atspindžiu.",
    "glasspass": "Pakrypęs stiklas pervažiuoja kadrą – už jo vaizdas lūžta, kraštu slysta šviesos blyksnis.",
    "filmcurve": "Kadras virsta vertikalia kino juosta, kuri išlinksta erdvėje ir slenka, tada grįžta.",
    "cardspin": "Visas klipas atitolsta ir pasisuka kaip standi kortelė, tada grįžta į pilną ekraną.",
    officefx.KIND: officefx.DESC,
}


def _ramp(u, d, edge=0.35):
    """Įėjimo / išėjimo gaubtinė 0..1..0: kraštai – fiksuoto ilgio sekundėmis (ilgas efektas laikosi ilgiau)."""
    e = min(edge, d * 0.3) / max(d, 1e-6)
    if u <= 0 or u >= 1:
        return 0.0
    return ease(min(1.0, u / e, (1 - u) / e))


def _dark_bg(fr, k=0.28, blur=6):
    """Tamsus fonas iš to paties kadro (sumažinta kopija suliejama – greita ir pigu atminčiai)."""
    W, H = fr.size
    sm = fr.resize((max(8, W // 10), max(8, H // 10)), Image.BILINEAR).filter(ImageFilter.GaussianBlur(blur))
    a = (np.asarray(sm, np.float32) * k).astype(np.uint8)
    return Image.fromarray(a).resize((W, H), Image.BILINEAR).convert("RGBA")


def _round_mask(w, h, r, scale=2):
    """Apvalių kampų kaukė (glotnūs kraštai – piešiama dvigubu dydžiu)."""
    m = Image.new("L", (w * scale, h * scale), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w * scale - 1, h * scale - 1), max(0, r) * scale, fill=255)
    return m.resize((w, h), Image.LANCZOS)


# ======================= 📺 išgaubtas ekranas =======================
def _tv(it, W, H, n, fps):
    d = n / fps
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    cache = {}

    def layer(e):
        """Ekrano geometrija pagal gaubtinę e (kvantuota – žemėlapiai perskaičiuojami retai)."""
        q = round(e * 24) / 24
        if q in cache:
            return cache[q]
        if len(cache) > 1:                                   # atmintis: laikomi tik du lygiai (pilnas ir paskutinis)
            cache.pop(next(k for k in cache if k != 1.0))
        mx, my = W * 0.055 * q, H * 0.045 * q
        sw, sh = W - 2 * mx, H - 2 * my
        nx, ny = (xs - W / 2) / (sw / 2), (ys - H / 2) / (sh / 2)          # -1..1 ekrano viduje
        r2 = nx * nx * 0.55 + ny * ny * 0.45
        k = 0.13 * q                                                         # išgaubimas: centras ~vienodas, kraštai suspausti
        f = (1 + k * r2) / (1 + k) * (1 + 0.06 * q)                          # 6 % padidinimas – kraštai neišeina už kadro
        sx = np.clip(W / 2 + nx * f * W / 2, 0, W - 1).astype(np.int32)
        sy = np.clip(H / 2 + ny * f * H / 2, 0, H - 1).astype(np.int32)
        idx = sy * W + sx
        rad = int(min(W, H) * 0.085 * q)
        scr = Image.new("L", (W, H), 0)
        scr.paste(_round_mask(int(sw), int(sh), rad), (int(mx), int(my)))
        # vinjetė ir stiklo atspindys (įstrižas švelnus blyksnis viršuje kairėje + plona šviesos linija)
        vig = 1 - 0.32 * q * np.clip(r2 - 0.35, 0, None) ** 1.3
        refl = np.clip(1 - ((nx + ny * 0.8 + 0.95) / 0.42) ** 2, 0, None) * 0.15 * q
        edge = (np.abs(nx) ** 6 + np.abs(ny) ** 6) ** (1 / 6)            # atstumas iki ekrano krašto (apvalūs kampai)
        upper_left = np.clip(-(nx * 0.7 + ny) * 0.8 + 0.2, 0, 1)          # stiklo blizgesys – viršuje kairėje
        refl += np.exp(-((edge - 0.95) / 0.018) ** 2) * upper_left * 0.22 * q
        refl -= np.clip(edge - 0.9, 0, None) * 1.4 * q * 0.5              # stiklas prie rėmo „užlinksta“ – šešėlis
        bez = _bezel(W, H, mx, my, sw, sh, rad, q)
        cache[q] = (idx, vig[..., None], (refl * 255)[..., None], scr, bez)
        return cache[q]

    def draw(fr, u):
        e = _ramp(u, d)
        if e <= 0.001:
            return fr
        idx, vig, refl, scr, bez = layer(e)
        a = np.asarray(fr).reshape(-1, 3)[idx.ravel()].reshape(H, W, 3).astype(np.float32)
        a = np.clip(a * vig + refl, 0, 255).astype(np.uint8)
        out = bez.copy()
        out.paste(Image.fromarray(a), (0, 0), scr)
        return out
    return draw


def _bezel(W, H, mx, my, sw, sh, rad, q):
    """Blizgus juodas rėmas: tamsus gradientas, šviesesnė briauna aplink ekraną, atspindžio dryžis viršuje."""
    yy = np.linspace(0, 1, H, dtype=np.float32)[:, None]
    xx = np.linspace(0, 1, W, dtype=np.float32)[None, :]
    base = 10 + 26 * (1 - yy) * (1 - xx * 0.5) + 30 * np.exp(-((xx * 0.7 + yy - 0.18) / 0.07) ** 2)
    rgb = np.dstack([base, base, base * 1.06]).clip(0, 255).astype(np.uint8)
    im = Image.fromarray(rgb)
    lw = max(1, int(min(W, H) * 0.006 * q))
    g = ImageDraw.Draw(im)
    g.rounded_rectangle((mx - lw, my - lw, mx + sw + lw, my + sh + lw), rad + lw, outline=(92, 92, 100), width=lw)
    g.rounded_rectangle((mx - 2 * lw, my - 2 * lw, mx + sw + 2 * lw, my + sh + 2 * lw), rad + 2 * lw,
                        outline=(4, 4, 6), width=lw)
    return im


# ======================= 🪟 stiklo perėjimas =======================
def _glass(it, W, H, n, fps):
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    tilt = math.tan(math.radians(9))
    bw = W * 0.44                                       # stiklo plotis
    shift = max(2.0, W * 0.032)                         # kiek pasislenka vaizdas už stiklo
    rev = it.get("dir") == "right"                      # numatyta: iš dešinės į kairę (kaip pavyzdyje)

    def draw(fr, u):
        p = ease(u)
        a0, a1 = W + bw / 2 + H * tilt / 2, -(bw / 2 + H * tilt / 2)     # stiklas ką tik už kadro – iškart matomas
        cx = a0 + (a1 - a0) * p if not rev else a1 + (a0 - a1) * p
        s = xs - (cx + (ys - H / 2) * tilt)                       # atstumas nuo stiklo vidurio linijos
        inside = np.abs(s) < bw / 2
        if not inside.any():
            return fr
        a = np.asarray(fr)
        # lūžis: vaizdas po stiklu pasislenka, prie kraštų – stipriau (storas stiklo kraštas)
        prof = 1 + 0.6 * (np.abs(s) / (bw / 2)) ** 6
        sx = np.clip(xs + shift * prof, 0, W - 1).astype(np.int32)
        sy = np.clip(ys - shift * 0.25 * prof, 0, H - 1).astype(np.int32)
        src = a[sy, sx].astype(np.float32)
        src = src * 0.93 + np.array((232, 240, 246), np.float32) * 0.07           # lengvas šaltas stiklo atspalvis
        out = np.where(inside[..., None], src, a.astype(np.float32))
        # stiklo kraštai: plonos šviesios briaunos ir blyksnis, slystantis priekiniu kraštu
        lead, trail = s + bw / 2, s - bw / 2
        if rev:
            lead, trail = trail, lead
        yg = H * (1.15 - 1.3 * u)
        glint = np.exp(-(lead / 3.2) ** 2) * (0.55 + 0.45 * np.exp(-((ys - yg) / (H * 0.16)) ** 2))
        glint += np.exp(-(lead / (W * 0.03)) ** 2) * np.exp(-((ys - yg) / (H * 0.09)) ** 2) * 0.5
        glint += np.exp(-(trail / 2.4) ** 2) * 0.35
        sheen = inside * (np.clip(1 - np.abs(s + bw * 0.18) / (bw * 0.12), 0, 1) * 0.08 + 0.02)
        out = out + (glint + sheen)[..., None] * 255
        return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))
    return draw


# ======================= 🎞 kino juosta 3D =======================
FILM_PERFS = 8                  # perforacijos skylutės vieno kadro šone (tankis kaip 35 mm juostoje)


def _film_cell(W, H):
    """Tikroviškas 35 mm kino juostos langelis: rusvai juodas pagrindas su blizgiu kraštu, perforacija su nusklembtais
    kraštais, gintarinės kraštų žymos ir juoda kadro linija; turinio vieta – (x, y, w, h)."""
    side, gap = int(W * 0.19), max(4, int(H * 0.022))
    cw, ch = W + 2 * side, H + gap
    yy = np.linspace(0, 1, ch, dtype=np.float32)[:, None]
    xx = np.abs(np.linspace(-1, 1, cw, dtype=np.float32))[None, :]
    base = 22 + 10 * xx ** 6 + 4 * np.sin(yy * 40) ** 2                 # plastiko pagrindas, šviesesni kraštai
    rgb = np.dstack([base * 1.18, base * 0.95, base * 0.78]).clip(0, 255).astype(np.uint8)
    cell = Image.fromarray(rgb).convert("RGBA")
    g = ImageDraw.Draw(cell)
    hw, hh = int(W * 0.105), int(W * 0.075)
    r = max(2, int(hh * 0.22))
    pitch = ch / FILM_PERFS
    for j in range(FILM_PERFS):
        y = int(pitch * (j + 0.5) - hh / 2)
        for x in (int(side * 0.36 - hw / 2), int(cw - side * 0.36 - hw / 2)):
            g.rounded_rectangle((x - 2, y - 2, x + hw + 2, y + hh + 2), r + 2, fill=(62, 50, 40, 255))  # nusklembtas kraštas
            g.rounded_rectangle((x, y, x + hw, y + hh), r, fill=(0, 0, 0, 0))
    # kraštų žymos (kadro numeriai) – kaip ant tikros juostos, pasuktos 90°
    from PIL import ImageFont
    import video_editor
    try:
        font = ImageFont.truetype(f"{video_editor.FONT_DIR}/Montserrat_900Black.ttf", max(8, int(side * 0.13)))
    except OSError:
        font = ImageFont.load_default()
    for j, label in enumerate(("◂ 24", "24A ▸")):
        tw = int(font.getlength(label)) + 4
        txt = Image.new("RGBA", (tw, int(side * 0.2)), (0, 0, 0, 0))
        ImageDraw.Draw(txt).text((2, 0), label, font=font, fill=(226, 152, 58, 170))
        txt = txt.rotate(90, expand=True)
        cell.alpha_composite(txt, (int(cw - side * 0.10 - txt.width), int(ch * (0.25 + 0.5 * j) - txt.height / 2)))
    g.rectangle((side - 2, 0, cw - side + 1, ch), fill=(6, 5, 5, 255))                                # kadro linija
    return cell, (side, gap // 2, W, H)


FILM_SCROLL = (0.18, 0.64, 8)   # kino juosta slenka nuo efekto dalies 0.18, trunka 0.64 dalies, pervažiuoja 8 langelius
FILM_CLICKS = FILM_PERFS        # projektoriaus spragtelėjimas kiekvienai praslinkusiai perforacijai


def _film_scroll(u):
    a, span, cells = FILM_SCROLL
    return ease(min(1.0, max(0.0, (u - a) / span))) * cells


def _film_clicks(t, d):
    """Projektoriaus spragtelėjimų laikai: tiksliai tada, kai pro šalį praslenka perforacija (juostai greitėjant –
    tankiau, lėtėjant – rečiau, sustojus – tyla)."""
    a, span, cells = FILM_SCROLL
    out = []
    for i in range(1, cells * FILM_CLICKS):
        x = math.acos(1 - 2 * i / (cells * FILM_CLICKS)) / math.pi      # atvirkštinė ease()
        out.append((round(t + (a + span * x) * d, 4), "projector"))
    return out


def _vblur(img, r):
    """Vertikalus judesio suliejimas (juosta greitai slenka) – tik išilgai juostos."""
    if r < 2:
        return img
    try:
        return img.filter(ImageFilter.BoxBlur((0, r)))
    except TypeError:          # sena Pillow versija – suliejama abiem kryptimis, bet silpniau
        return img.filter(ImageFilter.BoxBlur(r / 4))


def _film(it, W, H, n, fps):
    d = n / fps
    tmpl, (ox, oy, _, _) = _film_cell(W, H)
    cw, ch = tmpl.size
    scale_min = 0.46                     # juostos langelio turinys – ~46 % ekrano pločio
    D = H * 1.7
    rng = np.random.default_rng(7)
    g = rng.normal(0, 9, (H // 2 + 16, W // 2 + 16))
    gpos = Image.fromarray(np.clip(g, 0, 255).astype(np.uint8)).resize((W + 32, H + 32), Image.NEAREST)
    gneg = Image.fromarray(np.clip(-g, 0, 255).astype(np.uint8)).resize((W + 32, H + 32), Image.NEAREST)
    yy = np.linspace(-1, 1, H, dtype=np.float32)[:, None]
    xx = np.linspace(-1, 1, W, dtype=np.float32)[None, :]
    vign = 1 - 0.22 * (xx ** 2 + yy ** 2) ** 1.5                         # kadro kraštai tamsėja (projektoriaus šviesa)
    look = Image.fromarray(np.dstack([vign * 255 * 1.0, vign * 255 * 0.96, vign * 255 * 0.88]).clip(0, 255)
                           .astype(np.uint8))                              # šiltas atspalvis + vinjetė (dauginama)
    band = np.exp(-((np.linspace(0, 1, H, dtype=np.float32) - 0.42) / 0.09) ** 2)   # šviesos atspindys blizgiame plastike
    sheen = Image.fromarray(np.broadcast_to((band * 255)[:, None], (H, W)).astype(np.uint8))
    white = Image.new("RGB", (W, H), (255, 255, 255))
    cache = {}

    def film_look(fr, e, k):
        """Kadras ant juostos: šiltas atspalvis, vinjetė, grūdėtumas (proporcingai e – pradžia ir pabaiga be šuolio)."""
        q = round(e * 16) / 16
        if q not in cache:
            cache.clear()
            cache[q] = Image.blend(white, look, q)
        out = ImageChops.multiply(fr, cache[q])
        ox_, oy_ = (k * 7) % 32, (k * 13) % 32
        box = (ox_, oy_, ox_ + W, oy_ + H)
        lut = [int(v * q) for v in range(256)]
        pos, neg = gpos.crop(box).point(lut), gneg.crop(box).point(lut)
        out = ImageChops.add(out, Image.merge("RGB", (pos, pos, pos)))
        return ImageChops.subtract(out, Image.merge("RGB", (neg, neg, neg)))

    def draw(fr, u):
        e = _ramp(u, d, edge=0.55)
        if e <= 0.001:
            return fr
        k = int(round(u * (n - 1)))
        z = 1 + (scale_min - 1) * e                         # kamera atitolsta
        curve = e                                           # išlinkimas atsiranda kartu
        scroll = _film_scroll(u)                            # greitai prasisuka 8 langelius ir sustoja ties savo kadru
        speed = abs(_film_scroll(min(1.0, u + 0.5 / n)) - _film_scroll(max(0.0, u - 0.5 / n)))  # langeliai per kadrą
        cell = tmpl.copy()
        cell.paste(film_look(fr, e, k), (ox, oy))
        cell = _vblur(cell, min(ch * 0.08, speed * ch * 0.15))
        cv = _dark_bg(fr, 0.22 + 0.78 * (1 - e))
        strip = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        step = 0.42 * curve                                 # kampas tarp langelių (rad)
        pitch = ch
        R = pitch / step if step > 1e-4 else None
        ry = 0.30 * curve * math.sin(math.pi * u)           # lengvas pasukimas – matyti erdvė
        base = math.floor(scroll)
        order = []
        for j in range(base - 3, base + 5):
            th = (j - scroll) * step
            if R is not None and abs(th) > 1.45:
                continue
            if R is None:
                c = np.array((0.0, (j - scroll) * pitch, 0.0))
            else:
                c = np.array((0.0, R * math.sin(th), -R * (1 - math.cos(th))))
            order.append((c[2], th, c))
        for _, th, c in sorted(order, key=lambda o: o[0]):
            pts = []
            for px, py in ((-cw / 2, -ch / 2), (cw / 2, -ch / 2), (cw / 2, ch / 2), (-cw / 2, ch / 2)):
                p = rot(np.array((px, py, 0.0)), rx=-th) + c
                p = rot(p, ry=ry) * z
                pts.append(persp(W / 2, H / 2, p, D))
            dim = 1 - min(0.6, abs(th) * 0.5)
            r_ = warp(cell, pts, W, H, Image.BILINEAR)
            if r_:
                im = r_[0]
                if dim < 0.99:                                  # tolimi langeliai – tamsesni (gylis)
                    a = im.getchannel("A")
                    im = Image.alpha_composite(im, Image.new("RGBA", im.size, (0, 0, 0, int(255 * (1 - dim)))))
                    im.putalpha(a)
                strip.alpha_composite(im, (r_[1], r_[2]))
        m = strip.getchannel("A")
        # minkštas šešėlis už juostos (sumažinta kopija – pigu) ir šviesos atspindys plastike
        sm = m.resize((max(8, W // 8), max(8, H // 8)), Image.BILINEAR).filter(ImageFilter.GaussianBlur(3))
        sh = sm.resize((W, H), Image.BILINEAR).point(lambda v: int(v * 0.75 * e))
        cv.paste((0, 0, 0, 255), (int(W * 0.03 * e), int(H * 0.02 * e)), sh)
        cv.alpha_composite(strip)
        hl = Image.eval(Image.composite(sheen, Image.new("L", (W, H), 0), m), lambda v: int(v * 0.16 * e))
        cv.paste((255, 246, 232, 255), (0, 0), hl)
        return cv.convert("RGB")
    return draw


# ======================= 🃏 pasukama 3D kortelė =======================
def _outline(w, h, r, per=5):
    """Apvalių kampų stačiakampio kontūras (taškai aplink, centras – 0, 0)."""
    pts = []
    for cx, cy, a0 in ((w / 2 - r, -h / 2 + r, -90), (w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90),
                       (-w / 2 + r, -h / 2 + r, 180)):
        for j in range(per + 1):
            a = math.radians(a0 + 90 * j / per)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def _hull(pts):
    """Iškiliasis apvalkalas (monotoninė grandinė)."""
    pts = sorted(set(pts))
    if len(pts) < 3:
        return pts
    cross = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])  # noqa: E731
    lo, hi = [], []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(hi) >= 2 and cross(hi[-2], hi[-1], p) <= 0:
            hi.pop()
        hi.append(p)
    return lo[:-1] + hi[:-1]


def _card(it, W, H, n, fps):
    d = n / fps
    D = H * 2.2
    cache = {}

    def mask(r):
        """Apvalūs kampai šaltinio dydžiu (kortelė mažinama perspektyva – kaukė perskaičiuojama retai)."""
        if r not in cache:
            cache.clear()
            cache[r] = _round_mask(W, H, r, 1) if r > 1 else None
        return cache[r]

    def draw(fr, u):
        e = _ramp(u, d, edge=0.5)
        if e <= 0.001:
            return fr
        sc = 1 - 0.30 * e
        spin = min(1.0, max(0.0, (u - 0.12) / 0.76))
        ry = math.sin(spin * math.pi * 2) * 0.72 * e               # pasisuka į vieną ir į kitą pusę
        rx = math.sin(spin * math.pi) * 0.16 * e
        rz = math.sin(spin * math.pi * 2) * -0.035 * e
        w, h = W * sc, H * sc
        r_src = int(min(W, H) * 0.07 * e / sc)
        cv = _dark_bg(fr, 0.22 + 0.78 * (1 - e))
        nrm = rot((0, 0, 1), rx, ry, rz)
        depth = W * 0.016 * e
        proj = lambda p, off=0.0: persp(W / 2, H / 2, rot((p[0], p[1], 0.0), rx, ry, rz) - nrm * off, D)  # noqa: E731
        ring = _outline(w, h, r_src * sc)
        if depth > 0.5:                                    # plonas kortelės kraštas (už priekinės plokštumos)
            hull = _hull([proj(p) for p in ring] + [proj(p, depth) for p in ring])
            shade = int(150 + 70 * abs(math.sin(ry)))
            ImageDraw.Draw(cv).polygon(hull, fill=(shade, shade, shade + 8, 255))
        face = fr.convert("RGBA")
        m = mask(r_src)
        if m is not None:
            face.putalpha(m)
        quad = [proj(p) for p in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2))]
        r_ = warp(face, quad, W, H)
        if r_:
            cv.alpha_composite(r_[0], (r_[1], r_[2]))
        return cv.convert("RGB")
    return draw


DRAW = {"tvscreen": _tv, "glasspass": _glass, "filmcurve": _film, "cardspin": _card, officefx.KIND: officefx.make_draw}


def render(src, t, it, out_path, W, H, fps=30, dur=None):
    """Efekto atkarpa (be garso) nuo t: kadrai skaitomi ir rašomi po vieną (ilgas efektas netelpa į atmintį)."""
    d = float(dur or it.get("dur") or LEN[it["kind"]])
    n = max(2, round(d * fps))
    draw = DRAW[it["kind"]](it, W, H, n, fps)
    rd = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", src, "-t", f"{d:.3f}", "-vf",
                           f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={fps}",
                           "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    wr = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                           "-r", str(fps), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "17",
                           "-pix_fmt", "yuv420p", out_path], stdin=subprocess.PIPE)
    fsz, i = W * H * 3, 0
    try:
        while i < n:
            raw = rd.stdout.read(fsz)
            if len(raw) < fsz:
                break
            wr.stdin.write(draw(Image.frombytes("RGB", (W, H), raw), i / (n - 1)).convert("RGB").tobytes())
            i += 1
    finally:
        rd.stdout.close()
        rd.wait()
        wr.stdin.close()
    if wr.wait() != 0 or i == 0:
        raise RuntimeError("Nepavyko sukurti 3D ekrano efekto")
    return out_path


def sfx(it, t, d):
    """Efektų garsai: [(laikas, rūšis)] – švelnūs, kad neužgožtų balso."""
    k = it["kind"]
    if k == officefx.KIND:
        return officefx.sfx(it, t, d)
    if k == "glasspass":
        return [(t + d * 0.25, "whoosh")]
    if k == "cardspin":
        return [(t + d * 0.1, "whoosh"), (t + d * 0.6, "whoosh")]
    if k == "filmcurve":
        return [(t + d * 0.08, "whoosh")] + _film_clicks(t, d)       # prasukamos kino juostos garsas
    return []


# ======================= 🖼 judantys pavyzdžiai studijos mygtukams =======================
def _demo_scene(W, H, n, fps):
    """Sintetinė „kalbančio žmogaus“ scena (be tikrų žmonių atvaizdų) – pavyzdžiams studijoje."""
    yy = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    bg = (np.array((246, 214, 170), np.float32) * (1 - yy) + np.array((120, 92, 140), np.float32) * yy)
    bg = np.broadcast_to(bg, (H, W, 3)).astype(np.uint8)
    for i in range(n):
        im = Image.fromarray(bg.copy())
        g = ImageDraw.Draw(im)
        t = i / fps
        for k in range(5):                                            # šviesos taškai fone
            x = (k * 0.23 + t * 0.05) % 1.1 * W
            r = W * (0.05 + 0.02 * k % 3)
            g.ellipse((x - r, H * (0.12 + 0.08 * k) - r, x + r, H * (0.12 + 0.08 * k) + r), fill=(255, 240, 210))
        bob = math.sin(t * 5) * H * 0.006
        g.ellipse((W * 0.12, H * 0.62 + bob, W * 0.88, H * 1.15), fill=(48, 62, 92))           # pečiai
        g.ellipse((W * 0.30, H * 0.30 + bob, W * 0.70, H * 0.58 + bob), fill=(236, 186, 150))  # galva
        g.pieslice((W * 0.27, H * 0.26 + bob, W * 0.73, H * 0.52 + bob), 180, 360, fill=(92, 58, 40))  # plaukai
        mo = abs(math.sin(t * 9)) * H * 0.012
        g.ellipse((W * 0.45, H * 0.49 + bob, W * 0.55, H * 0.50 + bob + mo), fill=(150, 60, 60))
        yield im


def thumbs(out_dir, W=144, H=256, fps=24, kinds=None):
    """Sukuria po trumpą besikartojantį pavyzdį kiekvienam efektui (web/public/fx3d/<rūšis>.mp4)."""
    import os
    os.makedirs(out_dir, exist_ok=True)
    for kind in kinds or KINDS:
        pad = round(0.5 * fps)
        n = round(LEN[kind] * fps / (officefx.THUMB_SPEEDUP if kind == officefx.KIND else 1))
        draw = DRAW[kind]({"kind": kind}, W, H, n, fps)
        frames = list(_demo_scene(W, H, n + 2 * pad, fps))
        out = os.path.join(out_dir, f"{kind}.mp4")
        wr = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                               "-r", str(fps), "-i", "-", "-c:v", "libx264", "-crf", "26", "-pix_fmt", "yuv420p",
                               "-movflags", "+faststart", out], stdin=subprocess.PIPE)
        for i, fr in enumerate(frames):
            j = i - pad
            wr.stdin.write((draw(fr, j / (n - 1)) if 0 <= j < n else fr).convert("RGB").tobytes())
        wr.stdin.close()
        wr.wait()
