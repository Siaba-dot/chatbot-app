"""🛟 Darbų būsena diske: serveriui persikrovus nebaigti darbai neprapuola, o naudotojas mato, kur sustota.

- track(job) – kviečiama kiekvieną kartą atnaujinus darbą (server._job_update). Į diską rašoma tik pasikeitus
  būsenai ar etapui arba ne dažniau kaip kas WRITE_EVERY s (eigos procentai nerašomi kas akimirką).
- restore() – paleidus serverį: vykę darbai pažymimi „interrupted“ (nutrūko), su paskutiniu etapu.
- diagnose(job, pdir) – kas jau išsaugota (apmokėtas kalbos atpažinimas, įgarsinimas, peržiūra) ir ką daryti.

Etapai ir jų tvarka – STAGES. Etapas nustatomas pagal darbo pranešimą ir eigą (tie patys pranešimai, kuriuos mato
naudotojas), todėl esamų darbų kodo keisti nereikia. Kartojant darbą, sėkmingai atlikti etapai nekartojami: studija
juos jau laiko (prep.pkl – kalbos atpažinimas, vo_*.mp3 – įgarsinimas, plan_cache – AI sprendimai).

Sluoksnis 4: failų operacijos, be žiniatinklio karkaso.
"""
import json
import os
import re
import threading
import time

import accounts

WRITE_EVERY = 3.0
KEEP_DAYS = 7
STAGES = [
    ("queue", "Eilė"),
    ("tts", "AI įgarsinimas"),
    ("prepare", "Kalbos atpažinimas ir medžiagos paruošimas"),
    ("broll", "Intarpai"),
    ("build", "Video kūrimas"),
    ("cover", "Viršelis ir aprašymas"),
    ("formats", "Kiti formatai"),
    ("analyse", "Analizė"),
]
STAGE_TITLE = dict(STAGES)
_RULES = [(r"įgarsinim", "tts"), (r"atpaž|kalb|paruoš|ruošiu", "prepare"), (r"intarp", "broll"),
          (r"viršel|aprašym", "cover"), (r"format", "formats"), (r"analiz|tikrin|kadr|ieškau|žiūri", "analyse"),
          (r"kuriu video|kuriu peržiūr|kuriu sumontuot", "build")]
_last = {}
_lock = threading.Lock()


def _dir():
    return os.path.join(accounts.DATA_DIR, "jobs")


def stage_of(job):
    msg = str(job.get("message") or "").lower()
    if job.get("status") == "queued" or msg.startswith("eilėje"):
        return "queue"
    for pat, st in _RULES:
        if re.search(pat, msg):
            return st
    if job.get("kind") in ("render", "auto"):
        return "prepare" if (job.get("progress") or 0) < 0.35 else "build"
    return job.get("stage") or "analyse"


def track(job):
    """Atnaujinta darbo būsena -> diske (retai). Klaida įrašant darbo nesustabdo."""
    finished = job.get("status") not in ("queued", "running")
    st = job["stage"] if finished and job.get("stage") else stage_of(job)  # klaidos tekstas etapo nekeičia
    if st != job.get("stage"):
        if job.get("stage") and job["stage"] != "queue":
            job.setdefault("stages_done", [])
            if job["stage"] not in job["stages_done"]:
                job["stages_done"].append(job["stage"])
        job["stage"] = st
        job["stage_at"] = time.time()
    key = (job.get("status"), job.get("stage"))
    now = time.time()
    with _lock:
        prev = _last.get(job["id"])
        if prev and prev[0] == key and now - prev[1] < WRITE_EVERY and job.get("status") in ("queued", "running"):
            return
        _last[job["id"]] = (key, now)
    try:
        os.makedirs(_dir(), exist_ok=True)
        tmp = os.path.join(_dir(), f".{job['id']}.tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({k: v for k, v in job.items() if k != "result" or job.get("status") == "done"}, f,
                      ensure_ascii=False, default=str)
        os.replace(tmp, os.path.join(_dir(), f"{job['id']}.json"))
    except (OSError, TypeError):
        pass


def restore():
    """Darbai iš disko. Tie, kurie vyko serveriui sustojus – „interrupted“ su paskutiniu etapu."""
    out = {}
    d = _dir()
    for name in os.listdir(d) if os.path.isdir(d) else []:
        path = os.path.join(d, name)
        if not re.fullmatch(r"[a-f0-9]{12}\.json", name):
            continue
        try:
            if time.time() - os.path.getmtime(path) > KEEP_DAYS * 86400:
                os.unlink(path)
                continue
            with open(path, encoding="utf-8") as f:
                j = json.load(f)
        except (OSError, ValueError):
            continue
        if j.get("status") in ("queued", "running"):
            j["status"] = "interrupted"
            j["message"] = "Serveris persikrovė – darbas nutrūko"
            j["interrupted_at"] = time.time()
            try:
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(j, f, ensure_ascii=False, default=str)
            except OSError:
                pass
        out[j["id"]] = j
    return out


def latest_for(jobs, username, pid, kinds=("render", "prepare", "auto")):
    mine = [j for j in jobs.values() if j.get("user") == username and j.get("project") == pid
            and j.get("kind") in kinds]
    return max(mine, key=lambda j: j.get("created") or 0) if mine else None


def diagnose(job, pdir, proj=None):
    """Kur sustota, kas išsaugota, ką galima daryti. Tik tikri failai – jokių spėlionių."""
    st = job.get("stage") or stage_of(job)
    saved = []
    if proj and proj.get("prepared") and os.path.exists(os.path.join(pdir, "prep.pkl")):
        saved.append("Kalbos atpažinimas ir paruošta medžiaga – kartojant nebus atpažįstama ir mokama iš naujo")
    if any(n.startswith("vo_") and n.endswith(".mp3") for n in os.listdir(pdir)) if os.path.isdir(pdir) else False:
        saved.append("AI įgarsinimas – nebus kuriamas iš naujo")
    if proj and (proj.get("plan_cache") or {}).get("plan"):
        saved.append("AI montažo sprendimai (titrų paryškinimai, animacijos) – nebus kartojami")
    outs = (proj or {}).get("outputs") or {}
    if outs.get("preview"):
        saved.append("Ankstesnė peržiūra")
    if outs.get("final"):
        saved.append("Ankstesnis galutinis video – lieka atsisiunčiamas")
    done = [STAGE_TITLE.get(s, s) for s in job.get("stages_done") or [] if s in STAGE_TITLE]
    tips = {
        "tts": "Patikrinkite įgarsinimo tekstą ir balsą arba bandykite vėliau (paslauga gali būti laikinai nepasiekiama).",
        "prepare": "Patikrinkite, ar įraše girdisi balsas, ir ar liko kalbos atpažinimo minučių.",
        "build": "Jei kartojasi – išjunkite sunkiausius efektus arba sutrumpinkite video.",
        "formats": "Pagrindinis video jau sukurtas – kitus formatus galima sukurti dar kartą.",
    }
    return {"stage": st, "stage_title": STAGE_TITLE.get(st, st), "stages_done": done, "saved": saved,
            "reason": job.get("message") or "", "tip": tips.get(st, "Bandykite dar kartą – atlikti etapai nekartojami."),
            "can_resume": job.get("kind") in ("render", "prepare") and job.get("status") in ("error", "interrupted")}
