"""🧠 Studijos atmintis: ką studija prisimena apie naudotoją tarp projektų.

Trys dalys (viskas – vienas JSON failas naudotojui, be išorinių paslaugų):
  žodynas    – kalbos atpažinimo pataisymai („sigita“ -> „Sigita“, „čia tgpt“ -> „ChatGPT“). Išmokstama iš to,
               ką naudotoja pati taiso titruose: pataisymas pradedamas taikyti, kai pasikartoja LEARN_AFTER kartų
               (arba iškart, jei įrašytas ranka / patvirtintas). Taikoma naujiems titrams (po atpažinimo) ir
               perduodama Whisper kaip užuomina (vardai, prekių ženklai).
  taisyklės  – trumpi naudotojos nurodymai AI režisieriui („kabliukas – iki 5 žodžių“, „be muzikos“).
  stilius    – išsaugoti stiliaus nustatymai, kuriais pradedamas kiekvienas naujas projektas.

Sluoksnis 1: tik standartinė biblioteka, be žiniatinklio karkasų. Failo vietą parenka kviečiantysis.
"""
import difflib
import json
import os
import re
import threading
import time
import uuid

LEARN_AFTER = 2          # tiek kartų tą patį ištaisius – pataisymas taikomas automatiškai
MAX_TERMS = 200          # žodyno įrašų riba (seniausi nenaudojami išmetami)
MAX_RULES = 20
MAX_RULE_LEN = 200
MAX_PHRASE_WORDS = 4     # pataisymas – trumpa frazė, ne perrašytas sakinys
PROMPT_CHARS = 600       # Whisper užuominos ilgis (modelis naudoja tik ~224 žetonus)

_locks = {}
_locks_guard = threading.Lock()


def _lock(path):
    with _locks_guard:
        return _locks.setdefault(os.path.abspath(path), threading.Lock())


def empty():
    return {"version": 1, "glossary": [], "rules": [], "style": None}


def load(path):
    """Atmintis iš failo; sugadintas ar nesamas failas – tuščia atmintis (studija veikia toliau)."""
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return empty()
    out = empty()
    if isinstance(data, dict):
        out["glossary"] = [g for g in data.get("glossary") or [] if isinstance(g, dict) and g.get("wrong")
                           and g.get("right")][:MAX_TERMS]
        out["rules"] = [r for r in data.get("rules") or [] if isinstance(r, dict) and r.get("text")][:MAX_RULES]
        out["style"] = data.get("style") if isinstance(data.get("style"), dict) else None
    return out


def save(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(tmp, path)


class edit:  # noqa: N801 – naudojama kaip `with studio_memory.edit(path) as mem:`
    """Atminties keitimas be lenktynių: užrakinti, nuskaityti, pakeisti, įrašyti (klaida bloke – neįrašoma)."""

    def __init__(self, path):
        self.path, self.lock = path, _lock(path)

    def __enter__(self):
        self.lock.acquire()
        self.mem = load(self.path)
        return self.mem

    def __exit__(self, exc_type, *_):
        try:
            if exc_type is None:
                save(self.path, self.mem)
        finally:
            self.lock.release()
        return False


# ---------- žodynas ----------
_PUNCT = re.compile(r"^[\W_]+|[\W_]+$")


def norm(token):
    """Žodis palyginimui: be skyrybos kraštuose, mažosiomis."""
    return _PUNCT.sub("", str(token)).lower()


def _tokens(text):
    return [t for t in str(text or "").split() if norm(t)]


def _phrase(tokens):
    return " ".join(_PUNCT.sub("", t) for t in tokens).strip()


def looks_like_fix(wrong, right):
    """Ar pakeitimas panašus į atpažinimo klaidos taisymą (ne į perrašytą mintį)?
    Taisymas: panašiai skamba / rašosi, arba tai vardas, prekės ženklas, skaičius."""
    w, r = wrong.strip(), right.strip()
    if not w or not r or w == r:
        return False
    if len(w.split()) > MAX_PHRASE_WORDS or len(r.split()) > MAX_PHRASE_WORDS:
        return False
    if w.lower() == r.lower():
        return True  # didžioji raidė (vardas, prekės ženklas)
    sim = difflib.SequenceMatcher(None, w.lower().replace(" ", ""), r.lower().replace(" ", "")).ratio()
    special = bool(re.search(r"[A-ZĄČĘĖĮŠŲŪŽ0-9]", r[1:] if len(r) > 1 else "")) or bool(re.search(r"\d", r))
    return sim >= 0.6 or (special and sim >= 0.35)


def diff_fixes(original, edited):
    """Sakinio pataisymai: [(klaidinga frazė, teisinga frazė)] – tik tie, kurie panašūs į atpažinimo klaidas."""
    a, b = _tokens(original), _tokens(edited)
    out = []
    sm = difflib.SequenceMatcher(None, [norm(t) for t in a], [norm(t) for t in b], autojunk=False)
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "replace":
            wrong, right = _phrase(a[i1:i2]), _phrase(b[j1:j2])
            if looks_like_fix(wrong, right):
                out.append((wrong, right))
        elif op == "equal":  # tas pats žodis, pataisyta tik didžioji raidė (vardas, prekės ženklas)
            for k, (x, y) in enumerate(zip(a[i1:i2], b[j1:j2])):
                wx, wy = _PUNCT.sub("", x), _PUNCT.sub("", y)
                j = j1 + k
                sentence_start = j == 0 or re.search(r"[.!?…]$", b[j - 1])
                if wx != wy and not sentence_start and looks_like_fix(wx, wy):
                    out.append((wx, wy))
    return out


def _find(glossary, wrong):
    key = wrong.lower()
    return next((g for g in glossary if g["wrong"].lower() == key), None)


def learn(mem, original_lines, edited_lines, now=None):
    """Išmoksta iš titrų pataisymų (sakinių sąrašai ta pačia tvarka). Grąžina naujai pradėtus taikyti įrašus."""
    now = now or time.time()
    activated = []
    for orig, new in zip(original_lines or [], edited_lines or []):
        if not new or orig == new:
            continue
        for wrong, right in diff_fixes(orig, new):
            back = _find(mem["glossary"], right)
            if back is not None and back["wrong"] == right and back["right"] == wrong:  # atšaukta – pamirštam
                back["count"] = max(0, back.get("count", 0) - 1)
                continue
            g = _find(mem["glossary"], wrong)
            if g is None:
                g = {"id": uuid.uuid4().hex[:10], "wrong": wrong[:60], "right": right[:60], "count": 0,
                     "source": "learned", "on": None, "at": now}
                mem["glossary"].append(g)
            elif g["right"] != right[:60]:  # kitas taisymas – skaičiuojam iš naujo
                g.update(right=right[:60], count=0)
            g["count"] += 1
            g["at"] = now
            if g.get("on") is None and g["count"] >= LEARN_AFTER:
                activated.append(g)
    mem["glossary"] = sorted(mem["glossary"], key=lambda g: -g.get("at", 0))[:MAX_TERMS]
    return activated


def is_active(g):
    """Įrašas taikomas: įjungtas ranka arba (neišjungtas ir) pasikartojo pakankamai kartų."""
    if g.get("on") is not None:
        return bool(g["on"])
    return g.get("source") == "manual" or g.get("count", 0) >= LEARN_AFTER


def add_term(mem, wrong, right, now=None):
    wrong, right = " ".join(str(wrong).split())[:60], " ".join(str(right).split())[:60]
    if not norm(wrong) or not norm(right):
        raise ValueError("Įrašykite, kaip atpažįstama ir kaip turi būti")
    if len(wrong.split()) > MAX_PHRASE_WORDS or len(right.split()) > MAX_PHRASE_WORDS:
        raise ValueError(f"Pataisymas – iki {MAX_PHRASE_WORDS} žodžių")
    g = _find(mem["glossary"], wrong)
    if g is None:
        g = {"id": uuid.uuid4().hex[:10], "wrong": wrong, "count": 0}
        mem["glossary"].insert(0, g)
    g.update(right=right, source="manual", on=True, at=now or time.time())
    mem["glossary"] = mem["glossary"][:MAX_TERMS]
    return g


def apply(words, glossary):
    """Pritaiko aktyvius pataisymus žodžiams [(žodis, nuo, iki)]. Grąžina (nauji žodžiai, pakeitimų skaičius).
    Frazė gali būti kelių žodžių abiejose pusėse – laikas išdalinamas proporcingai; skyryba gale išlaikoma."""
    rules = sorted(((g["wrong"].split(), g["right"].split()) for g in glossary or [] if is_active(g)),
                   key=lambda r: -len(r[0]))
    rules = [([norm(t) for t in w], r) for w, r in rules if w and r]
    words = list(words or [])
    if not rules or not words:
        return words, 0
    keys = [norm(w[0]) for w in words]
    out, i, n = [], 0, 0
    while i < len(words):
        hit = next(((w, r) for w, r in rules if keys[i:i + len(w)] == w), None)
        if hit is None:
            out.append(words[i])
            i += 1
            continue
        w, r = hit
        span = words[i:i + len(w)]
        a, b = float(span[0][1]), float(span[-1][2])
        tail = re.search(r"[\W_]+$", str(span[-1][0]))
        head = re.match(r"^[\W_]+", str(span[0][0]))
        step = (b - a) / len(r)
        for k, tok in enumerate(r):
            text = (head.group(0) if head and k == 0 else "") + tok + (tail.group(0) if tail and k == len(r) - 1 else "")
            out.append((text, round(a + k * step, 3), round(a + (k + 1) * step, 3)))
        i += len(w)
        n += 1
    return out, n


def whisper_prompt(glossary):
    """Užuomina kalbos atpažinimui: teisingai rašomi vardai, prekių ženklai ir terminai."""
    seen, out = set(), []
    for g in glossary or []:
        if not is_active(g):
            continue
        r = g["right"].strip()
        if r.lower() in seen:
            continue
        seen.add(r.lower())
        out.append(r)
    text = ", ".join(out)
    return text[:PROMPT_CHARS].rsplit(",", 1)[0] if len(text) > PROMPT_CHARS else text


# ---------- taisyklės ----------
def add_rule(mem, text, source="manual", now=None):
    text = " ".join(str(text or "").split())[:MAX_RULE_LEN]
    if len(text) < 3:
        raise ValueError("Taisyklė per trumpa")
    if any(r["text"].lower() == text.lower() for r in mem["rules"]):
        raise ValueError("Tokia taisyklė jau yra")
    if len(mem["rules"]) >= MAX_RULES:
        raise ValueError(f"Daugiausia {MAX_RULES} taisyklių – pašalinkite nebereikalingas")
    r = {"id": uuid.uuid4().hex[:10], "text": text, "source": source if source in ("manual", "director") else "manual",
         "at": now or time.time()}
    mem["rules"].append(r)
    return r


def rules_prompt(mem):
    """Taisyklės AI nurodymams (anglų kalbos sistemos žinutėje – tekstas lietuviškas, kaip įrašė naudotoja)."""
    rules = [r["text"] for r in (mem or {}).get("rules") or []]
    if not rules:
        return ""
    return ("\nSTANDING USER PREFERENCES (remembered across projects; follow them unless the current request "
            "explicitly says otherwise):\n" + "\n".join(f"- {t}" for t in rules))


# ---------- stilius ----------
def pick_style(settings, keys):
    """Stiliaus nustatymai išsaugojimui (tik leidžiami raktai, be projekto turinio)."""
    return {k: settings[k] for k in keys if k in (settings or {})}


def with_style(settings, style, keys):
    """Naujo projekto nustatymai: išsaugotas stilius, ant jo – aiškiai paduoti nustatymai."""
    base = {k: v for k, v in (style or {}).items() if k in keys}
    return dict(base, **(settings or {}))
