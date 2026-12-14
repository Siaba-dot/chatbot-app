"""🧩 Semantinė konteksto patikra ilgo video atkarpoms (Ilgas video → keli Reels).

Prieš atkarpą tampant Reels patikrinama, ar ją supras žiūrovas, nematęs viso įrašo:
  start      – mintis pradedama suprantamai (ne nuo „ir“, „bet“, „todėl“, „kaip minėjau“);
  sentence   – sakiniai nenukirsti (pradžia ir pabaiga – sakinio ribose, pabaigoje skyrybos ženklas);
  reference  – įvardžiai („jis“, „ji“, „tai“, „šitas“, „ten“) pirmuose sakiniuose turi į ką rodyti atkarpos viduje;
  topic      – yra pakankamai informacijos temai suprasti (ne per mažai turiningų žodžių);
  meaning    – iškirpimas nepakeičia minties: po atkarpos neina išlyga („bet“, „tačiau“, „išskyrus“, „juokauju“),
               o klausimas pabaigoje turi atsakymą;
  ending     – logiška pabaiga (užbaigtas sakinys, ne „ir…“, ne pusė sąrašo).
Jei trūksta konteksto – pasiūlomos naujos ribos (sakiniais į priekį / atgal, neviršijant ilgio ribos).
Tekstas NEkeičiamas ir faktai nekuriami: tik parenkamos ribos esamuose sakiniuose.

DI režime tas pats kalbos modelio atsakymas (vienas kvietimas, longform.ai_candidates) papildomai grąžina
„context_note“ – jis rodomas kaip paaiškinimas; papildomo mokamo kvietimo nėra.

Sluoksnis 1: grynas tekstas (sakiniai su laikais), be failų ir žiniatinklio karkaso.
"""
import re

WEAK_START = ("ir", "bet", "o", "tai", "nes", "todėl", "taip", "na", "tada", "vadinasi", "be to", "taigi",
              "kaip minėjau", "kaip sakiau", "beje", "tačiau", "dėl to", "o tada")
REFERENCES = ("jis", "ji", "jie", "jos", "jį", "ją", "jo", "jos", "jam", "jai", "jiems", "tai", "šitas", "šita",
              "šitą", "tas", "ta", "tą", "toks", "tokia", "ten", "čia", "šis", "ši", "šį", "šią", "anas", "ana")
QUALIFIERS = ("bet", "tačiau", "išskyrus", "nors", "juokauju", "aišku", "žinoma, ne", "tik", "vis dėlto",
              "kita vertus", "nebent")
CHECKS = {"start": "Mintis pradedama suprantamai", "sentence": "Sakiniai nenukirsti",
          "reference": "Aišku, apie ką kalbama („jis“, „tai“…)", "topic": "Pakanka informacijos temai",
          "meaning": "Iškirpimas nekeičia minties", "ending": "Logiška pabaiga"}
STOP = set("ir bet o kad tai tas ta jis ji jie su be per nuo iki prie į iš ant po už apie kaip kur kai kas ar nes "
           "jau dar tik net gal labai yra buvo bus būti tada todėl taip ne čia ten šitas mano savo jūsų mūsų aš tu".split())


def _words(text):
    return re.findall(r"[\wąčęėįšųūžĄČĘĖĮŠŲŪŽ]+", text.lower())


def _starts_with(text, options):
    t = " ".join(_words(text)[:3])
    return next((o for o in options if t == o or t.startswith(o + " ")), None)


def _ends(text):
    return bool(re.search(r"[.!?…]\s*[\"”“»]?\s*$", text.strip()))


def check(segments, i, j):
    """Patikrina atkarpą (sakinių indeksai i..j). Grąžina {"checks": [...], "need_before", "need_after"}."""
    first, last = segments[i][0], segments[j][0]
    inside = " ".join(s[0] for s in segments[i:j + 1])
    out, before, after = [], 0, 0
    weak = _starts_with(first, WEAK_START)
    out.append({"id": "start", "ok": not weak, "detail": f"Prasideda žodžiu „{weak}“ – reikia ankstesnio sakinio."
                if weak else ""})
    before += 1 if weak else 0
    prev_open = i > 0 and not _ends(segments[i - 1][0])
    cut = prev_open or not _ends(last)
    out.append({"id": "sentence", "ok": not cut, "detail": ("Ankstesnis sakinys nebaigtas – pradžia nukirsta."
                                                             if prev_open else "Paskutinis sakinys nebaigtas.")
                if cut else ""})
    before += 1 if prev_open else 0
    after += 0 if _ends(last) else 1
    ref = _orphan_reference(segments[i:j + 1])
    out.append({"id": "reference", "ok": not ref, "detail": f"„{ref}“ pradžioje – neaišku, apie ką kalbama." if ref
                else ""})
    before += 1 if ref else 0
    content = [w for w in _words(inside) if w not in STOP and len(w) > 3]
    thin = len(content) < 12
    out.append({"id": "topic", "ok": not thin, "detail": "Per mažai informacijos – tema neaiški." if thin else ""})
    nxt = segments[j + 1][0] if j + 1 < len(segments) else ""
    qual = _starts_with(nxt, QUALIFIERS) if nxt else None
    question = last.strip().endswith("?")
    changed = bool(qual) or question
    out.append({"id": "meaning", "ok": not changed,
                "detail": (f"Po atkarpos eina išlyga („{qual}…“) – be jos mintis gali būti suprasta kitaip."
                           if qual else "Baigiasi klausimu – atsakymas lieka už atkarpos.") if changed else ""})
    after += 1 if changed else 0
    dangling = _starts_with(" ".join(_words(last)[-1:]), ("ir", "bet", "o", "kad", "nes")) is not None
    end_ok = _ends(last) and not dangling and not question
    out.append({"id": "ending", "ok": end_ok, "detail": "" if end_ok else "Pabaiga be užbaigtos minties."})
    for c in out:
        c["title"] = CHECKS[c["id"]]
    return {"checks": out, "need_before": before, "need_after": after}


def _orphan_reference(segs):
    """Įvardis pirmame sakinyje, kuris rodo į tai, kas pasakyta prieš atkarpą (nėra daiktavardžio prieš jį)."""
    words = _words(segs[0][0])
    for k, w in enumerate(words[:4]):
        if w in REFERENCES and w not in ("čia", "tai") or (w == "tai" and k == 0):
            nouns = [x for x in words[:k] if len(x) > 4 and x not in STOP]
            if not nouns:
                return w
    return None


def improve(segments, i, j, lo, hi, max_steps=3):
    """Pasiūlo geresnes ribas: plečia atgal (kontekstas) ir pirmyn (išlyga, atsakymas, sakinio pabaiga).
    Grąžina (i, j) arba None, jei patobulinti nepavyksta neviršijant hi."""
    best = (i, j, _bad(segments, i, j))
    a, b = i, j
    for _ in range(max_steps):
        r = check(segments, a, b)
        if not r["need_before"] and not r["need_after"]:
            break
        na = a - 1 if r["need_before"] and a > 0 else a
        nb = b + 1 if r["need_after"] and b + 1 < len(segments) else b
        if (na, nb) == (a, b) or segments[nb][2] - segments[na][1] > hi:
            # per ilga – bandome tik vieną kryptį
            if r["need_before"] and a > 0 and segments[b][2] - segments[a - 1][1] <= hi:
                na, nb = a - 1, b
            elif r["need_after"] and b + 1 < len(segments) and segments[b + 1][2] - segments[a][1] <= hi:
                na, nb = a, b + 1
            else:
                break
        a, b = na, nb
        bad = _bad(segments, a, b)
        if bad < best[2]:
            best = (a, b, bad)
    if (best[0], best[1]) == (i, j) or segments[best[1]][2] - segments[best[0]][1] < lo:
        return None
    return best[0], best[1]


def _bad(segments, i, j):
    return sum(1 for c in check(segments, i, j)["checks"] if not c["ok"])


def explain(segments, i, j, base_reason="", ai_note=""):
    """Kodėl ši ištrauka: trumpas paaiškinimas iš patikros (ir DI pastabos, jei buvo)."""
    r = check(segments, i, j)
    ok = [c["title"].lower() for c in r["checks"] if c["ok"]]
    parts = [base_reason.strip()] if base_reason.strip() else []
    if ai_note:
        parts.append(ai_note.strip())
    if ok:
        parts.append("Patikrinta: " + ", ".join(ok[:4]) + ".")
    return " ".join(parts)[:400]


def annotate(cand, segments, lo, hi):
    """Prideda kandidatui patikrą, pasiūlymą ir paaiškinimą. Kandidato ribos nekeičiamos (keičia naudotoja)."""
    i, j = cand["seg"]
    r = check(segments, i, j)
    cand["context"] = {"checks": r["checks"], "ok": all(c["ok"] for c in r["checks"])}
    sug = improve(segments, i, j, lo, hi)
    if sug:
        a, b = sug
        cand["context"]["suggestion"] = {"seg": [a, b], "start": round(segments[a][1], 2),
                                         "end": round(segments[b][2], 2),
                                         "fixes": _bad(segments, i, j) - _bad(segments, a, b),
                                         "text_before": " ".join(s[0] for s in segments[a:i])[:240],
                                         "text_after": " ".join(s[0] for s in segments[j + 1:b + 1])[:240]}
    cand["why"] = explain(segments, i, j, cand.get("reason", ""), cand.get("context_note", ""))
    return cand
