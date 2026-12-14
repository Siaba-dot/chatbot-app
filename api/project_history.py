"""🛟 Projekto versijų istorija ir atkūrimo taškai.

Versija – project.json redaguojamų laukų kopija (nustatymai, klipai, pataisyti titrai, intarpai, viršelis,
pavadinimas). Dideli failai (klipai, video) nekopijuojami – jie lieka projekto aplanke, o versija į juos rodo.

Kada sukuriama versija:
  - automatiškai: projekto pakeitimas, jei paskutinė automatinė versija senesnė nei AUTO_EVERY s ir montažas
    tikrai pasikeitė (ne kiekvienas paspaudimas);
  - atkūrimo taškas po / prieš svarbią operaciją (automatinis taisymas, žiūrovo režimo pataisymai, atkūrimas,
    galutinis video) – reason;
  - rankiniu būdu („Išsaugoti versiją“).
Saugoma REELS_DATA_DIR/projects/<naudotojas>/<projektas>/history/<laikas>_<id>.json. Laikoma KEEP_AUTO automatinių
ir KEEP_MANUAL svarbių versijų (seniausios trinamos).

Sluoksnis 4 (sąsaja): tik failų operacijos, be žiniatinklio karkaso; adresai – api/history_routes.py.
"""
import hashlib
import json
import os
import re
import time
import uuid

FIELDS = ("title", "settings", "clips", "line_texts", "keep_texts", "broll", "cover")
AUTO_EVERY = float(os.environ.get("REELS_AUTOSAVE_SEC", "180"))
KEEP_AUTO, KEEP_MANUAL = 20, 30
REASONS = {"auto": "Automatinis išsaugojimas", "manual": "Išsaugota ranka", "final": "Sukurtas video",
           "before_restore": "Prieš atkūrimą", "before_autofix": "Prieš automatinį taisymą",
           "before_viewer_fix": "Prieš žiūrovo režimo pataisymus", "after_autofix": "Po automatinio taisymo",
           "before_auto_edit": "Prieš automatinį montažą"}


def _dir(pdir):
    return os.path.join(pdir, "history")


def signature(proj):
    """Kas lemia montažą – jei nepasikeitė, nauja automatinė versija nekuriama."""
    return hashlib.sha1(json.dumps([proj.get(k) for k in FIELDS], sort_keys=True, default=str)
                        .encode()).hexdigest()[:16]


def list_versions(pdir):
    d = _dir(pdir)
    out = []
    for name in sorted(os.listdir(d) if os.path.isdir(d) else [], reverse=True):
        m = re.fullmatch(r"(\d+)_([a-f0-9]{10})\.json", name)
        if not m:
            continue
        try:
            with open(os.path.join(d, name), encoding="utf-8") as f:
                meta = json.load(f)["meta"]
        except (OSError, ValueError, KeyError):
            continue
        out.append(meta)
    return sorted(out, key=lambda m: -m["at"])


def snapshot(pdir, proj, reason="manual", label=""):
    """Sukuria versiją. Grąžina jos aprašą (be turinio)."""
    d = _dir(pdir)
    os.makedirs(d, exist_ok=True)
    vid = uuid.uuid4().hex[:10]
    now = time.time()
    meta = {"id": vid, "at": now, "reason": reason if reason in REASONS else "manual",
            "label": (label or REASONS.get(reason, REASONS["manual"]))[:80], "sig": signature(proj),
            "clips": len(proj.get("clips") or []), "has_video": bool((proj.get("outputs") or {}).get("final"))}
    data = {"meta": meta, "fields": {k: proj[k] for k in FIELDS if k in proj}}
    tmp = os.path.join(d, f".{vid}.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(tmp, os.path.join(d, f"{int(now * 1e6):017d}_{vid}.json"))
    _prune(d)
    return meta


def _prune(d):
    metas = list_versions(os.path.dirname(d))
    autos = [m for m in metas if m["reason"] == "auto"]
    others = [m for m in metas if m["reason"] != "auto"]
    for m in autos[KEEP_AUTO:] + others[KEEP_MANUAL:]:
        for name in os.listdir(d):
            if name.endswith(f"_{m['id']}.json"):
                try:
                    os.unlink(os.path.join(d, name))
                except OSError:
                    pass


def autosave(pdir, proj):
    """Kviečiama įrašant projektą: automatinė versija ne dažniau nei AUTO_EVERY s ir tik kai montažas pasikeitė."""
    try:
        metas = list_versions(pdir)
        last = metas[0] if metas else None
        if last and last["sig"] == signature(proj):
            return None
        last_auto = next((m for m in metas if m["reason"] == "auto"), None)
        if last_auto and time.time() - last_auto["at"] < AUTO_EVERY:
            return None
        if not proj.get("clips"):
            return None
        return snapshot(pdir, proj, "auto")
    except OSError:  # versija – pagalbinė; projekto įrašymo ji niekada nesustabdo
        return None


def load(pdir, vid):
    if not re.fullmatch(r"[a-f0-9]{10}", vid or ""):
        return None
    d = _dir(pdir)
    for name in os.listdir(d) if os.path.isdir(d) else []:
        if name.endswith(f"_{vid}.json"):
            with open(os.path.join(d, name), encoding="utf-8") as f:
                return json.load(f)
    return None


def apply(proj, version):
    """Atkuria versijos laukus į projektą. Klipai, kurių failų nebėra, praleidžiami. Grąžina pastabų sąrašą."""
    f = version["fields"]
    before = _prep_key(proj)
    notes = []
    clips = []
    for c in f.get("clips") or []:
        if c.get("path") and not os.path.exists(c["path"]):
            notes.append(f"„{c.get('name', 'klipas')}“ failo nebėra – praleistas")
            continue
        clips.append(c)
    for k in FIELDS:
        if k == "clips":
            proj["clips"] = clips
        elif k in f:
            proj[k] = f[k]
        elif k not in ("title", "settings"):  # versijoje lauko nebuvo – jo nebuvo ir projekte
            proj.pop(k, None)
    if _prep_key(proj) != before:  # medžiaga keičiasi – bus paruošta iš naujo (pataisyti titrai išlieka)
        proj["prepared"], proj["words"], proj["lines"] = False, None, None
        if f.get("line_texts"):
            proj["keep_texts"], proj["line_texts"] = f["line_texts"], None
    proj.pop("plan_cache", None)
    return notes


# Tie patys laukai kaip server.PREP_KEYS + TEXT_KEYS: jei nesikeičia – paruošta medžiaga (ir apmokėtas kalbos
# atpažinimas) lieka galioti, atkūrimas nieko nekainuoja.
PREP_SETTINGS = ("format", "fit", "transition", "remove_silence", "subtitles", "subtitle_language", "subtitle_text")


def _prep_key(proj):
    s = proj.get("settings") or {}
    return json.dumps([proj.get("clips"), [s.get(k) for k in PREP_SETTINGS]], sort_keys=True, default=str)
