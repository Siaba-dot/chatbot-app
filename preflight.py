"""✅ Patikra prieš publikuojant: ar galutinis video techniškai paruoštas Reels / TikTok / Shorts.

Matuojamas TIKRAS failas (ffprobe, EBU R128 garsumas, juodi kadrai ir tyla pradžioje), o ne nustatymai.
Kiekvienas radinys – {"id", "level": ok|info|warn|fail, "title", "detail", "fix"}; „fix“ – tikras veiksmas:
{"settings": {...}} (nustatymų pakeitimas, po jo video perkuriamas) arba {"tool": "..."} (atidaryti įrankį),
arba None – tik patarimas. Ribos ir jų šaltiniai – THRESHOLDS ir OPERATING_COSTS.md / COMPETITIVE_AUDIT.md.

Sluoksnis 1: naudoja video_editor ir style (0). Be žiniatinklio karkasų.
"""
import json
import re
import subprocess

import video_editor
from style import HOOK_POSITIONS, SUBTITLE_POSITIONS

THRESHOLDS = {
    # Instagram Reels iki 3 min. (nuo 2025-01), YouTube Shorts iki 3 min. (nuo 2024-10)
    "max_len_vertical": 180.0,
    "ideal_len": (15.0, 90.0),
    # Garsumas: platformos oficialiai skelbia tik YouTube (~ -14 LUFS); kitoms – Nepatvirtinta, todėl plati riba
    "lufs": (-18.0, -11.0),
    "true_peak": -1.0,
    # Saugios zonos 9:16 (Meta: viršus ~14 %, apačia 20–35 %; TikTok: apačia ~270 px iš 1920)
    "top_zone": 0.14,
    "bottom_zone": 0.80,
    "start_silence": 1.0,
}


def _run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, errors="ignore")


def measure(path):
    """Tikri failo matavimai: raiška, kadrai, kodekai, trukmė, garsumas, pradžios juodumas ir tyla."""
    info = video_editor.probe(path)
    j = json.loads(_run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,codec_name",
                         "-of", "json", path]).stdout or "{}")
    codecs = {s.get("codec_type"): s.get("codec_name") for s in j.get("streams", [])}
    m = {"width": info["width"], "height": info["height"], "fps": info["fps"], "duration": round(info["duration"], 2),
         "has_audio": info["has_audio"], "vcodec": codecs.get("video"), "acodec": codecs.get("audio"),
         "lufs": None, "true_peak": None, "black_start": 0.0, "silence_start": 0.0}
    if info["has_audio"]:
        err = _run(["ffmpeg", "-nostats", "-hide_banner", "-i", path, "-vn", "-af", "ebur128=peak=true",
                    "-f", "null", "-"]).stderr
        summary = err[err.rfind("Summary:"):] if "Summary:" in err else err
        i_ = re.search(r"I:\s*(-?[\d.]+|-inf)\s*LUFS", summary)
        p_ = re.search(r"True peak:\s*Peak:\s*(-?[\d.]+|-inf)", summary, re.S)
        m["lufs"] = float(i_.group(1)) if i_ and i_.group(1) != "-inf" else None
        m["true_peak"] = float(p_.group(1)) if p_ and p_.group(1) != "-inf" else None
    head = _run(["ffmpeg", "-nostats", "-hide_banner", "-t", "3", "-i", path, "-vf", "blackdetect=d=0.1:pix_th=0.10",
                 "-af", "silencedetect=n=-40dB:d=0.3", "-f", "null", "-"]).stderr if info["has_audio"] else \
        _run(["ffmpeg", "-nostats", "-hide_banner", "-t", "3", "-i", path, "-vf", "blackdetect=d=0.1:pix_th=0.10",
              "-f", "null", "-"]).stderr
    b = re.search(r"black_start:\s*0(?:\.0+)?\s+black_end:\s*([\d.]+)", head)
    m["black_start"] = round(float(b.group(1)), 2) if b else 0.0
    s0 = re.search(r"silence_start:\s*-?0(?:\.\d+)?\s", head)
    if s0:
        e = re.search(r"silence_end:\s*([\d.]+)", head[s0.end():])
        m["silence_start"] = round(float(e.group(1)), 2) if e else min(3.0, m["duration"])
    return m


def _item(id_, level, title, detail="", fix=None):
    return {"id": id_, "level": level, "title": title, "detail": detail, "fix": fix}


def _f(x):
    return f"{x:.1f}".replace(".", ",")


def check(m, settings, stale=False):
    """Taisyklės matavimams ir projekto nustatymams. Grąžina radinių sąrašą (blogiausi pirmi)."""
    s, T, out = settings or {}, THRESHOLDS, []
    vertical = m["height"] > m["width"]
    if stale:
        out.append(_item("stale", "fail", "Video neatitinka dabartinių pakeitimų",
                         "Projektas pakeistas po video sukūrimo – sukurkite video iš naujo.", {"tool": "export"}))
    if vertical:
        ok = (m["width"], m["height"]) == (1080, 1920)
        out.append(_item("resolution", "ok" if ok else "warn", f"Raiška {m['width']}×{m['height']}",
                         "" if ok else "Reels, TikTok ir Shorts rekomenduoja 1080×1920 (9:16)."))
    codec_ok = m["vcodec"] == "h264" and (m["acodec"] in ("aac", None))
    out.append(_item("codec", "ok" if codec_ok else "warn", "Failo formatas (H.264 + AAC)" if codec_ok
                     else f"Neįprastas formatas: {m['vcodec']} / {m['acodec']}",
                     "" if codec_ok else "Kai kurios programėlės tokį failą perkoduoja ir prarandama kokybė."))
    d = m["duration"]
    if vertical and d > T["max_len_vertical"]:
        out.append(_item("length", "fail", f"Per ilgas: {_f(d)} s",
                         "Reels ir Shorts priima iki 3 min. Sutrumpinkite video.", {"settings": {"length": "90 s"}}))
    elif vertical and not (T["ideal_len"][0] <= d <= T["ideal_len"][1]):
        out.append(_item("length", "info", f"Trukmė {_f(d)} s",
                         "Dažniausiai rekomenduojama 15–90 s (Nepatvirtinta – platformos ilgio nerekomenduoja)."))
    else:
        out.append(_item("length", "ok", f"Trukmė {_f(d)} s"))
    if not m["has_audio"]:
        out.append(_item("audio", "warn", "Video be garso", "Platformos be garso video rodo rečiau (Nepatvirtinta)."))
    elif m["lufs"] is None:
        out.append(_item("audio", "warn", "Garsas tylus arba neišmatuojamas"))
    else:
        lo, hi = T["lufs"]
        good = lo <= m["lufs"] <= hi and (m["true_peak"] is None or m["true_peak"] <= T["true_peak"])
        detail = "" if good else (
            "Per tylu – telefone teks pasigarsinti." if m["lufs"] < lo else
            "Per garsu – platforma patildys ir gali iškraipyti." if m["lufs"] > hi else
            "Garso viršūnės per aukštos – galimas traškesys.")
        out.append(_item("loudness", "ok" if good else "warn",
                         f"Garsumas {_f(m['lufs'])} LUFS" + (f", viršūnė {_f(m['true_peak'])} dBTP"
                                                             if m["true_peak"] is not None else ""), detail))
    if m["black_start"] >= 0.3:
        out.append(_item("black", "warn", f"Pradžioje {_f(m['black_start'])} s juodo vaizdo",
                         "Pirmos sekundės lemia, ar žiūrovas liks – pradėkite nuo vaizdo."))
    hook = str(s.get("hook") or "").strip()
    if m["has_audio"] and m["silence_start"] >= T["start_silence"] and not hook:
        out.append(_item("start", "warn", f"Pirmos {_f(m['silence_start'])} s – tyla ir be teksto",
                         "Pridėkite kabliuką (tekstą pradžioje) arba iškirpkite tylą.", {"tool": "texts"}))
    elif not hook:
        out.append(_item("hook", "info", "Nėra kabliuko pradžioje",
                         "Trumpas tekstas pirmoms sekundėms padeda sulaikyti žiūrovą.", {"tool": "texts"}))
    else:
        out.append(_item("hook", "ok", "Kabliukas pradžioje"))
    if vertical:
        out += _safe_zones(s)
    if not str(s.get("cta") or "").strip():
        out.append(_item("cta", "info", "Nėra kvietimo veikti pabaigoje",
                         "Pvz. „Parašykite mums“ ar „Sekite daugiau“.", {"tool": "texts"}))
    order = {"fail": 0, "warn": 1, "info": 2, "ok": 3}
    return sorted(out, key=lambda x: order[x["level"]])


def _safe_zones(s):
    out = []
    if s.get("subtitles", True) and s.get("look") != "training":
        y = SUBTITLE_POSITIONS.get(s.get("subs_pos"), 0.72)
        size = float(s.get("subs_size") or 100) / 100
        bottom = y + 0.045 * size  # ~2 eilutės titrų po centru
        if bottom > THRESHOLDS["bottom_zone"]:
            out.append(_item("subs_zone", "warn", "Titrai patenka po programėlės užrašais",
                             "Apačioje Reels ir TikTok rodo aprašymą ir mygtukus – titrai bus uždengti.",
                             {"settings": {"subs_pos": "Žemiau" if y > SUBTITLE_POSITIONS["Žemiau"] else "Viduryje"}}))
        else:
            out.append(_item("subs_zone", "ok", "Titrai saugioje zonoje"))
    if str(s.get("hook") or "").strip():
        hy = HOOK_POSITIONS.get(s.get("hook_pos"), 0.2)
        if hy < THRESHOLDS["top_zone"]:
            out.append(_item("hook_zone", "warn", "Kabliukas per arti viršaus",
                             "Viršuje programėlė rodo skirtukus ir paskyros vardą.", {"settings": {"hook_pos": "Aukščiau"}}))
    return out


def summary(items):
    """Bendra išvada: ready – nėra kritinių klaidų; warn/fail skaičiai."""
    fails = sum(1 for i in items if i["level"] == "fail")
    warns = sum(1 for i in items if i["level"] == "warn")
    return {"ready": fails == 0, "fails": fails, "warns": warns}
