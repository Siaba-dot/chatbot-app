"""🔧 Automatinė klaidų korekcija: analizė → problemos → korekcija → pakartotinė analizė → rezultatas.

plan() iš tikrų matavimų (preflight.measure + extra_measure) ir žiūrovo režimo problemų sudaro veiksmus:
  {"id", "title", "detail", "kind": "settings"|"trim"|"render", "patch", "safe", "why_confirm"}
safe=True – taisoma automatiškai (techninės klaidos: juoda pradžia, netyčinė tyla, titrų vieta ir dydis, garsas,
pasenęs ar netinkamų parametrų failas). safe=False – kūrybinis sprendimas (titrų stilius, apkarpymas, ilga pauzė
pradžioje, kai tylos šalinimas sąmoningai išjungtas) – taikoma tik naudotojai patvirtinus.
Garso ir vaizdo sinchronizacija taisoma tik kai poslinkis patikimai nustatytas (srautų trukmės skiriasi > 0,2 s –
tai failo sudėjimo klaida, ištaisoma perkuriant); kitaip – nieko nekeičiama.

Ciklų riba – MAX_CYCLES; ciklas sustoja ir tada, kai problemų nebemažėja (apsauga nuo begalinio taisymo).

Sluoksnis 1: naudoja video_editor (0). Be žiniatinklio karkasų.
"""
import json
import re
import subprocess

import video_editor

MAX_CYCLES = 2
BLACK_AUTO_MAX = 3.0     # ilgesnė juoda pradžia gali būti sąmoninga – klausiama
SILENCE_AUTO = (1.0, 4.0)
TAIL_SILENCE = 1.5


def _run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, errors="ignore")


def extra_measure(path, duration):
    """Tyla pabaigoje ir garso / vaizdo srautų trukmės (sinchronizacijos klaidai nustatyti)."""
    out = {"tail_silence": 0.0, "av_offset": 0.0}
    start = max(0.0, duration - 6.0)
    err = _run(["ffmpeg", "-nostats", "-hide_banner", "-ss", f"{start:.2f}", "-i", path, "-vn", "-af",
                "silencedetect=n=-40dB:d=0.4", "-f", "null", "-"]).stderr
    starts = [float(x) for x in re.findall(r"silence_start:\s*(-?[\d.]+)", err)]
    ends = [float(x) for x in re.findall(r"silence_end:\s*([\d.]+)", err)]
    # paskutinė tyla nesibaigė arba baigėsi kartu su failu (ffmpeg ją uždaro ties srauto pabaiga)
    if starts and (len(ends) < len(starts) or ends[-1] >= duration - start - 0.15):
        out["tail_silence"] = round(duration - (start + max(0.0, starts[-1])), 2)
    j = json.loads(_run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,duration", "-of", "json",
                         path]).stdout or "{}")
    d = {s.get("codec_type"): float(s.get("duration") or 0) for s in j.get("streams", []) if s.get("duration")}
    if d.get("audio") and d.get("video"):
        out["av_offset"] = round(d["audio"] - d["video"], 3)
    return out


def _act(id_, title, detail, kind, patch=None, safe=True, why=""):
    return {"id": id_, "title": title, "detail": detail, "kind": kind, "patch": patch or {}, "safe": safe,
            "why_confirm": why}


def _first_video_clip(clips):
    c = clips[0] if clips else None
    return c if c and not c.get("image") else None


def plan(m, extra, settings, clips, viewer_issues=(), stale=False):
    """Veiksmai pagal matavimus. m – preflight.measure, extra – extra_measure."""
    s, out = settings or {}, []
    first = _first_video_clip(clips)
    last = clips[-1] if clips and not clips[-1].get("image") else None
    deliberate_pauses = s.get("remove_silence") is False
    if stale:
        out.append(_act("stale", "Video neatitinka projekto", "Sukurta iš naujo su dabartiniais nustatymais.", "render"))
    if m.get("height", 1920) > m.get("width", 1080) and (m["width"], m["height"]) != (1080, 1920) \
            or m.get("vcodec") != "h264" or m.get("acodec") not in ("aac", None):
        out.append(_act("export", "Netinkami eksporto parametrai",
                        f"{m['width']}×{m['height']}, {m.get('vcodec')}/{m.get('acodec')} → 1080×1920 H.264/AAC.",
                        "render"))
    if abs(extra.get("av_offset", 0)) > 0.2:
        out.append(_act("av_sync", "Garsas ir vaizdas skirtingo ilgio",
                        f"Skirtumas {extra['av_offset']:+.2f} s – failas sudedamas iš naujo.".replace(".", ","),
                        "render"))
    black = m.get("black_start") or 0
    if black >= 0.3 and first:
        a = (first.get("trim") or [0, first.get("duration")])[0]
        b = (first.get("trim") or [0, first.get("duration")])[1] or first.get("duration")
        cut = round(min(black, max(0.0, (b or 0) - a - 1.0)), 2)
        if cut >= 0.3:
            out.append(_act("black", f"Juoda pradžia {black:.1f} s".replace(".", ","),
                            "Iškerpama pirmojo klipo pradžia.", "trim",
                            {"clip": first["id"], "cut_start": cut}, black <= BLACK_AUTO_MAX,
                            "" if black <= BLACK_AUTO_MAX else "Ilga juoda pradžia gali būti sąmoninga."))
    sil = m.get("silence_start") or 0
    if sil >= SILENCE_AUTO[0] and first and not str(s.get("hook") or "").strip() and black < 0.3:
        a = (first.get("trim") or [0, first.get("duration")])[0]
        b = (first.get("trim") or [0, first.get("duration")])[1] or first.get("duration")
        cut = round(min(sil - 0.2, max(0.0, (b or 0) - a - 1.0)), 2)
        if cut >= 0.5:
            safe = not deliberate_pauses and sil <= SILENCE_AUTO[1]
            out.append(_act("silence_start", f"Tyla pradžioje {sil:.1f} s".replace(".", ","),
                            "Iškerpama tyli pirmojo klipo pradžia.", "trim",
                            {"clip": first["id"], "cut_start": cut}, safe,
                            "" if safe else "Tylos šalinimas išjungtas – pauzė gali būti sąmoninga."))
    tail = extra.get("tail_silence") or 0
    if tail >= TAIL_SILENCE and last and not str(s.get("cta") or "").strip():
        a = (last.get("trim") or [0, last.get("duration")])[0]
        b = (last.get("trim") or [0, last.get("duration")])[1] or last.get("duration")
        speed = float(s.get("speed") or 1.0)
        cut = round(min((tail - 0.5) * speed, max(0.0, (b or 0) - a - 1.0)), 2)
        if cut >= 0.5:
            out.append(_act("silence_end", f"Tyla pabaigoje {tail:.1f} s".replace(".", ","),
                            "Iškerpama tyli paskutinio klipo pabaiga.", "trim",
                            {"clip": last["id"], "cut_end": cut}, not deliberate_pauses,
                            "" if not deliberate_pauses else "Tylos šalinimas išjungtas – pauzė gali būti sąmoninga."))
    lufs = m.get("lufs")
    if lufs is not None and s.get("music") and (lufs > -11 or (m.get("true_peak") or -9) > -1.0):
        vol = int(s.get("music_volume") or 25)
        if vol > 10:
            out.append(_act("loud", "Per garsu", "Sumažinamas muzikos garsumas.", "settings",
                            {"music_volume": max(10, round(vol * 0.7))}))
    elif lufs is not None and lufs < -18 and s.get("music") and int(s.get("music_volume") or 25) < 15:
        out.append(_act("quiet", "Per tylu", "Padidinamas muzikos garsumas.", "settings", {"music_volume": 25}))
    seen = set()
    for i in viewer_issues or []:
        fix = (i.get("fix") or {}).get("settings")
        if not fix:
            continue
        key = json.dumps(fix, sort_keys=True)
        if key in seen:
            continue
        seen.add(key)
        creative = i.get("creative") or "look" in fix or "fit" in fix
        out.append(_act("v_" + i["id"], i["title"], i.get("suggestion") or i.get("detail", ""), "settings", fix,
                        not creative, "Keičia jūsų stilių ar kadravimą – reikia patvirtinimo." if creative else ""))
    return _dedupe(out)


def _dedupe(actions):
    """Du veiksmai keičia tą patį (tą pačią reikšmę ar klipą) – lieka pirmasis."""
    out, used = [], set()
    for a in actions:
        keys = set(a["patch"]) if a["kind"] == "settings" else \
            {("clip", a["patch"].get("clip"), "cut_start" in a["patch"])} if a["kind"] == "trim" else {("render",)}
        if keys & used and a["kind"] != "render":
            continue
        used |= keys
        out.append(a)
    return out


def count(items):
    """Kiek likę problemų (preflight warn/fail)."""
    return sum(1 for i in items if i.get("level") in ("warn", "fail"))


def apply_trim(clip, patch):
    """Kirpimo pakeitimas klipui nuo DABARTINIO kirpimo (pradžia ir pabaiga – nepriklausomai)."""
    dur = float(clip.get("duration") or 0)
    a, b = (clip.get("trim") or [0.0, dur])
    b = b or dur
    a = a + float(patch.get("cut_start") or 0)
    b = b - float(patch.get("cut_end") or 0)
    if b - a < 1.0:
        return False
    clip["trim"] = None if a <= 0.01 and b >= dur - 0.01 else [round(a, 2), round(b, 2)]
    return True
