"""🔍 Populiaraus video analizė: ką daro sėkmingas video ir keli nauji scenarijai vartotojo sričiai.

Iš įkelto failo (be nuorodų į socialinius tinklus):
  • kalba – tekstu su laikais (Whisper);
  • kirpimai – ffmpeg scenos pokyčiai;
  • kadrai – pirmos 3 s tankiai, po vieną kiekvienam planui, pabaiga (CTA);
  • viskas kartu – AI (vaizdas + tekstas) -> kabliukai, struktūra pagal sekundes, grafika, CTA ir keli scenarijai.
Scenarijai perima tik STRUKTŪRĄ ir technikas, o turinys – vartotojo srities (niche): svetimo video temos,
pavyzdžių ir teksto nekopijuoja (tai įrašyta į AI nurodymus).
"""
import base64
import io
import json
import re
import subprocess

import video_editor

MAX_SECONDS = 180          # analizuojama iki 3 min. (Reels / TikTok / Shorts)
MAX_FRAMES = 24            # kiek kadrų mato AI (kaina ir greitis)
FRAME_SIDE = 512           # kadro dydis AI (ilgoji kraštinė)
MODELS = ("gpt-4.1", "gpt-4.1-mini", "gpt-4o-mini")  # vaizdą supranta visi; pirmas – tiksliausias


def scene_cuts(path, limit=MAX_SECONDS, threshold=0.3):
    """Kirpimų laikai (s): kur vaizdas staigiai pasikeičia."""
    r = subprocess.run(video_editor.limit_threads(
        ["ffmpeg", "-v", "info", "-t", str(limit), "-i", path, "-an", "-vf",
         f"scale=320:-2,select='gt(scene,{threshold})',showinfo", "-f", "null", "-"]),
        capture_output=True, text=True)
    cuts = [float(m) for m in re.findall(r"pts_time:([\d.]+)", r.stderr)]
    out = []
    for t in cuts:  # labai arti vienas kito (blyksniai) – vienas kirpimas
        if not out or t - out[-1] > 0.4:
            out.append(round(t, 2))
    return out


def frame_times(duration, cuts, max_frames=MAX_FRAMES):
    """Kurie kadrai rodomi AI: pirmos 3 s kas 0,5 s, kiekvieno plano vidurys, paskutinės 3 s."""
    first = [t for t in (0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0) if t < duration]
    bounds = [0.0] + [c for c in cuts if 0 < c < duration] + [duration]
    mids = [round((a + b) / 2, 2) for a, b in zip(bounds, bounds[1:]) if (a + b) / 2 > 3.2]
    last = [round(max(0.0, duration - x), 2) for x in (2.5, 0.8) if duration > 6]
    room = max_frames - len(first) - len(last)
    if len(mids) > room:  # per daug planų – tolygiai išretinama
        step = len(mids) / room
        mids = [mids[int(i * step)] for i in range(room)]
    return sorted(set(first + mids + last))


def grab_jpeg(path, t, side=FRAME_SIDE):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", path, "-frames:v", "1", "-vf",
                          f"scale='if(gt(iw,ih),{side},-2)':'if(gt(iw,ih),-2,{side})'", "-q:v", "5",
                          "-f", "image2", "-c:v", "mjpeg", "-"], capture_output=True).stdout
    return raw or None


SCRIPTS = 3                # kiek scenarijų variantų gauna vartotojas (skirtingi kampai)

SYSTEM = (
    "You are an expert short-form video strategist (Reels, TikTok, Shorts). You get a successful video as: its "
    "spoken transcript with timestamps, its cut times, and frames with timestamps. Analyse WHY it works, precisely "
    "and concretely, referring to seconds. Write everything in {language}, with perfect grammar and diacritics. "
    "Then write {n} NEW ORIGINAL scripts for the USER'S OWN business area (field \"user_niche\"; optional "
    "\"user_topic\" narrows it). The analysed video is ONLY a template: reuse its STRUCTURE, pacing and techniques "
    "(hook type, order of parts, length of parts, graphics, CTA type) but NEVER its subject, product, profession, "
    "examples, brand names, claims or sentences. Every scene must be about the user's niche: its customers, their "
    "real problems and objections, the user's services/products, words this audience uses, what can realistically "
    "be filmed in that business, and a CTA that fits it (booking, visit, call, comment, etc.). If the original "
    "is from a different field, translate each technique into the user's field (e.g. a chef's 'one mistake' hook "
    "becomes a hairdresser's 'one mistake' hook about hair). The {n} scripts must differ in angle and hook "
    "(e.g. mistake/myth, before-after or result, behind the scenes or story, tips list, objection or price) – "
    "not rewordings of each other. If user_niche is missing, use user_topic; only if both are missing, keep the "
    "original's area but take clearly different angles. Text in frames (captions, titles) counts as on-screen "
    "text. Reply only JSON:\n"
    "{{\"summary\": \"1-2 sentences: what the video is and why it works\",\n"
    " \"first3\": {{\"what\": \"what happens in 0-3 s (sound, picture, text)\", \"why\": \"why it stops scrolling\", "
    "\"score\": 1-10}},\n"
    " \"hooks\": {{\"verbal\": \"spoken hook + technique\", \"text\": \"on-screen text hook or empty\", "
    "\"visual\": \"visual hook (movement, face, object, contrast)\"}},\n"
    " \"structure\": [{{\"from\": s, \"to\": s, \"part\": \"Kabliukas|Problema|Vertė|Įrodymas|Sprendimas|CTA|...\", "
    "\"what\": \"what is said and shown\", \"why\": \"its job\"}}],\n"
    " \"graphics\": [{{\"at\": s, \"type\": \"titrai|užrašas|rodyklė|zoom|perėjimas|b-roll|emoji|kita\", "
    "\"what\": \"description\"}}],\n"
    " \"pace\": \"editing pace: cuts per 10 s, average shot length, rhythm\",\n"
    " \"cta\": {{\"at\": s, \"text\": \"what viewer is asked to do\", \"type\": \"komentaras|sekti|nuoroda|išsaugoti|"
    "pirkti|kita\", \"why\": \"why it works or how to improve\"}},\n"
    " \"principles\": [\"3-6 reusable lessons\"],\n"
    " \"scripts\": [{{\"title\": \"short\", \"angle\": \"the angle in 2-5 words\", "
    "\"adapted\": \"1 sentence: which technique of the original was moved into the user's niche and how\", "
    "\"text\": \"full spoken script\", \"scenes\": [{{\"from\": s, \"to\": s, "
    "\"say\": \"spoken words\", \"show\": \"what to film\", \"on_screen\": \"text on screen or empty\"}}]}}]}}"
)


def _ask(client, content, language):
    last = None
    for m in MODELS:
        try:
            r = client.chat.completions.create(
                model=m, temperature=0.4, response_format={"type": "json_object"},
                messages=[{"role": "system", "content": SYSTEM.format(language=language, n=SCRIPTS)},
                          {"role": "user", "content": content}])
            return json.loads(r.choices[0].message.content)
        except Exception as e:  # modelis nepasiekiamas ar atsakymas ne JSON – bandom kitą
            last = e
    raise RuntimeError(f"Dirbtinis intelektas neatsakė: {last}")


def _num(x, default=0.0):
    try:
        return round(float(x), 1)
    except (TypeError, ValueError):
        return default


def _txt(x, n=600):
    return str(x or "").strip()[:n]


def _script(ns):
    return {"title": _txt(ns.get("title"), 120), "angle": _txt(ns.get("angle"), 80),
            "adapted": _txt(ns.get("adapted"), 300), "text": _txt(ns.get("text"), 4000),
            "scenes": [{"from": _num(s.get("from")), "to": _num(s.get("to")), "say": _txt(s.get("say"), 600),
                        "show": _txt(s.get("show"), 300), "on_screen": _txt(s.get("on_screen"), 160)}
                       for s in (ns.get("scenes") or []) if isinstance(s, dict)][:15]}


def clean(j, duration):
    """AI atsakymas -> tik laukiami laukai, tekstai apriboti, laikai – skaičiai (naršyklė rodo tik tai)."""
    f3, hk, cta = (j.get(k) if isinstance(j.get(k), dict) else {} for k in ("first3", "hooks", "cta"))
    scripts = j.get("scripts") if isinstance(j.get("scripts"), list) else [j.get("new_script")]  # senas atsakymas
    lst = lambda k: [x for x in (j.get(k) or []) if isinstance(x, dict)][:20]  # noqa: E731
    return {
        "summary": _txt(j.get("summary")),
        "first3": {"what": _txt(f3.get("what")), "why": _txt(f3.get("why")),
                   "score": max(1, min(10, int(_num(f3.get("score"), 5))))},
        "hooks": {k: _txt(hk.get(k)) for k in ("verbal", "text", "visual")},
        "structure": [{"from": _num(s.get("from")), "to": min(duration, _num(s.get("to"))), "part": _txt(s.get("part"), 40),
                       "what": _txt(s.get("what"), 400), "why": _txt(s.get("why"), 300)} for s in lst("structure")],
        "graphics": [{"at": _num(g.get("at")), "type": _txt(g.get("type"), 30), "what": _txt(g.get("what"), 300)}
                     for g in lst("graphics")],
        "pace": _txt(j.get("pace"), 400),
        "cta": {"at": _num(cta.get("at")), "text": _txt(cta.get("text")), "type": _txt(cta.get("type"), 30),
                "why": _txt(cta.get("why"))},
        "principles": [_txt(p, 300) for p in (j.get("principles") or []) if isinstance(p, str)][:8],
        "scripts": [x for x in (_script(x) for x in scripts if isinstance(x, dict)) if x["text"]][:SCRIPTS + 2],
    }


def analyze(client, path, topic="", language="Lithuanian", progress=None, niche=""):
    """Visa analizė. niche – vartotojo sritis, kuriai rašomi scenarijai. progress(dalis, tekstas) – eiga. Grąžina žodyną (žr. clean) + transkripciją ir kirpimus."""
    step = progress or (lambda *_: None)
    info = video_editor.probe(path)
    duration = min(float(info.get("duration") or 0), MAX_SECONDS)
    if duration < 1:
        raise ValueError("Video per trumpas analizei")
    step(0.1, "Atpažįstu kalbą…")
    segments = []
    if info.get("has_audio", True):
        try:
            _, segs, _ = video_editor.transcribe(path, client)
            segments = [(t, a, b) for t, a, b in segs if a < duration]
        except Exception:  # be kalbos (tik muzika) – analizuojama pagal vaizdą
            segments = []
    step(0.35, "Ieškau kirpimų…")
    cuts = scene_cuts(path, duration)
    step(0.5, "Žiūriu kadrus…")
    content = [{"type": "text", "text": json.dumps({
        "user_niche": niche.strip()[:200] or None,
        "user_topic": topic.strip()[:300] or None,
        "duration_s": round(duration, 1),
        "cuts_s": cuts[:120],
        "transcript": [{"from": round(a, 1), "to": round(b, 1), "text": t} for t, a, b in segments][:200],
    }, ensure_ascii=False)}]
    for t in frame_times(duration, cuts):
        jpg = grab_jpeg(path, t)
        if jpg:
            content.append({"type": "text", "text": f"Frame at {t:.1f} s"})
            content.append({"type": "image_url", "image_url": {
                "url": "data:image/jpeg;base64," + base64.b64encode(jpg).decode(), "detail": "low"}})
    step(0.7, "Analizuoju struktūrą ir rašau scenarijus jūsų sričiai…")
    result = clean(_ask(client, content, language), duration)
    result["transcript"] = [{"from": round(a, 1), "to": round(b, 1), "text": t} for t, a, b in segments]
    result["cuts"] = cuts
    result["duration"] = round(duration, 1)
    return result


# ======================= 📊 tikri rezultatai iš statistikos ekrano nuotraukų =======================
# Pats video failas peržiūrų, žiūrėjimo laiko ar sekėjų neturi – juos ištraukiame iš „Insights“ / „Analytics“ nuotraukų.
STATS_MAX_IMAGES = 4
STATS_SIDE = 1600              # skaičiai turi būti įskaitomi
COUNTS = ("views", "reach", "followers", "likes", "comments", "shares", "saves", "follows")
STATS_SYSTEM = (
    "You read analytics screenshots of ONE short video (Instagram Insights, TikTok Analytics, YouTube Studio, "
    "Facebook) and explain the real results using the video's analysis. Copy only numbers that are clearly "
    "visible – never guess; use null when a value is not shown. Convert 12,3 tūkst. / 12.3K -> 12300, 1,2 mln. / "
    "1.2M -> 1200000. followers = the account's follower count; follows = new follows from this video; "
    "avg_watch_s = average watch time in seconds; full_watch_pct = % who watched to the end; retention = points of "
    "the audience retention curve (seconds, % still watching) if a curve is visible. Then, using the transcript and "
    "structure, say what happens in the video where viewers leave and what worked. Write texts in {language}, with "
    "perfect grammar and diacritics. Reply only JSON:\n"
    "{{\"platform\": \"Instagram|TikTok|YouTube|Facebook|kita\", \"views\": n, \"reach\": n, \"followers\": n, "
    "\"likes\": n, \"comments\": n, \"shares\": n, \"saves\": n, \"follows\": n, \"avg_watch_s\": n, "
    "\"full_watch_pct\": n, \"retention\": [{{\"at\": s, \"pct\": n}}],\n"
    " \"drops\": [{{\"at\": s, \"what\": \"what happens in the video then\", \"why\": \"why viewers leave\"}}],\n"
    " \"verdict\": \"2-3 sentences: how the video really performed and why\",\n"
    " \"lessons\": [\"2-5 concrete lessons for the user's next video\"]}}"
)


def _count(x):
    """Skaičius iš AI atsakymo („12,3 tūkst.“, „1.2M“, 4500) -> sveikas skaičius arba None."""
    if x is None or isinstance(x, bool):
        return None
    if isinstance(x, (int, float)):
        return int(x) if 0 <= x < 1e12 else None
    m = re.fullmatch(r"\s*([\d\s.,]+)\s*(k|tūkst\.?|tuks\.?|m|mln\.?)?\s*", str(x).lower())
    if not m:
        return None
    num, unit = m.group(1).replace(" ", ""), m.group(2) or ""
    if unit:
        num = num.replace(",", ".")
    elif re.fullmatch(r"\d{1,3}([.,]\d{3})+", num):
        num = re.sub(r"[.,]", "", num)             # 12.300 / 12,300 – tūkstančių skirtukai
    else:
        num = num.replace(",", ".")
    try:
        v = float(num) * (1000 if unit[:1] in ("k", "t") else 1_000_000 if unit[:1] == "m" else 1)
    except ValueError:
        return None
    return int(round(v)) if 0 <= v < 1e12 else None


def _pct(x):
    try:
        v = float(str(x).replace("%", "").replace(",", ".")) if x is not None and not isinstance(x, bool) else None
    except ValueError:
        return None
    return round(v, 1) if v is not None and 0 <= v <= 100 else None


def clean_stats(j, duration):
    """AI atsakymas -> skaičiai (be spėjimų) + iš jų paskaičiuoti rodikliai (skaičiuoja serveris, ne AI)."""
    out = {k: _count(j.get(k)) for k in COUNTS}
    out["platform"] = _txt(j.get("platform"), 20)
    w = j.get("avg_watch_s")
    try:
        out["avg_watch_s"] = round(float(str(w).replace(",", ".").rstrip("s ")), 1) if w is not None else None
    except ValueError:
        out["avg_watch_s"] = None
    out["full_watch_pct"] = _pct(j.get("full_watch_pct"))
    pts = [{"at": _num(p.get("at")), "pct": _pct(p.get("pct"))} for p in (j.get("retention") or []) if isinstance(p, dict)]
    out["retention"] = sorted([p for p in pts if p["pct"] is not None and 0 <= p["at"] <= duration + 1],
                              key=lambda p: p["at"])[:60]
    out["drops"] = [{"at": _num(d.get("at")), "what": _txt(d.get("what"), 300), "why": _txt(d.get("why"), 300)}
                    for d in (j.get("drops") or []) if isinstance(d, dict)][:6]
    out["verdict"] = _txt(j.get("verdict"), 800)
    out["lessons"] = [_txt(x, 300) for x in (j.get("lessons") or []) if isinstance(x, str)][:6]
    v, f = out["views"], out["followers"]
    acts = [out[k] for k in ("likes", "comments", "shares", "saves") if out[k] is not None]
    out["engagement_pct"] = round(100 * sum(acts) / v, 1) if v and acts else None
    out["views_per_follower"] = round(v / f, 1) if v and f else None
    out["watch_pct"] = (round(min(100.0, 100 * out["avg_watch_s"] / duration), 0)
                        if out["avg_watch_s"] and duration else None)
    return out


def stats_image(data):
    """Įkelta nuotrauka -> JPEG (base64) AI; ne nuotrauka – ValueError. Nuotraukos nesaugomos."""
    from PIL import Image, ImageOps
    try:
        with Image.open(io.BytesIO(data)) as im:
            im = ImageOps.exif_transpose(im).convert("RGB")
            im.thumbnail((STATS_SIDE, STATS_SIDE))
            buf = io.BytesIO()
            im.save(buf, "JPEG", quality=88)
    except (OSError, ValueError, Image.DecompressionBombError):
        raise ValueError("Įkelkite statistikos ekrano nuotrauką (PNG ar JPG)")
    return base64.b64encode(buf.getvalue()).decode()


def read_stats(client, images, analysis, language="Lithuanian"):
    """Statistikos nuotraukos (base64 JPEG) + video analizė -> tikri rezultatai ir kur žiūrovai nustojo žiūrėti."""
    duration = float(analysis.get("duration") or 0)
    content = [{"type": "text", "text": json.dumps({
        "duration_s": duration,
        "transcript": (analysis.get("transcript") or [])[:200],
        "structure": [{k: s.get(k) for k in ("from", "to", "part", "what")} for s in analysis.get("structure") or []],
    }, ensure_ascii=False)}]
    content += [{"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + b, "detail": "high"}}
                for b in images[:STATS_MAX_IMAGES]]
    last = None
    for m in MODELS:
        try:
            r = client.chat.completions.create(
                model=m, temperature=0, response_format={"type": "json_object"},
                messages=[{"role": "system", "content": STATS_SYSTEM.format(language=language)},
                          {"role": "user", "content": content}])
            return clean_stats(json.loads(r.choices[0].message.content), duration)
        except Exception as e:
            last = e
    raise RuntimeError(f"Dirbtinis intelektas neatsakė: {last}")
