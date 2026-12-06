"""🪟 Išdėstymas „Fonas viršuje“ (9:16): viršuje – pasirinkta nuotrauka ar video, apačioje – sumontuotas video.

Sluoksniai ties sandūra persidengia: viršutinio apatinis kraštas palaipsniui tampa skaidrus (pro jį matyti apatinis
video), toje pačioje vietoje – minkštas tamsus šešėlis, išnykstantis į abi puses. Be šešėlio susiliejimas išlieka.

Fonas dedamas ant viso sumontuoto video (ne ant atskirų klipų), todėl jis tęsiasi be šuolių per klipų sandūras.
Trumpesnis foninis video kartojamas, jo garsas nenaudojamas (lieka tik pagrindinio video garsas).
Visi dydžiai – kadro dalimis (0..1), todėl peržiūra (mažesnė raiška) ir galutinis video atrodo vienodai.
"""
import math
import os
import re

import numpy as np
from PIL import Image

import video_editor

FILE_RE = r"topbg_[a-f0-9]{12}\.(jpg|mp4)"
DEFAULTS = {
    "on": False,
    "file": "",          # topbg_<hex>.jpg | .mp4 projekto aplanke
    "kind": "",          # image | video
    "split": 0.5,        # sandūros vidurys (kadro aukščio dalis)
    "feather": 0.12,     # „Perėjimo plotis“ – persidengimo aukštis (kadro aukščio dalis)
    "shadow": 0.6,       # „Šešėlio stiprumas“ 0..1 (0 – be šešėlio, susiliejimas lieka)
    "top_x": 0.5,        # viršutinio vaizdo poslinkis jo srityje (0 – kairė / viršus, 1 – dešinė / apačia)
    "top_y": 0.5,
    "bot_y": 0.35,       # apatinio video poslinkis aukštyn / žemyn jo srityje
}
LIMITS = {"split": (0.2, 0.8), "feather": (0.0, 0.3), "shadow": (0.0, 1.0),
          "top_x": (0.0, 1.0), "top_y": (0.0, 1.0), "bot_y": (0.0, 1.0)}
SHADOW_ALPHA = 0.75      # stipriausio šešėlio tamsumas sandūros viduryje
SHADOW_MIN = 0.035       # šešėlio spindulys – ne mažesnis nei ši kadro aukščio dalis


def clean(cfg):
    """Patikrinti nustatymai: tik leistini laukai ir ribos; failo vardas – tik pagal šabloną."""
    c = cfg if isinstance(cfg, dict) else {}
    out = dict(DEFAULTS)
    for k, (lo, hi) in LIMITS.items():
        try:
            v = float(c.get(k, DEFAULTS[k]))
            out[k] = round(min(hi, max(lo, v)), 4) if math.isfinite(v) else DEFAULTS[k]
        except (TypeError, ValueError):
            pass
    if re.fullmatch(FILE_RE, str(c.get("file") or "")):
        out["file"] = c["file"]
        out["kind"] = "video" if c["file"].endswith(".mp4") else "image"
    out["on"] = bool(c.get("on")) and bool(out["file"])
    return out


def _even(v):
    return max(2, int(round(v / 2)) * 2)


def geometry(cfg, W, H):
    """Sluoksnių vietos pikseliais: viršutinis [0, top_h), apatinis [bot_y0, H); persidengimas – [bot_y0, top_h)."""
    f = _even(cfg["feather"] * H) if cfg["feather"] > 0 else 0
    bot_y0 = max(0, _even(cfg["split"] * H - f / 2))
    top_h = min(H, bot_y0 + f)                   # persidengimas – lygiai „Perėjimo plotis“
    seam = bot_y0 + f / 2
    bot_h = H - bot_y0
    radius = max(SHADOW_MIN * H, 0.6 * f)
    return {"seam": seam, "feather": f, "top_h": top_h, "bot_y0": bot_y0, "bot_h": bot_h,
            "bot_crop_y": _even(cfg["bot_y"] * (H - bot_h)) if H > bot_h else 0,
            "shadow_r": radius, "shadow_y0": max(0, int(seam - radius)), "shadow_h": _even(2 * radius)}


def _smooth(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def top_mask(g, W):
    """Viršutinio sluoksnio skaidrumas: nepermatomas, o paskutinius `feather` pikselių – švelniai išnyksta."""
    y = np.arange(g["top_h"], dtype=np.float32) + 0.5
    a = 1.0 - _smooth((y - (g["top_h"] - g["feather"])) / max(1, g["feather"])) if g["feather"] else np.ones_like(y)
    return Image.fromarray(np.repeat((a * 255).astype(np.uint8)[:, None], W, axis=1), "L")


def shadow_image(g, W, strength):
    """Minkštas tamsus šešėlis sandūroje: tamsiausias viduryje, išnyksta į abi puses."""
    y = g["shadow_y0"] + np.arange(g["shadow_h"], dtype=np.float32) + 0.5
    a = strength * SHADOW_ALPHA * (1.0 - _smooth(np.abs(y - g["seam"]) / g["shadow_r"]))
    rgba = np.zeros((g["shadow_h"], W, 4), np.uint8)
    rgba[..., 3] = (a * 255).astype(np.uint8)[:, None]
    return Image.fromarray(rgba, "RGBA")


def _cover(bw, bh, W, h, px, py):
    """Fonas uždengia sritį W × h (perteklius nukerpamas pagal poslinkį px, py)."""
    k = max(W / bw, h / bh)
    sw, sh = max(W, _even(bw * k + 1)), max(h, _even(bh * k + 1))
    return sw, sh, int((sw - W) * px), int((sh - h) * py)


def bg_size(path):
    if path.endswith(".jpg"):
        with Image.open(path) as im:
            return im.size
    i = video_editor.probe(path)
    return i["width"], i["height"]


def compose(src, bg, cfg, out, W, H, fps, tmp, quick=False):
    """Sumontuotas video (W × H) + viršutinis fonas -> tas pats dydis ir trukmė, garsas – tik iš pagrindinio video."""
    g = geometry(cfg, W, H)
    mpath, spath = os.path.join(tmp, "topmask.png"), os.path.join(tmp, "shadow.png")
    top_mask(g, W).save(mpath)
    shadow_image(g, W, cfg["shadow"]).save(spath)
    sw, sh, cx, cy = _cover(*bg_size(bg), W, g["top_h"], cfg["top_x"], cfg["top_y"])
    dur = video_editor.media_duration(src)
    bg_in = (["-loop", "1", "-framerate", f"{fps}", "-i", bg] if cfg["kind"] == "image"
             else ["-stream_loop", "-1", "-i", bg])
    graph = (f"color=black:s={W}x{H}:r={fps}[base];"
             f"[0:v]crop={W}:{g['bot_h']}:0:{g['bot_crop_y']},setsar=1[bot];"
             f"[1:v]fps={fps},scale={sw}:{sh},crop={W}:{g['top_h']}:{cx}:{cy},setsar=1,format=yuva420p[t0];"
             f"[2:v]format=gray[m];[t0][m]alphamerge[top];"
             f"[base][bot]overlay=0:{g['bot_y0']}:shortest=1[b1];"
             f"[b1][top]overlay=0:0:eof_action=repeat[b2];"
             f"[b2][3:v]overlay=0:{g['shadow_y0']},format=yuv420p[v]")
    cmd = (["ffmpeg", "-y", "-v", "error", "-i", src] + bg_in
           + ["-loop", "1", "-framerate", f"{fps}", "-i", mpath, "-loop", "1", "-framerate", f"{fps}", "-i", spath,
              "-filter_complex", graph, "-map", "[v]", "-map", "0:a?", "-t", f"{dur:.3f}", "-r", f"{fps}",
              "-c:v", "libx264", "-preset", "ultrafast" if quick else "veryfast", "-crf", "23" if quick else "15",
              "-pix_fmt", "yuv420p", "-c:a", "copy", out])
    p = video_editor.popen(video_editor.limit_threads(cmd))
    if p.wait() != 0 or not os.path.exists(out):
        raise RuntimeError("Nepavyko sudėti fono viršuje")
    return out


def resolve(cfg, workdir, fmt):
    """Įjungtas išdėstymas su esamu failu (tik 9:16) -> nustatymai su keliu; kitaip None."""
    c = clean(cfg)
    if not c["on"] or fmt != "9:16":
        return None
    path = os.path.join(workdir, c["file"])
    return dict(c, path=path) if os.path.exists(path) else None
