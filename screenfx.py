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
from PIL import Image, ImageDraw, ImageFilter

from accents import ease, persp, rot, warp

KINDS = {"tvscreen": "📺 Išgaubtas ekranas", "glasspass": "🪟 Stiklo perėjimas",
         "filmcurve": "🎞 Kino juosta 3D", "cardspin": "🃏 Pasukama 3D kortelė"}
LEN = {"tvscreen": 2.0, "glasspass": 1.2, "filmcurve": 2.4, "cardspin": 2.2}
DESC = {
    "tvscreen": "Klipas groja išgaubtame senojo televizoriaus ekrane su blizgiu rėmu ir stiklo atspindžiu.",
    "glasspass": "Pakrypęs stiklas pervažiuoja kadrą – už jo vaizdas lūžta, kraštu slysta šviesos blyksnis.",
    "filmcurve": "Kadras virsta vertikalia kino juosta, kuri išlinksta erdvėje ir slenka, tada grįžta.",
    "cardspin": "Visas klipas atitolsta ir pasisuka kaip standi kortelė, tada grįžta į pilną ekraną.",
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
        refl += np.exp(-((np.hypot(nx * 1.02 + 0.15, ny * 1.02 + 0.2) - 0.98) / 0.012) ** 2) * 0.10 * q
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
        cx = (W + bw * 1.1 + H * tilt) * (1 - p) - (bw * 0.55 + H * tilt * 0.5) * p if not rev else \
            -(bw * 0.55 + H * tilt * 0.5) * (1 - p) + (W + bw * 1.1 + H * tilt) * p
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
        src = src * 0.96 + np.array((232, 240, 246), np.float32) * 0.04           # lengvas šaltas atspalvis
        out = np.where(inside[..., None], src, a.astype(np.float32))
        # stiklo kraštai: plonos šviesios briaunos ir blyksnis, slystantis priekiniu kraštu
        lead, trail = s + bw / 2, s - bw / 2
        if rev:
            lead, trail = trail, lead
        yg = H * (1.15 - 1.3 * u)
        glint = np.exp(-(lead / 3.2) ** 2) * (0.55 + 0.45 * np.exp(-((ys - yg) / (H * 0.16)) ** 2))
        glint += np.exp(-(lead / (W * 0.03)) ** 2) * np.exp(-((ys - yg) / (H * 0.09)) ** 2) * 0.5
        glint += np.exp(-(trail / 2.4) ** 2) * 0.35
        sheen = inside * np.clip(1 - np.abs(s + bw * 0.18) / (bw * 0.09), 0, 1) * 0.07
        out = out + (glint + sheen)[..., None] * 255
        return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))
    return draw


# ======================= 🎞 kino juosta 3D =======================
def _film_cell(W, H):
    """Kino juostos langelis (tamsus, su perforacija abiejuose kraštuose); turinio vieta – (x, y, w, h)."""
    side, gap = int(W * 0.17), int(H * 0.035)
    cw, ch = W + 2 * side, H + gap
    cell = Image.new("RGBA", (cw, ch), (14, 14, 16, 255))
    g = ImageDraw.Draw(cell)
    hw, hh = int(side * 0.42), int(side * 0.30)
    for j in range(6):
        y = int(ch * (j + 0.5) / 6 - hh / 2)
        for x in (int(side * 0.29), cw - int(side * 0.29) - hw):
            g.rounded_rectangle((x, y, x + hw, y + hh), int(hh * 0.25), fill=(0, 0, 0, 0))
    g.line((side - 3, 0, side - 3, ch), fill=(52, 46, 40, 255), width=2)
    g.line((cw - side + 2, 0, cw - side + 2, ch), fill=(52, 46, 40, 255), width=2)
    return cell, (side, gap // 2, W, H)


FILM_SCROLL = (0.18, 0.64, 2)   # kino juosta slenka nuo efekto dalies 0.18, trunka 0.64 dalies, pervažiuoja 2 langelius
FILM_CLICKS = 24                # projektoriaus spragtelėjimai vienam langeliui (4 kiekvienai perforacijai)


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


def _film(it, W, H, n, fps):
    d = n / fps
    tmpl, (ox, oy, _, _) = _film_cell(W, H)
    cw, ch = tmpl.size
    scale_min = 0.46                     # juostos langelio turinys – ~46 % ekrano pločio
    D = H * 1.7

    def draw(fr, u):
        e = _ramp(u, d, edge=0.55)
        if e <= 0.001:
            return fr
        z = 1 + (scale_min - 1) * e                         # kamera atitolsta
        curve = e                                           # išlinkimas atsiranda kartu
        scroll = _film_scroll(u)                            # pervažiuoja du langelius ir sustoja ties savo kadru
        cell = tmpl.copy()
        cell.paste(fr, (ox, oy))
        cv = _dark_bg(fr, 0.30 + 0.7 * (1 - e))
        step = 0.42 * curve                                 # kampas tarp langelių (rad)
        pitch = ch
        R = pitch / step if step > 1e-4 else None
        ry = 0.30 * curve * math.sin(math.pi * u)           # lengvas pasukimas – matyti erdvė
        base = math.floor(scroll)
        order = []
        for k in range(base - 3, base + 5):
            th = (k - scroll) * step
            if R is not None and abs(th) > 1.45:
                continue
            if R is None:
                c = np.array((0.0, (k - scroll) * pitch, 0.0))
            else:
                c = np.array((0.0, R * math.sin(th), -R * (1 - math.cos(th))))
            order.append((c[2], th, c))
        for _, th, c in sorted(order, key=lambda o: o[0]):
            pts = []
            for px, py in ((-cw / 2, -ch / 2), (cw / 2, -ch / 2), (cw / 2, ch / 2), (-cw / 2, ch / 2)):
                p = rot(np.array((px, py, 0.0)), rx=-th) + c
                p = rot(p, ry=ry) * z
                pts.append(persp(W / 2, H / 2, p, D))
            dim = 1 - min(0.55, abs(th) * 0.45)
            r_ = warp(cell, pts, W, H)
            if r_:
                im = r_[0]
                if dim < 0.99:                                  # tolimi langeliai – tamsesni (gylis)
                    a = im.getchannel("A")
                    im = Image.alpha_composite(im, Image.new("RGBA", im.size, (0, 0, 0, int(255 * (1 - dim)))))
                    im.putalpha(a)
                cv.alpha_composite(im, (r_[1], r_[2]))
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


DRAW = {"tvscreen": _tv, "glasspass": _glass, "filmcurve": _film, "cardspin": _card}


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


def thumbs(out_dir, W=144, H=256, fps=24):
    """Sukuria po trumpą besikartojantį pavyzdį kiekvienam efektui (web/public/fx3d/<rūšis>.mp4)."""
    import os
    os.makedirs(out_dir, exist_ok=True)
    for kind in KINDS:
        pad = round(0.5 * fps)
        n = round(LEN[kind] * fps)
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
