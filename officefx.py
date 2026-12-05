"""📊 „Iš ataskaitos į Excel ir Word“: ~22 s animacija, kaip duomenys iš popierinės ataskaitos patenka į skaičiuoklę,
o iš jos – į dokumentą, kuriame asistentas parengia suvestinę.

Viskas atkuriama iš efekto nustatymų (clean()): asistento vardas, pokalbių žinutės, ataskaitos eilutės ir sumos,
suvestinės antraštė, skaitymo pauzių trukmės. Lentelė ir suvestinė skaičiuojamos iš tų pačių duomenų (facts()).
Laiko planas (timeline()) – vienoje vietoje: juo remiasi piešimas, garsai ir testai.

Scena aprašyta „pasaulio“ koordinatėmis (1080 × 1920 stačias kadras); kamera (centras ir priartinimas) parenka,
kas matoma telefono ekrane. Langai, popierius ir kortelės piešiami kiekvienam kadrui ekrano raiška (aiškus tekstas
bet kokiu priartinimu), popierius – tekstūra su perspektyva. Atmintis nepriklauso nuo trukmės.
"""
import math
import re

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import video_editor
from accents import ease, persp, rot, warp

KIND = "report2office"
TITLE = "📊 Iš ataskaitos į Excel ir Word"
DESC = ("Ataskaitos eilutės nuskrenda į „Excel“ lentelę, susumuojamos, o „Word“ dokumente asistentas parengia "
        "suvestinę. Pokalbis, eilutės, sumos ir pauzės keičiamos nustatymuose.")
THUMB_SPEEDUP = 3.5                     # judanti miniatiūra – visa animacija pagreitinta
ASSISTANTS = ("Claude Code", "ChatGPT")
MAX_ROWS = 6
DEFAULTS = {
    "assistant": "Claude Code",
    "msg1": "Perkelk duomenis iš ataskaitos į lentelę.",
    "reply1": "",                       # tuščia – „Perkėliau N eilutes.“ (pagal eilučių skaičių)
    "msg2": "Susumuok ir paruošk „Word“ suvestinę.",
    "word_msg": "Gavau duomenis iš „Excel“.\nDabar perkeliu juos į šį dokumentą.",
    "final_msg": "Suvestinė paruošta.",
    "rows": [{"label": "Sausis", "amount": 120}, {"label": "Vasaris", "amount": 180}, {"label": "Kovas", "amount": 150}],
    "title": "Pirmojo ketvirčio suvestinė",
    "word_hold": 5.0,                   # „Word“ pokalbio žinutės skaitymo pauzė (s)
    "final_hold": 4.0,                  # galutinės suvestinės rodymas nuo paskutinio žodžio (s)
}
FONT = f"{video_editor.FONT_DIR}/Montserrat_600SemiBold.ttf"
FONT_B = f"{video_editor.FONT_DIR}/Montserrat_900Black.ttf"
WIN_EXCEL = (40, 640, 1000, 800)        # x, y, plotis, aukštis (pasaulio px)
WIN_WORD = (40, 560, 1000, 900)
SPLIT = 600                             # kairė lango dalis (lapas / puslapis), dešinė – pokalbis
ROW_H, HEAD_Y = 50, 56 + 52             # lentelės eilutės aukštis; antraštės eilutė po pavadinimo ir formulių juosta
COL_X = (40, 250, 470, SPLIT)           # eilučių numeriai | Mėnuo | Suma (lango viduje)
PAPER = (330, 400, 470, 600, -0.09)     # popieriaus centras, plotis, aukštis, pasukimas (rad)
GREEN, BLUE = (33, 115, 70), (43, 87, 154)
CUR = "€"
MONTH_ACC = {"sausis": "sausį", "vasaris": "vasarį", "kovas": "kovą", "balandis": "balandį", "gegužė": "gegužę",
             "birželis": "birželį", "liepa": "liepą", "rugpjūtis": "rugpjūtį", "rugsėjis": "rugsėjį",
             "spalis": "spalį", "lapkritis": "lapkritį", "gruodis": "gruodį"}
COUNT_GEN = {1: "vieno", 2: "dviejų", 3: "trijų", 4: "keturių", 5: "penkių", 6: "šešių"}


# ======================= duomenys =======================
def _txt(v, n, default=""):
    s = re.sub(r"[\x00-\x09\x0b-\x1f\x7f]", "", str(v if v is not None else default))
    return s.strip()[:n]


def _amount(v):
    """Suma iš teksto ar skaičiaus: „1 234,50“, „120 €“, 180 -> float (neigiamos ir nesąmonės – 0)."""
    if isinstance(v, (int, float)) and math.isfinite(v):
        return round(max(0.0, min(1e9, float(v))), 2)
    s = re.sub(r"[^\d,.\-]", "", str(v or "")).replace(",", ".")
    try:
        return round(max(0.0, min(1e9, float(s))), 2)
    except ValueError:
        return 0.0


def clean(data):
    """Efekto nustatymai: tik leistini laukai, ilgiai ir ribos (tekstas niekada nevykdomas – tik piešiamas)."""
    d = data if isinstance(data, dict) else {}
    out = {"assistant": d.get("assistant") if d.get("assistant") in ASSISTANTS else DEFAULTS["assistant"]}
    for k, n in (("msg1", 120), ("reply1", 80), ("msg2", 120), ("final_msg", 80), ("title", 60)):
        out[k] = _txt(d.get(k), n, DEFAULTS[k]) if k in d else DEFAULTS[k]
    if not out["title"]:
        out["title"] = DEFAULTS["title"]
    wm = d.get("word_msg", DEFAULTS["word_msg"])
    out["word_msg"] = "\n".join(_txt(x, 80) for x in str(wm).split("\n")[:3]).strip() or DEFAULTS["word_msg"]
    rows = []
    for r in d.get("rows") if isinstance(d.get("rows"), list) else DEFAULTS["rows"]:
        if isinstance(r, dict) and _txt(r.get("label"), 20):
            rows.append({"label": _txt(r.get("label"), 20), "amount": _amount(r.get("amount"))})
    out["rows"] = rows[:MAX_ROWS] or [dict(r) for r in DEFAULTS["rows"]]
    for k in ("word_hold", "final_hold"):
        try:
            out[k] = round(min(15.0, max(2.0, float(d.get(k, DEFAULTS[k])))), 1)
        except (TypeError, ValueError):
            out[k] = DEFAULTS[k]
    return out


def money(v):
    """120 -> „120 €“, 1234.5 -> „1 234,50 €“ (lietuviškas formatas)."""
    whole = f"{int(round(v * 100)) // 100:,}".replace(",", " ")
    cents = int(round(v * 100)) % 100
    return f"{whole},{cents:02d} {CUR}" if cents else f"{whole} {CUR}"


def facts(d):
    """Tie patys skaičiai lentelei ir suvestinei: suma, didžiausias mėnuo, formulė, suvestinės tekstas."""
    rows = d["rows"]
    total = round(sum(r["amount"] for r in rows), 2)
    top = max(rows, key=lambda r: r["amount"])          # lygios sumos – pirmasis
    n = len(rows)
    when = MONTH_ACC.get(top["label"].lower())
    when = when if when else f"„{top['label']}“"
    cnt = COUNT_GEN.get(n, str(n))
    body = (f"Bendra {cnt} mėnesių suma – {money(total)}. Didžiausia suma buvo {when} – {money(top['amount'])}."
            if n > 1 else f"Bendra suma – {money(total)}.")
    reply1 = d.get("reply1") or (f"Perkėliau {n} eilutes." if n > 1 else "Perkėliau 1 eilutę.")
    return {"total": total, "top": top, "formula": f"=SUM(B2:B{n + 1})", "body": body, "reply1": reply1}


def timeline(d):
    """Visų įvykių laikai (s nuo efekto pradžios). Skaitymo pauzės pridedamos atskirai nuo kameros judesių."""
    n, f = len(d["rows"]), facts(d)
    t = {"msg1": 1.1, "to_paper": 3.0, "pairs": 3.6}
    t["step"] = min(0.9, 2.0 / max(1, n - 1))
    t["fly"] = 0.95
    t["pairs_end"] = t["pairs"] + t["step"] * (n - 1) + t["fly"]
    t["reply1"] = t["pairs_end"] + 0.15
    t["msg2"] = t["reply1"] + 0.55
    t["to_sum"] = t["msg2"] + 1.2
    t["select"] = t["to_sum"] + 0.55
    t["value"] = t["select"] + 0.45
    t["zoom_out"] = t["value"] + 0.6                    # kamera atsitraukia, matyti abu langai
    t["switch"] = t["zoom_out"] + 0.45                  # „Excel“ atsitraukia, iškyla „Word“
    t["to_chat"] = t["switch"] + 0.75                   # priartinama prie „Word“ pokalbio
    t["word_msg"] = t["to_chat"] + 0.35                 # visa žinutė iš karto (abi eilutės)
    t["hold"] = t["to_chat"] + 0.75                     # kamera vietoje ir žinutė visiškai matoma
    t["hold_end"] = t["hold"] + d["word_hold"]
    t["heading"] = t["hold_end"] + 0.8
    t["body"] = t["heading"] + 0.6
    t["last"] = t["body"] + min(3.5, max(1.2, len(f["body"]) / 55))
    t["final_msg"] = t["last"] + 0.3
    t["end"] = t["last"] + d["final_hold"]
    return t


def length(data):
    return round(timeline(clean(data))["end"], 2)


def sfx(it, t0, dur=None):
    """Garsai: žinučių „pop“, juostelių skrydis ir nusileidimas, langų perjungimas (pritaikoma prie greičio)."""
    d = clean(it.get("data"))
    t = timeline(d)
    k = float(dur or t["end"]) / t["end"]
    ev = [(t[x], "pop") for x in ("msg1", "reply1", "msg2", "word_msg", "final_msg")]
    for i in range(len(d["rows"])):
        a = t["pairs"] + i * t["step"]
        ev += [(a, "whoosh"), (a + t["fly"], "tap")]
    ev += [(t["value"], "tap"), (t["switch"], "whoosh")]
    return sorted((t0 + x * k, s) for x, s in ev)


# ======================= kamera ir piešimo pagalbinės =======================
def _key(t, keys):
    """Kameros padėtis laiku t: (cx, cy, priartinimas) tarp raktinių kadrų su švelniu greitėjimu / lėtėjimu."""
    if t <= keys[0][0]:
        return keys[0][1:]
    for (a, *p), (b, *q) in zip(keys, keys[1:]):
        if t <= b:
            k = ease((t - a) / max(1e-6, b - a))
            return tuple(x + (y - x) * k for x, y in zip(p, q))
    return keys[-1][1:]


class View:
    """Pasaulio taškas -> ekrano taškas: grupės (lango) transformacija, tada kamera ir išvesties mastelis."""

    def __init__(self, W, H, cam, group=(1.0, 0.0, 0.0, 540.0, 900.0)):
        cx, cy, z = cam
        gs, gx, gy, gcx, gcy = group
        self.s = min(W / 1080, H / 1920)
        self.ox, self.oy = (W - 1080 * self.s) / 2, (H - 1920 * self.s) / 2
        self.cam, self.g = (cx, cy, z), group
        self.k = gs * z * self.s

    def pt(self, x, y):
        gs, gx, gy, gcx, gcy = self.g
        x, y = gcx + (x - gcx) * gs + gx, gcy + (y - gcy) * gs + gy
        cx, cy, z = self.cam
        return self.ox + ((x - cx) * z + 540) * self.s, self.oy + ((y - cy) * z + 960) * self.s

    def box(self, x, y, w, h):
        (a, b), (c, e) = self.pt(x, y), self.pt(x + w, y + h)
        return a, b, c, e


_fonts = {}


def font(size, bold=False):
    key = (max(6, int(size)), bold)
    if key not in _fonts:
        _fonts[key] = ImageFont.truetype(FONT_B if bold else FONT, key[0])
    return _fonts[key]


def wrap(text, size, width, bold=False):
    """Eilutės pagal plotį (matuojama pasaulio dydžiu – vienodas laužymas bet kokiu priartinimu)."""
    f, out = font(size, bold), []
    for para in text.split("\n"):
        line = ""
        for w in para.split():
            cand = (line + " " + w).strip()
            if f.getlength(cand) <= width * 0.94 or not line:
                line = cand
            else:
                out.append(line)
                line = w
        out.append(line)
    return out


def text(g, v, x, y, s, size, fill, bold=False, anchor="la"):
    px, py = v.pt(x, y)
    g.text((px, py), s, font=font(size * v.k, bold), fill=fill, anchor=anchor)


def soft_shadow(cv, poly, alpha, blur=10):
    """Minkštas šešėlis po daugiakampiu (piešiama sumažintai – pigu)."""
    W, H = cv.size
    q = 6
    m = Image.new("L", (W // q + 2, H // q + 2), 0)
    ImageDraw.Draw(m).polygon([(x / q, y / q) for x, y in poly], fill=int(255 * alpha))
    m = m.filter(ImageFilter.GaussianBlur(max(1, blur / q))).resize((W, H), Image.BILINEAR)
    cv.paste((0, 0, 0), (0, 0), m)


# ======================= scenos dalys =======================
def _window(cv, g, v, rect, app, doc, color, assistant, chat):
    """Programos langas: pavadinimo juosta, darbo sritis kairėje, šio dokumento pokalbis dešinėje."""
    x, y, w, h = rect
    a, b, c, e = v.box(x, y, w, h)
    soft_shadow(cv, [(a + 18 * v.k, b + 30 * v.k), (c + 18 * v.k, b + 30 * v.k), (c + 18 * v.k, e + 40 * v.k),
                     (a + 18 * v.k, e + 40 * v.k)], 0.55, 30 * v.k)
    g.rounded_rectangle((a, b, c, e), radius=14 * v.k, fill=(246, 246, 248), outline=(200, 200, 206), width=max(1, int(v.k)))
    g.rounded_rectangle(v.box(x, y, w, 56), radius=14 * v.k, fill=color)
    g.rectangle(v.box(x, y + 40, w, 16), fill=color)
    icon = v.box(x + 18, y + 12, 32, 32)
    g.rounded_rectangle(icon, radius=6 * v.k, fill=(255, 255, 255))
    text(g, v, x + 34, y + 28, app[0], 20, color, True, "mm")
    text(g, v, x + 64, y + 28, f"{doc} – {app}", 22, (255, 255, 255), False, "lm")
    for i, col in enumerate(((236, 106, 94), (245, 191, 79), (98, 197, 84))):
        cx_, cy_ = v.pt(x + w - 90 + i * 28, y + 28)
        r = 8 * v.k
        g.ellipse((cx_ - r, cy_ - r, cx_ + r, cy_ + r), fill=col)
    # pokalbio skydelis (šiam dokumentui)
    g.rectangle(v.box(x + SPLIT, y + 56, w - SPLIT, h - 56), fill=(255, 255, 255))
    g.line([v.pt(x + SPLIT, y + 56), v.pt(x + SPLIT, y + h)], fill=(214, 214, 220), width=max(1, int(2 * v.k)))
    av = v.box(x + SPLIT + 20, y + 72, 40, 40)
    g.ellipse(av, fill=(217, 119, 87) if assistant == "Claude Code" else (16, 163, 127))
    text(g, v, x + SPLIT + 40, y + 92, assistant[0], 22, (255, 255, 255), True, "mm")
    text(g, v, x + SPLIT + 72, y + 78, assistant, 22, (30, 30, 36), True)
    text(g, v, x + SPLIT + 72, y + 104, f"Pokalbis · {doc}", 16, (120, 120, 130))
    g.line([v.pt(x + SPLIT, y + 130), v.pt(x + w, y + 130)], fill=(230, 230, 235), width=max(1, int(v.k)))
    yy = y + 150
    for who, msg, k in chat:                            # (kas, tekstas, 0..1 pasirodymas)
        if k <= 0 or not msg.strip():
            continue
        lines = wrap(msg, 23, w - SPLIT - 90)
        bh = 24 + 31 * len(lines)
        lift = (1 - ease(min(1.0, k))) * 18
        bw = max(font(23).getlength(s_) for s_ in lines) / 0.94 + 30
        bw = min(w - SPLIT - 40, bw)
        bx = x + w - 20 - bw if who == "me" else x + SPLIT + 20
        fill = (214, 232, 255) if who == "me" else (241, 241, 245)
        g.rounded_rectangle(v.box(bx, yy + lift, bw, bh), radius=16 * v.k, fill=fill)
        for i, s_ in enumerate(lines):
            text(g, v, bx + 15, yy + lift + 12 + 31 * i, s_, 23, (24, 24, 30))
        yy += bh + 16


def _sheet(g, v, d, f, cells, sel, formula_on, show_total):
    """Skaičiuoklės lapas: formulių juosta, stulpeliai „Mėnuo“ ir „Suma“, užpildytos eilutės ir sumos langelis."""
    x, y, w, h = WIN_EXCEL
    g.rectangle(v.box(x, y + 56, SPLIT, 52), fill=(255, 255, 255))
    text(g, v, x + 18, y + 82, "fx", 22, (110, 110, 120), True, "lm")
    g.line([v.pt(x + 60, y + 64), v.pt(x + 60, y + 100)], fill=(210, 210, 216), width=max(1, int(v.k)))
    if formula_on:
        text(g, v, x + 76, y + 82, f["formula"], 24, (20, 20, 24), False, "lm")
    top = y + HEAD_Y
    g.rectangle(v.box(x, top, SPLIT, h - HEAD_Y), fill=(255, 255, 255))
    g.rectangle(v.box(x, top, SPLIT, ROW_H), fill=(236, 238, 241))
    g.rectangle(v.box(x, top, COL_X[1] - COL_X[0], h - HEAD_Y), fill=(236, 238, 241))
    nrows = int((h - HEAD_Y) / ROW_H)
    lc, lw = (214, 216, 222), max(1, int(v.k))
    for i in range(nrows + 1):
        g.line([v.pt(x, top + i * ROW_H), v.pt(x + SPLIT, top + i * ROW_H)], fill=lc, width=lw)
        if i <= nrows - 1:
            text(g, v, x + (COL_X[1] - COL_X[0]) / 2, top + i * ROW_H + ROW_H / 2, str(i + 1), 18, (110, 110, 120),
                 False, "mm")
    for cx_ in COL_X[1:]:
        g.line([v.pt(cx_, top), v.pt(cx_, y + h)], fill=lc, width=lw)
    text(g, v, COL_X[1] + 14, top + ROW_H / 2, "Mėnuo", 22, (40, 40, 48), True, "lm")
    text(g, v, COL_X[2] + 14, top + ROW_H / 2, "Suma", 22, (40, 40, 48), True, "lm")
    for i, (lab_on, amt_on) in enumerate(cells):
        cy_ = top + (i + 1) * ROW_H + ROW_H / 2
        if lab_on:
            text(g, v, COL_X[1] + 14, cy_, d["rows"][i]["label"], 23, (20, 20, 24), False, "lm")
        if amt_on:
            text(g, v, COL_X[3] - 14, cy_, money(d["rows"][i]["amount"]), 23, (20, 20, 24), False, "rm")
    ty = top + (len(d["rows"]) + 1) * ROW_H
    if sel:
        g.rectangle(v.box(COL_X[2], ty, COL_X[3] - COL_X[2], ROW_H), outline=GREEN, width=max(2, int(4 * v.k)))
    if show_total:
        text(g, v, COL_X[3] - 14, ty + ROW_H / 2, money(f["total"]), 23, (20, 20, 24), True, "rm")


def _cell_center(i, col):
    return (COL_X[col] + COL_X[col + 1]) / 2, WIN_EXCEL[1] + HEAD_Y + (i + 1) * ROW_H + ROW_H / 2


def _paper_tex(d, gone, ts):
    """Popieriaus tekstūra (ts – mastelis): grūdėtas, su užsirietusiu kampu; išimtų eilučių vietoje – tarpas."""
    pw, ph = int(PAPER[2] * ts), int(PAPER[3] * ts)
    rng = np.random.default_rng(3)
    base = 246 + rng.normal(0, 3.5, (ph // 2 + 1, pw // 2 + 1))
    a = np.dstack([base, base - 2, base - 9]).clip(0, 255).astype(np.uint8)
    im = Image.fromarray(a).resize((pw, ph), Image.BILINEAR).convert("RGBA")
    g = ImageDraw.Draw(im)
    f_t, f_b = font(34 * ts, True), font(25 * ts)
    g.text((40 * ts, 44 * ts), "ATASKAITA", font=f_t, fill=(40, 40, 46, 255))
    g.text((40 * ts, 96 * ts), d["title"][:34], font=font(19 * ts), fill=(110, 110, 118, 255))
    g.line((40 * ts, 136 * ts, pw - 40 * ts, 136 * ts), fill=(150, 150, 158, 255), width=max(1, int(2 * ts)))
    for i, r in enumerate(d["rows"]):
        if i in gone:
            continue
        yy = _paper_row_y(i) * ts
        g.text((40 * ts, yy), r["label"], font=f_b, fill=(36, 36, 42, 255), anchor="lm")
        g.text((pw - 40 * ts, yy), money(r["amount"]), font=f_b, fill=(36, 36, 42, 255), anchor="rm")
        g.line((40 * ts, yy + 24 * ts, pw - 40 * ts, yy + 24 * ts), fill=(214, 212, 205, 255), width=max(1, int(ts)))
    c = 70 * ts                                          # užsirietęs apatinis dešinysis kampas
    g.polygon([(pw - c, ph), (pw, ph - c), (pw, ph)], fill=(0, 0, 0, 0))
    g.polygon([(pw - c, ph), (pw, ph - c), (pw - c * 0.95, ph - c * 0.95)], fill=(222, 219, 210, 255))
    g.line([(pw - c, ph), (pw - c * 0.95, ph - c * 0.95), (pw, ph - c)], fill=(190, 186, 176, 255), width=max(1, int(ts)))
    return im


def _paper_row_y(i):
    return 186 + i * 62


def _paper_quad(v, lift=0.0, dy=0.0):
    """Popieriaus kampai ekrane: pasuktas ir pakreiptas (viršus toliau), kybo virš lentelės."""
    cx, cy, pw, ph, rz = PAPER
    pts = []
    for px, py in ((-pw / 2, -ph / 2), (pw / 2, -ph / 2), (pw / 2, ph / 2), (-pw / 2, ph / 2)):
        p = rot(np.array((px, py, 0.0)), rx=0.32, rz=rz)
        x, y = persp(0, 0, p + np.array((0, 0, 60 + lift)), 2600)
        pts.append(v.pt(cx + x, cy + y + dy))
    return pts


def _paper_point(quad, u, w):
    """Taškas popieriuje (u, w – 0..1) ekrano koordinatėmis (bilinijinis artinys)."""
    (a, b), (c, e), (f_, g_), (h_, i_) = quad
    top = (a + (c - a) * u, b + (e - b) * u)
    bot = (h_ + (f_ - h_) * u, i_ + (g_ - i_) * u)
    return top[0] + (bot[0] - top[0]) * w, top[1] + (bot[1] - top[1]) * w


def _card(cv, g, v, s, x, y, lift, k_scale):
    """Atsiskyrusi popieriaus juostelė (mėnuo arba suma) su šešėliu – kuo aukščiau, tuo didesnis ir toliau šešėlis."""
    size = 25 * v.k * k_scale
    f = font(size)
    tw = f.getlength(s) + 24 * v.k * k_scale
    th = size * 1.7
    sx, sy = x + lift * 0.5 * v.k, y + lift * 0.9 * v.k
    soft_shadow(cv, [(sx - tw / 2, sy - th / 2), (sx + tw / 2, sy - th / 2), (sx + tw / 2, sy + th / 2),
                     (sx - tw / 2, sy + th / 2)], 0.3 + lift * 0.004, (4 + lift * 0.25) * v.k)
    g.rounded_rectangle((x - tw / 2, y - th / 2, x + tw / 2, y + th / 2), radius=6 * v.k, fill=(250, 248, 240),
                        outline=(210, 206, 196), width=max(1, int(v.k)))
    g.text((x, y), s, font=f, fill=(30, 30, 36), anchor="mm")


# ======================= visa animacija =======================
def make_draw(it, W, H, n, fps):
    """Piešėjas draw(kadras, u): u – efekto dalis 0..1 (u * trukmė = laikas nuo efekto pradžios)."""
    d = clean(it.get("data"))
    f, T = facts(d), timeline(d)
    dur = T["end"]
    nr = len(d["rows"])
    s = min(W / 1080, H / 1920)
    yy = np.linspace(0, 1, H, dtype=np.float32)[:, None]
    xx = np.linspace(-1, 1, W, dtype=np.float32)[None, :]
    bgv = (1 - 0.35 * (xx ** 2 + (yy * 2 - 1) ** 2)) * 1.0
    bg = Image.fromarray(np.dstack([24 + 18 * bgv * (1 - yy), 30 + 22 * bgv * (1 - yy), 48 + 30 * bgv])
                         .clip(0, 255).astype(np.uint8))
    textures = {}
    sum_y = WIN_EXCEL[1] + HEAD_Y + (nr + 1) * ROW_H
    sum_cy = (WIN_EXCEL[1] + 82 + sum_y) / 2 + 20
    keys = [(0.0, 540, 900, 1.0), (0.8, 540, 900, 1.0), (1.5, 840, 960, 1.9), (T["to_paper"], 840, 960, 1.9),
            (T["pairs"], 330, 660, 1.3), (T["pairs_end"] - 0.1, 330, 660, 1.3), (T["reply1"] + 0.35, 840, 980, 1.9),
            (T["to_sum"], 840, 980, 1.9), (T["select"], 330, sum_cy, 1.6), (T["zoom_out"], 330, sum_cy, 1.6),
            (T["switch"], 540, 960, 1.0), (T["to_chat"], 540, 960, 1.0), (T["hold"], 840, 960, 1.9),
            (T["hold_end"], 840, 960, 1.9), (T["heading"], 340, 900, 1.6), (T["last"], 340, 900, 1.6),
            (T["last"] + 0.7, 500, 900, 1.25)]
    body_lines = wrap(f["body"], 30, 450)
    head_lines = wrap(d["title"], 38, 450, True)

    def paper(gone):
        key = tuple(sorted(gone))
        if key not in textures:
            textures.clear()
            textures[key] = _paper_tex(d, set(gone), s * 2)
        return textures[key]

    def state(t):
        """Kas matoma laiku t (naudoja ir testai)."""
        done = [t >= T["pairs"] + i * T["step"] + T["fly"] for i in range(nr)]
        chars = 0 if t < T["body"] else int(len(f["body"]) * min(1.0, (t - T["body"]) / (T["last"] - T["body"])))
        hchars = 0 if t < T["heading"] else int(len(d["title"]) * min(1.0, (t - T["heading"]) / 0.45))
        return {"placed": done, "word_msg": t >= T["word_msg"], "heading_chars": hchars, "body_chars": chars,
                "final_msg": t >= T["final_msg"], "total_shown": t >= T["value"]}

    def draw_scene(t):
        cam = _key(t, keys)
        st = state(t)
        cv = bg.copy()                                    # RGB: permatomi piešiniai susimaišo su fonu
        sw = ease((t - T["switch"]) / 0.7)
        # ---- Excel (atsitraukia, kai iškyla Word) ----
        if sw < 1:
            ve = View(W, H, cam, (1 - 0.18 * sw, 0, -240 * sw, 540, 900))
            g = ImageDraw.Draw(cv, "RGBA")
            chat = [("me", d["msg1"], (t - T["msg1"]) / 0.3), ("ai", f["reply1"], (t - T["reply1"]) / 0.3),
                    ("me", d["msg2"], (t - T["msg2"]) / 0.3)]
            _window(cv, g, ve, WIN_EXCEL, "Excel", "Ataskaita.xlsx", GREEN, d["assistant"], chat)
            cells = [(p, p) for p in st["placed"]]
            _sheet(g, ve, d, f, cells, t >= T["select"], T["select"] <= t, st["total_shown"])
            gone = [i for i in range(nr) if t >= T["pairs"] + i * T["step"] + 0.05]
            away = ease((t - T["reply1"]) / 0.8)            # tuščias popierius pakyla ir nuslenka šalin
            quad = _paper_quad(ve, 140 * away, -1100 * away)
            if away < 1:
                soft_shadow(cv, [(x + (26 + 60 * away) * ve.k, y + (44 + 120 * away) * ve.k) for x, y in quad],
                            0.45 * (1 - away), 26 * ve.k)
                r_ = warp(paper(gone), quad, W, H, Image.BILINEAR)
                if r_:
                    cv.paste(r_[0], (r_[1], r_[2]), r_[0])
            g = ImageDraw.Draw(cv, "RGBA")
            for i in range(nr):                           # skrendančios mėnesio ir sumos juostelės
                a = T["pairs"] + i * T["step"]
                if not a <= t < a + T["fly"]:
                    continue
                u = (t - a) / T["fly"]
                lift = math.sin(math.pi * u) * 46
                src_y = (_paper_row_y(i)) / PAPER[3]
                for col, label, pu in ((1, d["rows"][i]["label"], 0.28), (2, money(d["rows"][i]["amount"]), 0.75)):
                    x0, y0 = _paper_point(quad, pu, src_y)
                    x1, y1 = ve.pt(*_cell_center(i, col))
                    k = ease(u)
                    _card(cv, g, ve, label, x0 + (x1 - x0) * k, y0 + (y1 - y0) * k - lift * ve.k, lift,
                          1 + 0.18 * math.sin(math.pi * u))
            if sw > 0:
                ImageDraw.Draw(cv, "RGBA").rectangle((0, 0, W, H), fill=(8, 10, 18, int(120 * sw)))
        # ---- Word (iškyla iš apačios) ----
        if sw > 0:
            vw = View(W, H, cam, (0.9 + 0.1 * sw, 0, 1300 * (1 - sw), 540, 900))
            g = ImageDraw.Draw(cv, "RGBA")
            chat = [("ai", d["word_msg"], 1.0 if st["word_msg"] else 0.0),
                    ("ai", d["final_msg"], (t - T["final_msg"]) / 0.3)]
            _window(cv, g, vw, WIN_WORD, "Word", "Suvestinė.docx", BLUE, d["assistant"], chat)
            x, y, w, h = WIN_WORD
            g.rectangle(vw.box(x, y + 56, SPLIT, 44), fill=(232, 236, 244))
            for i, lab in enumerate(("Failas", "Pagrindinis", "Įterpimas", "Maketas")):
                text(g, vw, x + 20 + i * 140, y + 78, lab, 17, (70, 76, 90), False, "lm")
            g.rectangle(vw.box(x, y + 100, SPLIT, h - 100), fill=(214, 217, 224))
            pa = vw.box(x + 50, y + 130, SPLIT - 100, h - 150)
            soft_shadow(cv, [(pa[0] + 6 * vw.k, pa[1] + 10 * vw.k), (pa[2] + 6 * vw.k, pa[1] + 10 * vw.k),
                             (pa[2] + 6 * vw.k, pa[3] + 14 * vw.k), (pa[0] + 6 * vw.k, pa[3] + 14 * vw.k)], 0.35, 14 * vw.k)
            g = ImageDraw.Draw(cv, "RGBA")
            g.rectangle(pa, fill=(255, 255, 255))
            px, py = x + 50 + 50, y + 130 + 60
            left = st["heading_chars"]
            for ln in head_lines:
                if left <= 0:
                    break
                text(g, vw, px, py, ln[:left], 38, (24, 36, 70), True)
                left -= len(ln) + 1
                py += 52
            py += 22 if st["heading_chars"] else 0
            left = st["body_chars"]
            for ln in body_lines:
                if left <= 0:
                    break
                text(g, vw, px, py, ln[:left], 30, (30, 30, 36))
                left -= len(ln) + 1
                py += 44
        return cv

    def draw(fr, u):
        t = u * dur
        cv = draw_scene(t)
        fade = min(1.0, t / 0.35, (dur - t) / 0.35)      # švelnus perėjimas iš klipo ir atgal
        return cv if fade >= 1 else Image.blend(fr.convert("RGB"), cv, max(0.0, fade))

    draw.state = state
    draw.timeline = T
    draw.facts = f
    return draw

