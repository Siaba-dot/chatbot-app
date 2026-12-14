"""👁 Žiūrovo režimas: socialinių tinklų sąsajos išdėstymas (saugios zonos) ir studijos elementų geometrija.

Visos koordinatės – vertikalaus 9:16 kadro dalimis (0–1), kad tiktų bet kuriai raiškai. Zonos – stačiakampiai,
kuriuos programėlė uždengia savo mygtukais ar tekstu:
  red    – uždengta beveik visada (veiksmų mygtukai, paskyros vardas, aprašymas, viršutiniai skirtukai);
  yellow – gali būti uždengta (aprašymas išsiskleidžia, kiti įrenginiai, reklamos žymės, ilgesnis vardas).

Šaltiniai (tikrinta 2026-12-14; platformos oficialių pikselių specifikacijų organiniams įrašams neskelbia, todėl
tai **apytikslės** reikšmės iš viešų gidų ir Meta reklamų saugių zonų šablono):
  - adaptlypost.com „Social media safe zones 2026“ – TikTok 108/320/60/120 px, Reels 210/310/–/84 px,
    Facebook Reels 100/300 px, Shorts 120/300(360)/–/96 px (1080×1920).
  - reap.video „Short-form video safe zones“ – bendros darbinės paraštės: viršus ~15 %, apačia 25–35 %.
  - Meta reklamų gairės: viršus ~14 %, apačia ~35 %, šonai ~6 % (Reels / Stories).
Sąsaja skiriasi pagal įrenginį, regioną ir programėlės versiją – todėl naršyklėje tai vadinama simuliacija.

Sluoksnis 1: naudoja tik video_editor ir style (0).
"""
import video_editor
from style import HOOK_POSITIONS, SUBTITLE_POSITIONS

W, H = 1080, 1920


def _r(x, y, w, h, level, label):
    return {"x": round(x / W, 4), "y": round(y / H, 4), "w": round(w / W, 4), "h": round(h / H, 4),
            "level": level, "label": label}


# Kiekvienai platformai: pavadinimas, zonos ir naršyklės simuliacijos elementai (ką piešti telefone).
PLATFORMS = {
    "tiktok": {
        "title": "TikTok",
        "zones": [
            _r(0, 0, 1080, 108, "red", "Viršutiniai skirtukai"),
            _r(0, 108, 1080, 60, "yellow", "Viršutiniai skirtukai (kai kuriuose telefonuose)"),
            _r(960, 760, 120, 840, "red", "Veiksmų mygtukai"),
            _r(930, 700, 30, 900, "yellow", "Veiksmų mygtukai (platesni ekranai)"),
            _r(0, 1600, 960, 320, "red", "Vardas, aprašymas, muzika"),
            _r(0, 1440, 960, 160, "yellow", "Išsiskleidęs aprašymas su grotažymėmis"),
            _r(0, 160, 60, 1440, "yellow", "Kairysis kraštas"),
        ],
    },
    "instagram": {
        "title": "Instagram Reels",
        "zones": [
            _r(0, 0, 1080, 130, "red", "Viršutinė juosta"),
            _r(0, 130, 1080, 140, "yellow", "Viršutinė juosta ir žymos (Meta: ~14 %)"),
            _r(996, 1000, 84, 610, "red", "Veiksmų mygtukai"),
            _r(960, 940, 36, 670, "yellow", "Veiksmų mygtukai (platesni ekranai)"),
            _r(0, 1610, 996, 310, "red", "Vardas, aprašymas, muzika"),
            _r(0, 1450, 996, 160, "yellow", "Išsiskleidęs aprašymas"),
        ],
    },
    "facebook": {
        "title": "Facebook Reels",
        "zones": [
            _r(0, 0, 1080, 100, "red", "Viršutinė juosta"),
            _r(0, 100, 1080, 70, "yellow", "Viršutinė juosta (kai kuriuose telefonuose)"),
            _r(980, 1000, 100, 620, "red", "Veiksmų mygtukai"),
            _r(950, 940, 30, 680, "yellow", "Veiksmų mygtukai (platesni ekranai)"),
            _r(0, 1620, 980, 300, "red", "Vardas, aprašymas, muzika"),
            _r(0, 1450, 980, 170, "yellow", "Išsiskleidęs aprašymas"),
        ],
    },
    "youtube": {
        "title": "YouTube Shorts",
        "zones": [
            _r(0, 0, 1080, 120, "red", "Paieška ir meniu"),
            _r(0, 120, 1080, 70, "yellow", "Viršutinė juosta (kai kuriuose telefonuose)"),
            _r(984, 900, 96, 720, "red", "Veiksmų mygtukai"),
            _r(950, 840, 34, 780, "yellow", "Veiksmų mygtukai (platesni ekranai)"),
            _r(0, 1620, 984, 300, "red", "Kanalas, prenumerata, aprašymas"),
            _r(0, 1560, 984, 60, "yellow", "Atidarytas aprašymas"),
        ],
    },
}
PLATFORM_KEYS = tuple(PLATFORMS)
SOURCES = ["https://adaptlypost.com/en/blog/social-media-safe-zones-2026-complete-guide",
           "https://reap.video/blog/short-form-video-safe-zones"]

# Skaitymo greitis: ~3 žodžiai/s ekrano tekstui (trumpi socialinių tinklų tekstai) + 0,5 s pastebėti.
READ_WPS, READ_REACT = 3.0, 0.5
MIN_TEXT_H = 0.022      # mažesnis už ~2,2 % ekrano aukščio tekstas telefone sunkiai įskaitomas (~42 px iš 1920)
MIN_CONTRAST = 3.0      # WCAG 2.2 dideliam tekstui – 3:1


def public():
    """Naršyklei: platformų zonos (be vidinių dalykų)."""
    return {"platforms": {k: {"title": v["title"], "zones": v["zones"]} for k, v in PLATFORMS.items()},
            "sources": SOURCES, "checked": "2026-12-14"}


def overlap(box, zone):
    """Kokia dalis box ploto patenka į zone (0–1)."""
    ix = max(0.0, min(box["x"] + box["w"], zone["x"] + zone["w"]) - max(box["x"], zone["x"]))
    iy = max(0.0, min(box["y"] + box["h"], zone["y"] + zone["h"]) - max(box["y"], zone["y"]))
    area = max(1e-6, box["w"] * box["h"])
    return ix * iy / area


def conflict(box, platform, min_share=0.08):
    """Blogiausias box ir platformos zonų persidengimas: (lygis "red"|"yellow"|None, zonos pavadinimas, dalis)."""
    worst = (None, "", 0.0)
    for z in PLATFORMS[platform]["zones"]:
        share = overlap(box, z)
        if share < min_share:
            continue
        rank = {"red": 2, "yellow": 1}[z["level"]]
        if rank > {"red": 2, "yellow": 1, None: 0}[worst[0]] or (z["level"] == worst[0] and share > worst[2]):
            worst = (z["level"], z["label"], round(share, 2))
    return worst


def subtitle_box(s, width=W, height=H):
    """Titrų sritis (dvi eilutės, iki 84 % pločio) pagal nustatymus – tas pats skaičiavimas kaip video_editor."""
    look = video_editor.SUBTITLE_LOOKS.get(s.get("look"), video_editor.SUBTITLE_LOOKS["modern"])
    y = SUBTITLE_POSITIONS.get(s.get("subs_pos"), 0.72)
    size = float(s.get("subs_size") or 100) / 100
    fs = min(width, height * 0.75) * look["size"] * size / height  # šrifto aukštis kadro aukščio dalimis
    rows = 1 if look.get("mode") in ("popout", "oneword") else 2
    h = fs * rows * 1.05
    return {"x": 0.08, "y": round(y - h / 2, 4), "w": 0.84, "h": round(h, 4), "font": round(fs, 4)}


def hook_box(s, width=W, height=H):
    """Kabliuko sritis (reels_studio._overlay_layout: viršutinis kraštas ~ hook_ypos)."""
    y = HOOK_POSITIONS.get(s.get("hook_pos"), 0.2)
    size = float(s.get("text_size") or 100) / 100
    fs = min(width, height * 0.75) * 0.088 * size / height
    lines = 1 + len(str(s.get("hook") or "")) // 22
    return {"x": 0.09, "y": round(max(0.0, y - 0.01), 4), "w": 0.82, "h": round(fs * 1.15 * min(3, lines) + 0.02, 4),
            "font": round(fs, 4)}


def cta_box(s, width=W, height=H):
    """Kvietimas veikti – paskutinės 2,5 s ties ~44 % aukščio (reels_studio._overlay_layout)."""
    size = float(s.get("text_size") or 100) / 100
    fs = min(width, height * 0.75) * 0.075 * size / height
    return {"x": 0.09, "y": round(0.44 - fs * 1.1, 4), "w": 0.82, "h": round(fs * 1.3, 4), "font": round(fs, 4)}


def logo_box(width=W, height=H, size=0.16, aspect=1.0):
    """Prekės ženklo logotipas – numatyta vieta „Viršuje dešinėje“ (reels_studio.logo_layer)."""
    m = min(width, height) * 0.045
    lw = width * size
    return {"x": round((width - lw - m) / width, 4), "y": 0.06, "w": round(lw / width, 4),
            "h": round(lw * aspect / height, 4)}


def read_time(text):
    """Kiek sekundžių reikia tekstui perskaityti."""
    return READ_REACT + len(str(text).split()) / READ_WPS


def best_subs_pos(platforms=PLATFORM_KEYS, s=None):
    """Titrų padėtis, kuri nekerta raudonų / geltonų zonų nurodytose platformose (pirmenybė – arčiausiai esamos)."""
    s = dict(s or {})
    cur = SUBTITLE_POSITIONS.get(s.get("subs_pos"), 0.72)
    best = None
    for name, y in sorted(SUBTITLE_POSITIONS.items(), key=lambda kv: abs(kv[1] - cur)):
        box = subtitle_box(dict(s, subs_pos=name))
        levels = [conflict(box, p)[0] for p in platforms]
        score = 2 * levels.count("red") + levels.count("yellow")
        if best is None or score < best[0]:
            best = (score, name)
    return best[1]
