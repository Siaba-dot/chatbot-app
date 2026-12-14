"""💶 Išlaidų žurnalas: kiekviena mokama operacija vieną kartą, su projektu ir mėnesiu.

charge() – vienintelis būdas nurašyti minutes / analizes naujiems ir pertvarkytiems keliams:
  - idempotentiškas pagal raktą (operacija + turinio maiša): tas pats darbas pakartotas po klaidos ar serverio
    perkrovimo NEnurašo dar kartą;
  - įrašo naudotojui rodomus vienetus (minutės, analizės) ir vidinę API kainą (tik administratoriui).
Žurnalas: REELS_DATA_DIR/spend/<naudotojas>.jsonl (viena eilutė – viena operacija, tik pridedama).

Sluoksnis 4: naudoja accounts (minučių apskaita).
"""
import json
import os
import re
import threading
import time

import accounts

_lock = threading.Lock()
OPS = {"transcribe": "Kalbos atpažinimas (titrai)", "longform": "Ilgo video kalbos atpažinimas",
       "longform_ai": "DI atkarpų parinkimas", "viewer_deep": "DI žiūrovas (gilesnė analizė)"}


def _dir():
    return os.path.join(accounts.DATA_DIR, "spend")


def _path(username):
    return os.path.join(_dir(), re.sub(r"[^\w.@-]", "_", username) + ".jsonl")


def entries(username):
    try:
        with open(_path(username), encoding="utf-8") as f:
            return [json.loads(x) for x in f if x.strip()]
    except (OSError, ValueError):
        return []


def charged(username, key):
    return any(e.get("key") == key for e in entries(username))


def charge(username, pid, op, key, minutes=0.0, analyses=0, api_usd=0.0, note=""):
    """Nurašo vieną kartą. Grąžina True – nurašyta dabar, False – jau buvo nurašyta anksčiau (kartojimas)."""
    with _lock:
        if charged(username, key):
            return False
        e = {"at": time.time(), "month": time.strftime("%Y-%m"), "project": pid, "op": op, "key": key,
             "minutes": round(float(minutes or 0), 3), "analyses": int(analyses or 0),
             "api_usd": round(float(api_usd or 0), 5), "note": note[:120]}
        os.makedirs(_dir(), exist_ok=True)
        with open(_path(username), "a", encoding="utf-8") as f:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
    if minutes:
        accounts.add_minutes_for(username, minutes)
    if analyses:
        accounts.add_usage(username, "analyses", analyses)
    return True


def project_spent(username, pid):
    return round(sum(e["minutes"] for e in entries(username) if e.get("project") == pid), 2)


def history(username, titles=None):
    """Naudotojui: pagal mėnesius ir projektus (be vidinės API kainos)."""
    months = {}
    for e in entries(username):
        m = months.setdefault(e["month"], {"month": e["month"], "minutes": 0.0, "analyses": 0, "projects": {}})
        m["minutes"] = round(m["minutes"] + e["minutes"], 2)
        m["analyses"] += e["analyses"]
        p = m["projects"].setdefault(e["project"], {"id": e["project"], "title": (titles or {}).get(e["project"], ""),
                                                    "minutes": 0.0, "analyses": 0, "ops": []})
        p["minutes"] = round(p["minutes"] + e["minutes"], 2)
        p["analyses"] += e["analyses"]
        p["ops"].append({"at": e["at"], "op": OPS.get(e["op"], e["op"]), "minutes": e["minutes"],
                         "analyses": e["analyses"]})
    out = sorted(months.values(), key=lambda m: m["month"], reverse=True)
    for m in out:
        m["projects"] = sorted(m["projects"].values(), key=lambda p: -p["minutes"])
    return out


def admin_summary():
    """Administratoriui: faktinė (apskaičiuota pagal vieneto kainas) API kaina pagal mėnesius ir vartotojus."""
    months = {}
    d = _dir()
    for name in os.listdir(d) if os.path.isdir(d) else []:
        if not name.endswith(".jsonl"):
            continue
        user = name[:-6]
        for e in entries(user):
            m = months.setdefault(e["month"], {"month": e["month"], "api_usd": 0.0, "minutes": 0.0, "ops": 0,
                                                "users": {}})
            m["api_usd"] = round(m["api_usd"] + e["api_usd"], 4)
            m["minutes"] = round(m["minutes"] + e["minutes"], 2)
            m["ops"] += 1
            m["users"][user] = round(m["users"].get(user, 0.0) + e["api_usd"], 4)
    return sorted(months.values(), key=lambda m: m["month"], reverse=True)


def prep_key(proj, vo_key, extra=""):
    """Kalbos atpažinimo raktas: tie patys klipai, kirpimai ir kalbos nustatymai = tas pats darbas."""
    import hashlib
    s = proj.get("settings") or {}
    sig = json.dumps([[(c.get("id"), c.get("trim"), c.get("sound"), c.get("muted")) for c in proj.get("clips", [])],
                      [s.get(k) for k in ("format", "fit", "transition", "remove_silence", "subtitles",
                                          "subtitle_language", "subtitle_text")], vo_key, extra],
                     sort_keys=True, default=str)
    return "transcribe:" + hashlib.sha1(sig.encode()).hexdigest()[:20]


def charge_transcription(username, pid, proj, vo_key, seconds, explicit_job=""):
    """Titrų kalbos atpažinimas. explicit_job – naudotoja pati paprašė „Atpažinti iš naujo“ (tada nurašoma)."""
    minutes = float(seconds) / 60
    return charge(username, pid, "transcribe", prep_key(proj, vo_key, explicit_job), minutes=minutes,
                  api_usd=minutes * 0.006 + 0.0005)


def over_budget(username, proj):
    """Ar kalbos atpažinimas viršytų projekto išlaidų ribą (minutėmis). Jau paruošta medžiaga – nemokama."""
    cap = (proj.get("budget") or {}).get("max_minutes")
    if cap is None or proj.get("prepared"):
        return False
    need = sum(float(c.get("duration") or 0) for c in proj.get("clips", []) if not c.get("image")) / 60
    return project_spent(username, proj["id"]) + need > float(cap) + 1e-6
