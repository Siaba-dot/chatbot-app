"""👁 Žiūrovo režimas: tikra kadrų analizė ir sąsajos konfliktų paieška visame video.

Kas daroma (viskas vietoje, be mokamų paslaugų):
  1. Video kadrai imami 2 k./s, sumažinti iki 360×640 (telefono ekrano proporcijos; kitoks formatas – su juostomis,
     kaip telefone). Vienu ffmpeg procesu, kadrai neišsaugomi diske ir atmintyje laikomas tik vienas.
  2. Kiekviename kadre: veidai (OpenCV Haar kaskada), teksto sritys (morfologinis gradientas – randa ir studijos
     titrus, ir tekstą pačiame filmuotame vaizde), titrų juostos kontrastas (WCAG santykis tarp teksto ir fono),
     vaizdo pokytis (kirpimai ir „sustojęs“ vaizdas – DI žiūrovui).
  3. Radiniai lyginami su kiekvienos platformos zonomis (viewer_zones) ir sujungiami į laiko intervalus.
  4. Nustatymų taisyklės: kabliukas, CTA, logotipas, titrų dydis ir skaitymo laikas.

OCR (teksto perskaitymo) čia nėra: studijos tekstus (titrus, kabliuką, CTA) žinome tiksliai iš projekto, o
filmuotame vaizde randama teksto VIETA (ar ji po mygtukais), ne turinys.

Sluoksnis 1: naudoja video_editor, viewer_zones. Be žiniatinklio karkasų.
"""
import os
import re
import subprocess

import numpy as np

import video_editor
import viewer_zones as vz

SAMPLE_FPS = 2.0
FW, FH = 360, 640
MAX_SECONDS = 240          # ilgesnis video tikrinamas tik iki šios ribos (Reels ≤ 3 min.)
MAX_ISSUES = 60
_CASCADE = None


def _cv():
    import cv2
    return cv2


def _faces(gray):
    global _CASCADE
    cv2 = _cv()
    if _CASCADE is None:
        _CASCADE = cv2.CascadeClassifier(os.path.join(cv2.data.haarcascades, "haarcascade_frontalface_default.xml"))
    found = _CASCADE.detectMultiScale(gray, scaleFactor=1.15, minNeighbors=6, minSize=(36, 36))
    return [(int(x), int(y), int(w), int(h)) for x, y, w, h in (found if len(found) else [])]


def _texts(gray):
    """Teksto sritys: stiprus vietinis kontrastas, horizontaliai sulipę simboliai, teksto proporcijos."""
    cv2 = _cv()
    grad = cv2.morphologyEx(gray, cv2.MORPH_GRADIENT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))
    _, bw = cv2.threshold(grad, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
    if bw.mean() > 90:  # visas kadras „triukšmingas“ (žolė, lapai) – Otsu riba per žema, tekstų neieškom
        _, bw = cv2.threshold(grad, 90, 255, cv2.THRESH_BINARY)
    closed = cv2.morphologyEx(bw, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (13, 3)))
    n, _, stats, _ = cv2.connectedComponentsWithStats(closed, connectivity=8)
    out = []
    for i in range(1, n):
        x, y, w, h, area = stats[i]
        if w < 24 or not (7 <= h <= 110) or w < 1.6 * h or w > FW * 0.98:
            continue
        roi = bw[y:y + h, x:x + w]
        fill = roi.mean() / 255
        if 0.18 <= fill <= 0.85 and area / float(w * h) > 0.45:
            out.append((int(x), int(y), int(w), int(h)))
    return out


def _lum(v):
    c = v / 255.0
    return np.where(c <= 0.03928, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def contrast_ratio(a, b):
    """WCAG kontrasto santykis tarp dviejų pilkumo reikšmių (0–255)."""
    la, lb = float(_lum(np.float32(a))), float(_lum(np.float32(b)))
    hi, lo = max(la, lb), min(la, lb)
    return round((hi + 0.05) / (lo + 0.05), 2)


def band_contrast(gray, band):
    """Titrų juostos kontrastas: šviesus tekstas prieš aplinkinį foną (be kontūro). None – titrų nematyti."""
    cv2 = _cv()
    y0, y1 = max(0, int(band["y"] * FH)), min(FH, int((band["y"] + band["h"]) * FH))
    x0, x1 = int(band["x"] * FW), int((band["x"] + band["w"]) * FW)
    roi = gray[y0:y1, x0:x1]
    if roi.size == 0:
        return None
    text = roi >= 215
    if text.mean() < 0.01:
        return None
    if text.mean() > 0.45:  # šviesus fonas: „teksto“ pikselių daugiau nei fono – tekstas susilieja
        return contrast_ratio(float(np.percentile(roi, 99)), float(np.median(roi)))
    ring = cv2.dilate(text.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))) > 0
    bg = roi[~ring]
    if bg.size < 50:
        return None
    return contrast_ratio(float(np.median(roi[text])), float(np.median(bg)))


def _norm(b):
    x, y, w, h = b
    return {"x": round(x / FW, 3), "y": round(y / FH, 3), "w": round(w / FW, 3), "h": round(h / FH, 3)}


def frames(path, fps=SAMPLE_FPS, limit=MAX_SECONDS):
    """(laikas, RGB kadras 360×640) – po vieną, ffmpeg srautu."""
    cmd = video_editor.limit_threads(
        ["ffmpeg", "-v", "error", "-t", str(limit), "-i", path, "-vf",
         f"fps={fps},scale={FW}:{FH}:force_original_aspect_ratio=decrease,pad={FW}:{FH}:(ow-iw)/2:(oh-ih)/2,"
         "format=rgb24", "-f", "rawvideo", "-"])
    p = video_editor.popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    size, k = FW * FH * 3, 0
    try:
        while True:
            raw = p.stdout.read(size)
            if len(raw) < size:
                break
            yield round(k / fps, 2), np.frombuffer(raw, np.uint8).reshape(FH, FW, 3)
            k += 1
    finally:
        p.stdout.close()
        p.wait()


def subtitle_spans(words, speed=1.0):
    """Kada ekrane yra titrai: frazių intervalai galutiniame laike (žodžiai iš kūrimo plano)."""
    spans = []
    for w, a, b in words or []:
        a, b = float(a) / speed, float(b) / speed + 0.35
        if spans and a - spans[-1][1] < 0.6:
            spans[-1][1] = max(spans[-1][1], b)
        else:
            spans.append([a, b])
    return spans


def _in(t, spans):
    return any(a <= t <= b for a, b in spans)


def analyse(path, settings, words=(), speed=1.0, progress=None):
    """Kadrų analizė. Grąžina {"samples": [...], "events": [...], "duration": s}."""
    cv2 = _cv()
    s = settings or {}
    band = vz.subtitle_box(s)
    subs_on = s.get("subtitles", True) and s.get("look") != "training" and bool(words)
    spans = subtitle_spans(words, speed) if subs_on else []
    dur = video_editor.probe(path)["duration"]
    total = max(1, int(min(dur, MAX_SECONDS) * SAMPLE_FPS))
    samples, events, prev = [], [], None
    for k, (t, rgb) in enumerate(frames(path)):
        gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
        small = cv2.resize(gray, (90, 160), interpolation=cv2.INTER_AREA)
        motion = 0.0 if prev is None else round(float(np.abs(small.astype(np.int16) - prev).mean()), 1)
        prev = small.astype(np.int16)
        faces, texts = [_norm(b) for b in _faces(gray)], [_norm(b) for b in _texts(gray)]
        contrast = band_contrast(gray, band) if _in(t, spans) else None
        samples.append({"t": t, "faces": faces, "texts": texts, "motion": motion, "contrast": contrast,
                        "luma": round(float(gray.mean()), 1)})
        events += _frame_events(t, faces, texts, contrast, s, band)
        if progress and k % 10 == 0:
            progress(min(0.95, k / total))
    return {"samples": samples, "events": events, "duration": round(dur, 2)}


def _edge(b, m=0.004):
    return b["x"] <= m or b["y"] <= m or b["x"] + b["w"] >= 1 - m or b["y"] + b["h"] >= 1 - m


def _frame_events(t, faces, texts, contrast, s, band):
    ev = []
    for f in faces:
        if _edge(f):
            ev.append({"t": t, "kind": "face_edge", "platform": "all", "level": "yellow", "box": f})
        for p in vz.PLATFORM_KEYS:
            lvl, label, share = vz.conflict(f, p, 0.15)
            if lvl:
                ev.append({"t": t, "kind": "face_ui", "platform": p, "level": lvl, "box": f, "zone": label})
    for b in texts:
        if b["x"] <= 0.004 or b["x"] + b["w"] >= 0.996:
            ev.append({"t": t, "kind": "text_edge", "platform": "all", "level": "red", "box": b})
        if b["h"] < vz.MIN_TEXT_H * 0.8 and b["w"] > 0.12:
            ev.append({"t": t, "kind": "text_small", "platform": "all", "level": "yellow", "box": b})
        in_band = abs((b["y"] + b["h"] / 2) - (band["y"] + band["h"] / 2)) < band["h"]
        for p in vz.PLATFORM_KEYS:
            lvl, label, share = vz.conflict(b, p, 0.25)
            if lvl:
                ev.append({"t": t, "kind": "subs_ui" if in_band else "text_ui", "platform": p, "level": lvl,
                           "box": b, "zone": label})
    if contrast is not None and contrast < vz.MIN_CONTRAST and not _boxed(s):
        ev.append({"t": t, "kind": "contrast", "platform": "all", "level": "red" if contrast < 1.6 else "yellow",
                   "box": {k: band[k] for k in ("x", "y", "w", "h")}, "value": contrast})
    return ev


def _boxed(s):
    return bool(video_editor.SUBTITLE_LOOKS.get(s.get("look"), {}).get("box"))


def merge(events, step=1 / SAMPLE_FPS):
    """Vienodi įvykiai gretimuose kadruose -> intervalai. Vienkartinis (1 kadras) teksto radinys – triukšmas."""
    groups = {}
    for e in sorted(events, key=lambda e: e["t"]):
        key = (e["kind"], e["platform"], e["level"])
        g = groups.setdefault(key, [])
        if g and e["t"] - g[-1]["t1"] <= step * 1.6:
            g[-1]["t1"] = e["t"]
            g[-1]["n"] += 1
            if e.get("value") is not None:
                g[-1]["value"] = min(g[-1].get("value", 99), e["value"])
        else:
            g.append({"kind": e["kind"], "platform": e["platform"], "level": e["level"], "t0": e["t"],
                      "t1": e["t"], "n": 1, "box": e["box"], "zone": e.get("zone", ""),
                      **({"value": e["value"]} if e.get("value") is not None else {})})
    out = []
    for (kind, _, _), g in groups.items():
        need = 1 if kind in ("face_ui", "face_edge", "contrast") else 2
        out += [x for x in g if x["n"] >= need]
    return out


def fmt_t(t):
    t = max(0, int(round(t)))
    return f"{t // 60:02d}:{t % 60:02d}"
