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
