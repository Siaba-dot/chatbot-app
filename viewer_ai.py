"""🧠 DI žiūrovas: kaip įrašą pamatytų pirmą kartą jį scrollinantis žiūrovas.

Vertinama iš TIKRŲ duomenų: kalbos žodžių su laikais (kūrimo planas), kadrų analizės (viewer_scan: vaizdo pokytis,
tekstai, kontrastas), tylos intervalų ir nustatymų (kabliukas, CTA, titrai). Kiekvienas kriterijus – balas 1–5,
paaiškinimas ir laiko žymos. Tai DI / taisyklių vertinimas, NE auditorijos statistika: jokių peržiūrų, išlaikymo
procentų ar populiarumo prognozių čia nėra ir negali būti.

Pasirinktinai (Premium, esamas OpenAI raktas) – gilesnė analizė: modelis perskaito transkripciją ir šiuos
matavimus ir prideda iki 6 rekomendacijų. Jo atsakymas tikrinamas: laikai – tik video ribose, skaičiai apie
auditoriją atmetami.

Sluoksnis 1: naudoja video_editor, viewer_scan. Be žiniatinklio karkasų.
"""
import json
import re
from collections import Counter

import video_editor
from viewer_scan import fmt_t

CRITERIA = [
    ("first_second", "Pirmosios sekundės patrauklumas"),
    ("first_3s", "Pirmųjų 3 sekundžių informatyvumas"),
    ("topic", "Temos aiškumas"),
    ("readability", "Vizualinis įskaitomumas"),
    ("speech", "Kalbos aiškumas"),
    ("pace", "Montažo tempas"),
    ("overload", "Informacijos perteklius"),
    ("repeats", "Pasikartojimai"),
    ("drops", "Galimos dėmesio praradimo vietos"),
    ("ending", "Pabaigos stiprumas"),
    ("cta", "CTA aiškumas"),
    ("no_sound", "Suprantamumas be garso"),
]
STOP = set("ir bet o kad tai tas ta jis ji jie jos mes jūs aš tu su be per nuo iki prie į iš ant po už apie kaip "
           "kur kai kas ar nes jau dar tik net gal labai yra buvo bus būti tada todėl taip ne čia ten šitas šita "
           "mano tavo savo jūsų mūsų kuris kuri kurie kurios vienas viena du dvi trys mūsų jeigu jei nors".split())
FILLERS = {"ee", "eee", "mm", "nu", "žodžiu", "tipo", "kaip ir", "va", "aa", "ehh", "nu va"}
CTA_WORDS = ("sek", "prenumer", "parašyk", "parašykite", "komentar", "išsaugok", "išsaugokite", "spausk",
             "spauskite", "nuorod", "užsisak", "registruok", "pasidalink", "dalinkis", "rašyk", "follow", "link")
AI_MODELS = ("gpt-4.1-mini", "gpt-4o-mini")


def _clean(w):
    return re.sub(r"[^\wąčęėįšųūž]", "", video_editor.plain(w).lower())


def _score(x):
    return max(1, min(5, int(round(x))))


def _crit(cid, score, detail, times=(), tip=""):
    title = dict(CRITERIA)[cid]
    return {"id": cid, "title": title, "score": _score(score), "detail": detail,
            "times": [[round(a, 1), round(b, 1)] for a, b in times], "tip": tip}


def cuts(samples, thr=28.0):
    """Kirpimai / ryškūs vaizdo pokyčiai (laikai) iš kadrų skirtumo."""
    return [s["t"] for s in samples[1:] if s["motion"] >= thr]


def repeats(words, n=3, min_gap=3.0):
    """Pasikartojančios frazės (≥ n žodžių, ne vien jungtukai) – [(nuo, iki, frazė)] pakartojimo vieta.
    Frazė pratęsiama tol, kol žodžiai sutampa (randama visa pakartota mintis, ne tik 3 žodžiai)."""
    toks = [(_clean(w), a, b) for w, a, b in words]
    toks = [t for t in toks if t[0]]
    first, out, i = {}, [], 0
    while i <= len(toks) - n:
        gram = tuple(t[0] for t in toks[i:i + n])
        j = first.get(gram)
        meaningful = sum(1 for g in gram if g not in STOP and len(g) > 2) >= 2
        if j is not None and meaningful and toks[i][1] - toks[j][1] >= min_gap and j + n <= i:
            k = n
            while i + k < len(toks) and j + k < i and toks[i + k][0] == toks[j + k][0]:
                k += 1
            out.append((toks[i][1], toks[i + k - 1][2], " ".join(t[0] for t in toks[i:i + k])))
            i += k
            continue
        first.setdefault(gram, i)
        i += 1
    return out


def keywords(words, k=3):
    c = Counter(g for g in (_clean(w) for w, _, _ in words) if len(g) > 4 and g not in STOP)
    return [w for w, n in c.most_common(k) if n >= 2]


def gaps(words, duration, min_gap=1.2):
    """Tylos tarp žodžių (ir pradžioje / pabaigoje)."""
    out, prev = [], 0.0
    for _, a, b in words:
        if a - prev >= min_gap:
            out.append((prev, a))
        prev = max(prev, b)
    if duration - prev >= min_gap:
        out.append((prev, duration))
    return out


def analyse(words, duration, samples, settings, frame_issues=()):
    """12 kriterijų vertinimas ir rekomendacijos su laiko žymomis. words – galutiniu laiku."""
    s = settings or {}
    words = [(w, float(a), float(b)) for w, a, b in words or []]
    hook = str(s.get("hook") or "").strip()
    cta = str(s.get("cta") or "").strip()
    subs = bool(s.get("subtitles", True)) and bool(words)
    ct = cuts(samples)
    first_word = words[0][1] if words else None
    early_motion = any(c <= 1.0 for c in ct) or any(x["motion"] > 12 for x in samples[:3])
    crit = []

    # 1. pirmoji sekundė
    sc = 1 + (2 if hook else 0) + (1.5 if first_word is not None and first_word <= 0.6 else 0) + (1 if early_motion else 0)
    det = ("Pirmą sekundę yra kabliukas ir prasideda kalba." if sc >= 4 else
           "Pirmą sekundę nieko neįvyksta: nėra teksto, kalba prasideda vėliau." if sc <= 2 else
           "Pradžia vidutinė – trūksta teksto ar veiksmo pirmą sekundę.")
    crit.append(_crit("first_second", sc, det, [(0, 1)] if sc < 4 else [],
                      "Pradėkite nuo esminio sakinio ar kabliuko ekrane." if sc < 4 else ""))

    # 2. pirmosios 3 s
    kw = keywords(words)
    early = [w for w, a, _ in words if a < 3.0]
    has_kw = any(_clean(w) in kw for w in early)
    sc = 1 + min(2, len(early) / 4) + (1 if has_kw else 0) + (1 if hook else 0)
    late = first_word is not None and first_word > 1.5
    crit.append(_crit("first_3s", sc - (1 if late else 0),
                      (f"Per 3 s pasakyta {len(early)} žodž." + (" Pagrindinė tema paminėta." if has_kw else
                                                                 " Pagrindinė tema dar nepaminėta.")),
                      [(0, 3)] if sc < 4 or late else [],
                      "Per ilgai pereinama prie pagrindinės minties – pradėkite nuo jos." if not has_kw else ""))

    # 3. tema
    first_kw = next((a for w, a, _ in words if _clean(w) in kw), None)
    sc = 1 + (2 if kw else 0) + (2 if first_kw is not None and first_kw <= 5 else 1 if first_kw is not None else 0)
    crit.append(_crit("topic", sc, ("Dažniausiai kartojami žodžiai: " + ", ".join(kw) + ".") if kw else
                      "Nėra aiškios, pasikartojančios temos žodžių.",
                      [(first_kw, first_kw + 1)] if first_kw and first_kw > 5 else [],
                      "Tema paminima tik " + fmt_t(first_kw) + " – paminėkite ją pradžioje." if first_kw and first_kw > 5
                      else ""))

    # 4. įskaitomumas
    vis = [i for i in frame_issues if i["kind"] in ("contrast", "text_small", "subs_ui", "text_edge")]
    reds = sum(1 for i in vis if i["level"] == "red")
    crit.append(_crit("readability", 5 - min(4, reds * 1.5 + (len(vis) - reds) * 0.5),
                      "Tekstas ir titrai įskaitomi." if not vis else f"Rasta įskaitomumo problemų: {len(vis)}.",
                      [(i["t0"], max(i["t1"], i["t0"] + 0.5)) for i in vis[:6]],
                      "Žr. žiūrovo režimo problemas – jas galima pataisyti." if vis else ""))

    # 5. kalba
    speech_s = sum(b - a for _, a, b in words)
    wpm = 60 * len(words) / max(1.0, (words[-1][2] - words[0][1])) if len(words) > 1 else 0
    fill = [(a, b) for w, a, b in words if _clean(w) in FILLERS]
    if not words:
        crit.append(_crit("speech", 3, "Kalbos neaptikta – vertinamas tik vaizdas."))
    else:
        sc = 5 - (1.5 if wpm > 200 else 1 if wpm < 110 else 0) - min(2, len(fill) / 3)
        crit.append(_crit("speech", sc, f"Kalbos tempas ~{wpm:.0f} žodž./min." +
                          (f" Žodžių-parazitų: {len(fill)}." if fill else ""), fill[:5],
                          "Per greita kalba – sulėtinkite arba sutrumpinkite tekstą." if wpm > 200 else
                          "Lėta kalba – pašalinkite pauzes (Tempas → Tylos šalinimas)." if wpm < 110 else ""))

    # 6. tempas
    marks = sorted(set([0.0] + ct + [duration]))
    long_shots = [(a, b) for a, b in zip(marks, marks[1:]) if b - a > 6.0]
    avg = duration / max(1, len(marks) - 1)
    sc = 5 - min(3, len(long_shots)) - (1 if avg > 8 else 0)
    crit.append(_crit("pace", sc, f"Vidutiniškai {avg:.1f} s be ryškaus vaizdo pokyčio.".replace(".", ",", 1),
                      long_shots[:5], "Ilgose vietose pridėkite intarpą, priartinimą ar tekstą." if long_shots else ""))

    # 7. perteklius
    dense = _dense(words)
    crit.append(_crit("overload", 5 - min(3, len(dense)), "Informacijos kiekis tolygus." if not dense else
                      "Kai kur per daug žodžių per sekundę.", dense[:5],
                      "Tankias vietas sutrumpinkite arba išskaidykite." if dense else ""))

    # 8. pasikartojimai
    rep = repeats(words)
    crit.append(_crit("repeats", 5 - min(3, len(rep)), "Pasikartojimų nerasta." if not rep else
                      "Kartojama jau išsakyta mintis: „" + rep[0][2] + "“.", [(a, b) for a, b, _ in rep[:5]],
                      "Iškirpkite pasikartojančias vietas." if rep else ""))

    # 9. dėmesio praradimas
    still = _still(samples)
    silent = [g for g in gaps(words, duration) if words and g[0] > 0.5 and g[1] < duration - 0.5]
    drops = sorted(set(still + silent + long_shots))
    crit.append(_crit("drops", 5 - min(4, len(drops)), "Ilgų „tuščių“ vietų nėra." if not drops else
                      f"Galimos dėmesio praradimo vietos: {len(drops)}.", drops[:8],
                      "Šiose vietose nieko nesikeičia – sutrumpinkite arba paryškinkite." if drops else ""))

    # 10. pabaiga
    tail = [w for w, a, _ in words if a > duration - 3]
    ends_sentence = bool(words) and bool(re.search(r"[.!?…]$", video_editor.plain(words[-1][0]).strip()))
    end_silence = duration - (words[-1][2] if words else duration)
    sc = 2 + (1.5 if cta else 0) + (1 if ends_sentence else 0) + (0.5 if tail else 0) - (1.5 if end_silence > 2 else 0)
    crit.append(_crit("ending", sc, ("Pabaigoje yra kvietimas veikti." if cta else "Pabaigoje nėra kvietimo veikti.") +
                      (f" Po paskutinio žodžio – {end_silence:.1f} s tylos.".replace(".", ",", 1)
                       if end_silence > 2 else ""),
                      [(max(0, duration - 3), duration)] if sc < 4 else [],
                      "Užbaikite aiškia išvada ir CTA." if sc < 4 else ""))

    # 11. CTA
    spoken_cta = any(_clean(w).startswith(CTA_WORDS) for w, a, _ in words if a > duration * 0.7)
    sc = 1 + (2.5 if cta else 0) + (1.5 if spoken_cta else 0) - (1 if cta and len(cta.split()) > 6 else 0)
    crit.append(_crit("cta", sc, "Kvietimas veikti aiškus." if sc >= 4 else
                      "Kvietimas veikti neaiškus arba jo nėra.", [(max(0, duration - 2.5), duration)] if sc < 4 else [],
                      "Pasakykite ir parašykite vieną konkretų veiksmą." if sc < 4 else ""))

    # 12. be garso
    sc = 1 + (2.5 if subs else 0) + (1 if hook else 0) + (0.5 if cta else 0) if words else (4 if hook else 3)
    crit.append(_crit("no_sound", sc, ("Titrai įjungti – suprasite ir be garso." if subs else
                                       "Kalba be titrų – be garso žiūrintys nesupras.") if words else
                      "Kalbos nėra – suprantamumas priklauso nuo vaizdo ir teksto.", [] if subs or not words else
                      [(words[0][1], words[-1][2])], "Įjunkite titrus." if words and not subs else ""))

    recs = recommendations(crit, frame_issues)
    return {"criteria": crit, "recommendations": recs, "attention": [[round(a, 1), round(b, 1)] for a, b in drops],
            "overall": round(sum(c["score"] for c in crit) / len(crit), 1), "keywords": kw,
            "source": "local", "note": "DI vertinimas pagal video turinį – ne reali auditorijos statistika."}


def _dense(words, win=3.0, wps=4.2):
    out = []
    for i, (_, a, _) in enumerate(words):
        n = sum(1 for _, x, _ in words[i:i + 30] if x < a + win)
        if n / win > wps and (not out or a > out[-1][1]):
            out.append((a, a + win))
    return out


def _still(samples, need=5.0):
    """Vietos, kur ilgiau nei need s vaizdas beveik nesikeičia."""
    out, start = [], None
    for x in samples:
        if x["motion"] < 2.5:
            start = x["t"] if start is None else start
        else:
            if start is not None and x["t"] - start >= need:
                out.append((start, x["t"]))
            start = None
    if start is not None and samples and samples[-1]["t"] - start >= need:
        out.append((start, samples[-1]["t"]))
    return out


def recommendations(criteria, frame_issues=()):
    """Rekomendacijos su laiko žymomis (laiko tvarka)."""
    out = []
    for c in criteria:
        if c["score"] >= 4 or not c["tip"]:
            continue
        a, b = c["times"][0] if c["times"] else (None, None)
        out.append({"t0": a, "t1": b, "text": c["tip"], "criterion": c["id"]})
    for i in list(frame_issues)[:8]:
        out.append({"t0": i["t0"], "t1": i["t1"], "text": i["detail"], "criterion": "viewer"})
    return sorted(out, key=lambda r: (r["t0"] is None, r["t0"] or 0))


_NUMERIC_CLAIMS = re.compile(r"(\d+\s*%|peržiūr|išlaik|virusin|milijon|tūkstan)", re.I)


def deep(client, words, duration, local):
    """Gilesnė DI analizė: iki 6 papildomų rekomendacijų. Patikrinama: laikai video ribose, be auditorijos skaičių."""
    lines = " ".join(f"[{a:.1f}] {video_editor.plain(w)}" for w, a, _ in list(words)[:900])
    system = ("You review a vertical short video as a first-time viewer scrolling a feed. Use ONLY the transcript "
              "with timestamps and the measurements given. Never invent views, retention percentages or virality "
              "predictions. Reply in Lithuanian with correct diacritics. Return JSON: {\"items\": [{\"t0\": seconds, "
              "\"t1\": seconds, \"text\": \"concrete recommendation (max 140 chars)\"}]} with at most 6 items.")
    user = json.dumps({"duration": duration, "transcript": lines,
                       "measurements": [{k: c[k] for k in ("title", "score", "detail")} for c in local["criteria"]]},
                      ensure_ascii=False)
    last = None
    for m in AI_MODELS:
        try:
            r = client.chat.completions.create(model=m, temperature=0.2, response_format={"type": "json_object"},
                                               messages=[{"role": "system", "content": system},
                                                         {"role": "user", "content": user}])
            raw = json.loads(r.choices[0].message.content).get("items") or []
            usage = getattr(r, "usage", None)
            tokens = (getattr(usage, "prompt_tokens", 0) or 0, getattr(usage, "completion_tokens", 0) or 0)
            return validate_deep(raw, duration), tokens
        except Exception as e:  # modelis nepasiekiamas ar blogas JSON – bandom kitą
            last = e
    raise RuntimeError(f"DI neatsakė: {last}")


def validate_deep(raw, duration):
    out = []
    for it in raw if isinstance(raw, list) else []:
        try:
            a = float(it.get("t0"))
            b = float(it.get("t1", a))
            text = " ".join(str(it.get("text") or "").split())[:160]
        except (TypeError, ValueError, AttributeError):
            continue
        if not text or not (0 <= a <= duration) or _NUMERIC_CLAIMS.search(text):
            continue
        out.append({"t0": round(a, 1), "t1": round(min(max(a, b), duration), 1), "text": text, "criterion": "ai"})
    return out[:6]
