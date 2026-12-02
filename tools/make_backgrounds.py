"""Sugeneruoja filmavimo fonų interjerus (web/public/backgrounds/*.jpg).

Interjerai piešiami čia pat (PIL), todėl autorių teisių apribojimų nėra. Kaip ir filmuojant gera kamera, fonas
sulietas (mažas ryškumo gylis): ryškus lieka tik žmogus. Vaizdas kvadratinis, svarbiausia dalis – per vidurį, nes
statų kadrą (9:16) studija iškerpa iš vidurio.

  python3 tools/make_backgrounds.py
"""
import os
import random

from PIL import Image, ImageDraw, ImageFilter

S = 1600  # kvadratas: tinka ir stačiam, ir gulsčiam kadrui (piešiama „cover“)
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web", "public", "backgrounds")


def vgrad(top, bottom, size=(S, S)):
    """Vertikalus spalvų perėjimas."""
    w, h = size
    img = Image.new("RGB", size)
    d = ImageDraw.Draw(img)
    for y in range(h):
        k = y / (h - 1)
        d.line([(0, y), (w, y)], fill=tuple(round(a + (b - a) * k) for a, b in zip(top, bottom)))
    return img


def glow(img, xy, r, color, strength=0.9):
    """Šviesos dėmė (lempa, langas): sulietas ryškus apskritimas, pridedamas šviesinant."""
    layer = Image.new("RGB", img.size, (0, 0, 0))
    ImageDraw.Draw(layer).ellipse([xy[0] - r, xy[1] - r, xy[0] + r, xy[1] + r], fill=color)
    return _screen(img, layer.filter(ImageFilter.GaussianBlur(r * 0.6)), strength)


def _screen(base, layer, k):
    import numpy as np
    a = np.asarray(base, dtype=np.float32) / 255
    b = np.asarray(layer, dtype=np.float32) / 255 * k
    return Image.fromarray(((1 - (1 - a) * (1 - b)) * 255).clip(0, 255).astype("uint8"))


def bokeh(img, n, area, colors, rmin, rmax, seed, alpha=0.45):
    """Neryškios šviesos (bokeh) – apskritimai su minkštu kraštu."""
    rnd = random.Random(seed)
    layer = Image.new("RGB", img.size, (0, 0, 0))
    d = ImageDraw.Draw(layer)
    x0, y0, x1, y1 = area
    for _ in range(n):
        r = rnd.uniform(rmin, rmax)
        x, y = rnd.uniform(x0, x1), rnd.uniform(y0, y1)
        d.ellipse([x - r, y - r, x + r, y + r], fill=rnd.choice(colors))
    return _screen(img, layer.filter(ImageFilter.GaussianBlur(rmin * 0.35)), alpha)


def plant(d, cx, base_y, h, seed, color=(70, 110, 62)):
    """Vazonas su lapais (bus sulietas, todėl užtenka elipsių)."""
    rnd = random.Random(seed)
    d.rounded_rectangle([cx - h * 0.16, base_y - h * 0.22, cx + h * 0.16, base_y], 18, fill=(236, 230, 220))
    for _ in range(38):
        a = rnd.uniform(-1.2, 1.2)
        ln = rnd.uniform(0.35, 0.8) * h
        x, y = cx + a * ln * 0.55, base_y - h * 0.2 - ln * rnd.uniform(0.6, 1.0)
        w = rnd.uniform(0.06, 0.12) * h
        shade = tuple(max(0, min(255, c + rnd.randint(-25, 25))) for c in color)
        d.ellipse([x - w, y - w * 0.45, x + w, y + w * 0.45], fill=shade)


def books(d, x0, x1, y_bottom, h, seed):
    rnd = random.Random(seed)
    x = x0
    pal = [(196, 160, 120), (120, 140, 160), (210, 200, 180), (160, 110, 90), (230, 220, 200), (140, 150, 120)]
    while x < x1:
        w = rnd.randint(18, 42)
        bh = h * rnd.uniform(0.7, 1.0)
        d.rectangle([x, y_bottom - bh, x + w, y_bottom], fill=rnd.choice(pal))
        x += w + rnd.randint(1, 4)


def finish(img, blur, name):
    img = img.filter(ImageFilter.GaussianBlur(blur))
    import numpy as np
    a = np.asarray(img, dtype=np.float32)
    yy, xx = np.mgrid[0:S, 0:S]
    v = 1 - 0.18 * (((xx - S / 2) ** 2 + (yy - S / 2) ** 2) / (S / 2) ** 2)  # švelni vinjetė
    a = a * v[..., None] + np.random.default_rng(3).normal(0, 2.2, a.shape)  # truputis grūdėtumo
    os.makedirs(OUT, exist_ok=True)
    Image.fromarray(a.clip(0, 255).astype("uint8")).save(os.path.join(OUT, name + ".jpg"), quality=86,
                                                         optimize=True, progressive=True)


def bright_room():
    """☀️ Šviesus kambarys: didelis langas kairėje, permatoma užuolaida, augalas, šviesi komoda."""
    img = vgrad((242, 238, 230), (226, 218, 205))
    d = ImageDraw.Draw(img)
    d.rectangle([120, 260, 620, 1180], fill=(255, 255, 252))                     # langas
    for x in (370,):
        d.rectangle([x - 8, 260, x + 8, 1180], fill=(230, 226, 218))
    d.rectangle([120, 712, 620, 728], fill=(230, 226, 218))
    d.rectangle([60, 200, 260, 1300], fill=(250, 248, 242))                      # užuolaida
    d.rectangle([0, 1180, S, S], fill=(214, 196, 170))                           # komoda / grindys
    d.rectangle([900, 1080, 1520, 1190], fill=(204, 184, 156))
    plant(d, 1320, 1080, 560, 1)
    d.ellipse([1000, 960, 1110, 1080], fill=(240, 236, 228))                     # vaza
    img = glow(img, (370, 700), 520, (255, 250, 235), 0.85)
    finish(img, 26, "sviesus_kambarys")


def cozy_living():
    """🛋 Jauki svetainė: smėlio siena, toršeras su šilta šviesa, knygų lentyna, sofos atlošas."""
    img = vgrad((226, 210, 188), (196, 176, 150))
    d = ImageDraw.Draw(img)
    for i, y in enumerate((420, 700, 980)):                                       # lentyna
        d.rectangle([980, y, 1500, y + 18], fill=(150, 112, 80))
        books(d, 1000, 1470 - i * 60, y, 230, 10 + i)
    d.line([(330, 1300), (330, 520)], fill=(70, 60, 50), width=14)                # toršeras
    d.polygon([(220, 520), (440, 520), (400, 380), (260, 380)], fill=(250, 236, 205))
    d.rounded_rectangle([-100, 1180, 1100, S + 100], 80, fill=(176, 150, 124))    # sofa
    plant(d, 760, 1180, 380, 4, color=(86, 118, 70))
    img = glow(img, (330, 450), 360, (255, 214, 150), 0.95)
    img = bokeh(img, 14, (100, 200, 700, 700), [(255, 210, 150), (255, 230, 190)], 26, 60, 5, 0.35)
    finish(img, 22, "jauki_svetaine")


def studio_office():
    """💼 Studija / biuras: šviesiai pilka siena, lentynos su augalais ir daiktais, šviesos dėmės."""
    img = vgrad((236, 237, 238), (214, 216, 218))
    d = ImageDraw.Draw(img)
    for y in (480, 860):
        d.rectangle([140, y, 760, y + 16], fill=(205, 190, 170))
        d.rectangle([1000, y + 120, 1480, y + 136], fill=(205, 190, 170))
    books(d, 170, 470, 480, 190, 21)
    plant(d, 620, 480, 260, 22)
    d.ellipse([1080, 820, 1200, 980], fill=(250, 250, 248))
    plant(d, 1360, 996, 300, 23, color=(90, 125, 80))
    books(d, 170, 360, 860, 170, 24)
    d.rectangle([0, 1240, S, S], fill=(196, 182, 164))                            # stalas
    img = glow(img, (1250, 300), 300, (255, 250, 240), 0.6)
    img = bokeh(img, 18, (0, 0, S, 700), [(255, 255, 250), (240, 240, 235)], 22, 48, 7, 0.3)
    finish(img, 20, "studija")


def beauty_salon():
    """💅 Grožio salonas: pudrinė siena, apvalus veidrodis su šviesos žiedu, gėlės, šviesios dėmės."""
    img = vgrad((240, 222, 214), (222, 196, 186))
    d = ImageDraw.Draw(img)
    d.ellipse([980, 260, 1500, 780], fill=(255, 246, 238))                       # veidrodžio šviesa
    d.ellipse([1010, 290, 1470, 750], fill=(226, 214, 208))
    d.rectangle([0, 1200, S, S], fill=(236, 226, 220))                            # stalelis
    d.ellipse([260, 980, 400, 1200], fill=(250, 246, 240))                        # vaza
    rnd = random.Random(9)
    for _ in range(26):                                                           # gėlės
        x, y, r = 330 + rnd.uniform(-170, 170), 840 + rnd.uniform(-150, 110), rnd.uniform(28, 50)
        d.ellipse([x - r, y - r, x + r, y + r], fill=rnd.choice([(244, 190, 196), (250, 226, 228), (232, 160, 170)]))
    img = glow(img, (1240, 520), 330, (255, 240, 226), 0.7)
    img = bokeh(img, 16, (600, 100, S, 900), [(255, 240, 230), (255, 225, 215)], 24, 54, 11, 0.35)
    finish(img, 22, "grozio_salonas")


def cafe():
    """☕ Kavinė: šilta medinė siena, girliandų šviesos (bokeh), lentyna su puodeliais."""
    img = vgrad((176, 134, 98), (120, 86, 62))
    d = ImageDraw.Draw(img)
    for x in range(0, S, 130):                                                    # lentos
        d.line([(x, 0), (x, S)], fill=(150, 110, 80), width=4)
    d.rectangle([700, 760, 1500, 784], fill=(90, 64, 44))
    rnd = random.Random(13)
    for x in range(740, 1480, 95):
        d.rounded_rectangle([x, 690, x + 64, 760], 12, fill=rnd.choice([(240, 236, 228), (210, 200, 186)]))
    plant(d, 360, 1200, 420, 14, color=(80, 112, 66))
    d.rectangle([0, 1200, S, S], fill=(96, 70, 50))
    img = bokeh(img, 40, (0, 80, S, 520), [(255, 206, 130), (255, 226, 170), (255, 190, 110)], 18, 40, 15, 0.8)
    finish(img, 18, "kavine")


if __name__ == "__main__":
    for f in (bright_room, cozy_living, studio_office, beauty_salon, cafe):
        f()
        print("✓", f.__doc__.split(":")[0])
