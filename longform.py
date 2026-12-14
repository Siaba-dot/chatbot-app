"""✂ Ilgas video → keli trumpi Reels: randa savarankiškas, užbaigtas mintis ilgame įraše (webinare, pokalbyje,
paskaitoje) ir iškerpa jas atskiriems projektams.

Trys būdai (geriausias prieinamas):
  ai     – kalba atpažįstama (Whisper), AI (gpt-4.1-mini) perskaito numeruotus sakinius ir parenka atkarpas,
           kurios prasideda stipria pirma fraze, baigiasi užbaigta mintimi ir suprantamos be konteksto;
           kiekvienai – kabliukas, pavadinimas ir priežastis. AI atsakymas TIKRINAMAS: ribos – tik sakinių ribose,
           trukmė – leistinose ribose, atkarpos nepersidengia (AI nesugalvoja laiko žymų).
  rules  – kalba atpažinta, bet AI nepasiekiamas: sakinių langai vertinami taisyklėmis (klausimas, skaičius,
           „kaip / kodėl / klaida…“ pradžioje, užbaigtas sakinys gale, kalbos tankis).
  pauses – be kalbos atpažinimo (Pagrindinis planas): atkarpos dalijamos ties ilgiausiomis pauzėmis.

Sluoksnis 1: naudoja tik video_editor (0). Be žiniatinklio karkasų.
"""
import json
import re
import subprocess

import video_editor

MIN_LEN, MAX_LEN = 15.0, 90.0      # leistinos ribos (s)
DEFAULT_LEN = (25.0, 60.0)          # numatytoji trukmė (s)
MAX_CLIPS = 8
AI_MODELS = ("gpt-4.1-mini", "gpt-4o-mini")
LEAD, TAIL = 0.12, 0.35             # oras prieš pirmą ir po paskutinio žodžio (s)

HOOK_WORDS = ("kaip", "kodėl", "kas", "kiek", "ar ", "niekada", "visada", "klaida", "paslaptis", "svarbiausia",
              "patarimas", "dauguma", "nežino", "neturėtumėte", "turite", "štai", "trys", "penki", "vienas")
WEAK_START = ("ir", "bet", "o", "tai", "nes", "todėl", "taip", "na", "tada", "vadinasi", "be to")


def clean_len(min_len, max_len):
    a = max(MIN_LEN, min(MAX_LEN, float(min_len or DEFAULT_LEN[0])))
    b = max(MIN_LEN, min(MAX_LEN, float(max_len or DEFAULT_LEN[1])))
    return (a, b) if a <= b else (b, a)


def _ends_sentence(text):
    return bool(re.search(r"[.!?…]\s*$", text.strip()))


def score_window(segs):
    """Taisyklių balas 0–10 atkarpai (sakinių sąrašui)."""
    first = segs[0][0].strip().lower()
    text = " ".join(s[0] for s in segs)
    dur = max(0.1, segs[-1][2] - segs[0][1])
    sc = 4.0
    if first.endswith("?") or "?" in first[:120]:
        sc += 2
    if any(first.startswith(w) or f" {w}" in first[:40] for w in HOOK_WORDS):
        sc += 1.5
    if re.search(r"\d", first):
        sc += 1
    if first.split(" ", 1)[0].strip(",") in WEAK_START:
        sc -= 2.5
    if _ends_sentence(segs[-1][0]):
        sc += 1
    wps = len(text.split()) / dur  # kalbos tankis: 2–3,5 žodžio/s – gyva kalba
    sc += 1 if 2.0 <= wps <= 3.8 else (-1 if wps < 1.2 else 0)
    return max(0.0, min(10.0, round(sc, 1)))


def _windows(segments, lo, hi):
    """Visi sakinių langai, kurių trukmė [lo, hi]."""
    out = []
    for i in range(len(segments)):
        for j in range(i, len(segments)):
            d = segments[j][2] - segments[i][1]
            if d > hi:
                break
            if d >= lo:
                out.append((i, j))
    return out


def _pick(cands, n):
    """Geriausi nepersidengiantys langai: [(balas, i, j, ...)] -> pasirinkti, laiko tvarka."""
    chosen = []
    for c in sorted(cands, key=lambda c: -c[0]):
        if all(c[2] < o[1] or c[1] > o[2] for o in chosen):
            chosen.append(c)
        if len(chosen) >= n:
            break
    return sorted(chosen, key=lambda c: c[1])


def _clip(segments, i, j, duration, **extra):
    """Atkarpa su trupučiu „oro“, bet be gretimo sakinio žodžių."""
    gap = lambda k: (segments[k][2] + segments[k + 1][1]) / 2  # noqa: E731 – pauzės vidurys tarp sakinių
    a = max(0.0, segments[i][1] - LEAD, gap(i - 1) if i > 0 else 0.0)
    b = min(duration, segments[j][2] + TAIL, gap(j) if j + 1 < len(segments) else duration)
    text = " ".join(s[0].strip() for s in segments[i:j + 1])
    return dict({"start": round(a, 2), "end": round(b, 2), "seg": [i, j], "text": text[:600]}, **extra)


def rule_candidates(segments, duration, n=4, min_len=None, max_len=None):
    lo, hi = clean_len(min_len, max_len)
    cands = [(score_window(segments[i:j + 1]), i, j) for i, j in _windows(segments, lo, hi)]
    out = []
    for sc, i, j in _pick(cands, max(1, min(MAX_CLIPS, n))):
        first = segments[i][0].strip()
        out.append(_clip(segments, i, j, duration, score=sc, title=_short(first, 60), hook=_short(first, 48),
                         reason="Parinkta taisyklėmis: stipri pradžia ir užbaigtas sakinys."))
    return out


def _short(text, n):
    text = " ".join(str(text).split())
    return text if len(text) <= n else text[:n].rsplit(" ", 1)[0].rstrip(",;:–-") + "…"


def _numbered(segments, limit_chars=60000):
    lines, total = [], 0
    for k, (t, a, b) in enumerate(segments):
        line = f"[{k}] ({a:.1f}-{b:.1f}s) {t.strip()}"
        total += len(line)
        if total > limit_chars:
            break
        lines.append(line)
    return "\n".join(lines)


def ai_candidates(client, segments, duration, n=4, min_len=None, max_len=None, language="Lithuanian",
                  extra_rules=""):
    """AI parenka atkarpas; atsakymas patikrinamas ir pataisomas (ribos – tik sakinių ribose)."""
    lo, hi = clean_len(min_len, max_len)
    n = max(1, min(MAX_CLIPS, n))
    system = (
        "You are an expert short-form video editor. From a long talk transcript (numbered sentences with times) "
        f"choose up to {n} self-contained moments for vertical Reels/TikTok/Shorts. Each moment must: start with a "
        "strong first sentence that works as a hook without prior context (no 'and', 'so', 'as I said'); end on a "
        f"finished thought; last between {lo:.0f} and {hi:.0f} seconds; not overlap others. Prefer concrete tips, "
        "surprising facts, numbers, stories, strong opinions. Do NOT pick greetings, housekeeping, Q&A logistics. "
        f"Write 'title' (max 60 chars) and 'hook' (on-screen text, max 6 words) in {language} with perfect grammar "
        "and diacritics; 'reason' – one short sentence in Lithuanian why it works. 'score' 1-10 = how strong it "
        "is standalone. Check context: the clip must not start with a pronoun or reference whose meaning is "
        "before the clip, must not drop a following qualification, irony or answer, and must not change the "
        "speaker's meaning; 'context_note' – one short Lithuanian sentence on what context the viewer gets. "
        'Reply only JSON: {"clips": [{"start_seg": int, "end_seg": int, "title": str, "hook": str, '
        '"reason": str, "context_note": str, "score": int}]}' + (extra_rules or ""))
    last = None
    for m in AI_MODELS:
        try:
            r = client.chat.completions.create(
                model=m, temperature=0.3, response_format={"type": "json_object"},
                messages=[{"role": "system", "content": system},
                          {"role": "user", "content": _numbered(segments)}])
            raw = json.loads(r.choices[0].message.content).get("clips") or []
            break
        except Exception as e:  # modelis nepasiekiamas ar blogas JSON – bandom kitą
            last = e
    else:
        raise RuntimeError(f"AI neatsakė: {last}")
    return validate(raw, segments, duration, n, lo, hi)


def _fit(segments, i, j, lo, hi):
    """Pataiso ribas, kad trukmė būtų [lo, hi]: per ilgą trumpina gale, per trumpą ilgina gale (sakiniais)."""
    while j > i and segments[j][2] - segments[i][1] > hi:
        j -= 1
    while j + 1 < len(segments) and segments[j][2] - segments[i][1] < lo \
            and segments[j + 1][2] - segments[i][1] <= hi:
        j += 1
    d = segments[j][2] - segments[i][1]
    return (i, j) if lo <= d <= hi else None


def validate(raw, segments, duration, n, lo, hi):
    """AI pasiūlymai -> patikrintos atkarpos (netinkamos atmetamos, ribos pataisomos)."""
    cands = []
    for c in raw if isinstance(raw, list) else []:
        try:
            i, j = int(c.get("start_seg")), int(c.get("end_seg"))
        except (TypeError, ValueError, AttributeError):
            continue
        if not (0 <= i < len(segments) and 0 <= j < len(segments)) or j < i:
            continue
        fit = _fit(segments, i, j, lo, hi)
        if not fit:
            continue
        try:
            sc = max(1, min(10, int(c.get("score") or 5)))
        except (TypeError, ValueError):
            sc = 5
        cands.append((sc, fit[0], fit[1], c))
    out = []
    for sc, i, j, c in _pick(cands, n):
        out.append(_clip(segments, i, j, duration, score=sc,
                         title=_short(c.get("title") or segments[i][0], 60),
                         hook=_short(c.get("hook") or "", 48), reason=_short(c.get("reason") or "", 200),
                         context_note=_short(c.get("context_note") or "", 200)))
    return out


def pause_candidates(path, duration, n=4, min_len=None, max_len=None, analysis=None):
    """Be kalbos atpažinimo: kalbos intervalai pagal pauzes, sujungti į [lo, hi] ilgio atkarpas."""
    lo, hi = clean_len(min_len, max_len)
    an = analysis if analysis is not None else video_editor.analyze_audio(path)
    sil = video_editor.detect_silences(path, None, 0.35, an) if an else []
    speech = video_editor.keep_segments(duration, sil, 0.0, 0.3) if an else [(0.0, duration)]
    segs = [("", a, b) for a, b in speech]
    gaps = [0.0] + [segs[k][1] - segs[k - 1][2] for k in range(1, len(segs))]
    cands = []
    for i, j in _windows(segs, lo, hi):
        pause_before = gaps[i]
        pause_after = gaps[j + 1] if j + 1 < len(segs) else 2.0
        cands.append((round(min(10.0, 3 + 2 * min(pause_before, 2) + 2 * min(pause_after, 2)), 1), i, j))
    out = []
    for k, (sc, i, j) in enumerate(_pick(cands, max(1, min(MAX_CLIPS, n)))):
        out.append(dict(_clip(segs, i, j, duration, score=sc, title=f"Ištrauka {k + 1}", hook="",
                              reason="Parinkta pagal ilgas pauzes (be kalbos atpažinimo)."), text=""))
    return out


def cut(src, start, end, out_path):
    """Iškerpa atkarpą tiksliai (perkoduojant – pradžia ne tik ties raktiniu kadru). Grąžina out_path."""
    d = max(0.5, float(end) - float(start))
    cmd = video_editor.limit_threads(
        ["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{float(start):.3f}", "-i", src, "-t", f"{d:.3f}",
         "-map", "0:v:0", "-map", "0:a:0?", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
         "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", out_path])
    p = video_editor.popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    _, err = p.communicate()
    if p.returncode != 0:
        raise RuntimeError("Nepavyko iškirpti atkarpos: " + (err or b"").decode(errors="ignore")[-200:])
    return out_path
