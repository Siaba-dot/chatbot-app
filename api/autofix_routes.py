"""🔧 Automatinė klaidų korekcija per API (patikros prieš publikuojant išplėtimas).

  GET  /api/projects/{pid}/autofix/plan      – ką galima pataisyti (saugu / reikia patvirtinimo), su kainos prognoze
  POST /api/projects/{pid}/autofix           – ciklas fone: analizė → korekcija → video perkūrimas → pakartotinė
                                                analizė (iki autofix.MAX_CYCLES kartų, sustoja, kai nebegerėja)
  POST /api/projects/{pid}/autofix/apply     – pritaikyti patvirtintus (kūrybinius) pakeitimus
  POST /api/projects/{pid}/autofix/undo      – atšaukti visus automatinio taisymo pakeitimus (grąžinama versija)
Prieš pirmą pakeitimą visada sukuriama projekto versija (project_history) – viską galima atšaukti.

Sluoksnis 4.
"""
import os
import time
import uuid

from fastapi import Depends, HTTPException
from pydantic import BaseModel

import autofix
import cost_estimate
import preflight
import viewer_report
import viewer_scan
from api import features, project_history, spend_ledger
from api.viewer_routes import _apply, _video, _words, clean_patch


class ApplyBody(BaseModel):
    ids: list[str]


def _measure(proj, d):
    fin = (proj.get("outputs") or {}).get("final")
    path = os.path.join(d, (fin or {}).get("file") or "reels.mp4")
    if not fin or not os.path.exists(path):
        return None, None, None
    m = preflight.measure(path)
    return m, autofix.extra_measure(path, m["duration"]), path


def _viewer_issues(proj, d, path):
    words, speed = _words(proj)
    res = viewer_scan.analyse(path, proj["settings"], words, speed)
    final = [(w, a / speed, b / speed) for w, a, b in words]
    return viewer_report.build(viewer_scan.merge(res["events"]), proj["settings"], res["duration"], False, final)


def _apply_action(proj, a):
    """Vienas veiksmas projektui (užrakintam). Grąžina True – pritaikyta."""
    if a["kind"] == "settings":
        patch = clean_patch(a["patch"]) if set(a["patch"]) - {"music_volume"} else {}
        if "music_volume" in a["patch"]:
            patch["music_volume"] = max(0, min(100, int(a["patch"]["music_volume"])))
        if not patch:
            return False
        _apply(proj, patch)
        return True
    if a["kind"] == "trim":
        clip = next((c for c in proj["clips"] if c["id"] == a["patch"].get("clip")), None)
        if not clip or not autofix.apply_trim(clip, a["patch"]):
            return False
        proj["keep_texts"] = proj.get("line_texts") or proj.get("keep_texts")
        proj["prepared"], proj["words"], proj["lines"], proj["line_texts"] = False, None, None, None
        return True
    return a["kind"] == "render"


def register(app, current_user, load, pdir, save, public, max_upload, ai=None, update=None, jobs=None, **_):
    def render_sync(user, pid):
        """Galutinio video perkūrimas šioje gijoje (atskiras vidinis darbas – naršyklė mato tėvinį)."""
        sub = uuid.uuid4().hex[:12]
        with jobs["lock"]:
            jobs["table"][sub] = {"id": sub, "user": user["username"], "project": pid, "kind": "render",
                                  "status": "running", "progress": 0.0, "message": "", "created": time.time(),
                                  "result": None, "internal": True}
        jobs["run"](sub, user, pid, "render", False, None)
        j = jobs["table"][sub]
        if j["status"] != "done":
            raise ValueError("Video perkurti nepavyko: " + (j.get("message") or ""))

    def analyse(user, pid):
        proj = load(user, pid)
        d = pdir(user, pid)
        m, extra, path = _measure(proj, d)
        if m is None:
            raise ValueError("Pirmiausia sukurkite video")
        stale = bool(public(proj)["outputs"].get("final", {}).get("stale"))
        items = preflight.check(m, proj["settings"], stale=stale)
        issues = _viewer_issues(proj, d, path)
        actions = autofix.plan(m, extra, proj["settings"], proj["clips"], issues, stale)
        return proj, m, items, issues, actions

    def estimate(user, proj):
        dur = sum(float(c.get("duration") or 0) for c in proj.get("clips", []))
        return cost_estimate.for_user(cost_estimate.estimate("autofix", dur, {
            "ai": bool(ai and ai(user)), "prepared": False, "subtitles": proj["settings"].get("subtitles", True),
            "silence": proj["settings"].get("remove_silence", True), "minutes_left": user.get("minutes_left"),
            "budget": (proj.get("budget") or {}).get("max_minutes"),
            "project_spent": spend_ledger.project_spent(user["username"], proj["id"])}))

    @app.get("/api/projects/{pid}/autofix/plan")
    def autofix_plan(pid: str, user=Depends(current_user)):
        load(user, pid)
        features.require("korekcija")
        try:
            proj, m, items, issues, actions = analyse(user, pid)
        except ValueError as e:
            raise HTTPException(400, str(e))
        trims = any(a["kind"] == "trim" and a["safe"] for a in actions)
        est = estimate(user, proj) if trims else None
        return {"actions": actions, "problems": autofix.count(items) + len(issues), "estimate": est}

    @app.post("/api/projects/{pid}/autofix")
    def autofix_run(pid: str, user=Depends(current_user)):
        load(user, pid)
        features.require("korekcija")

        def job(jid):
            say = lambda m, p=None: jobs["update"](jid, message=m, **({"progress": p} if p is not None else {}))  # noqa
            report = {"cycles": [], "applied": [], "confirm": [], "version": None, "at": time.time()}
            done_ids = set()
            proj, m, items, issues, actions = analyse(user, pid)
            first_count = autofix.count(items) + len(issues)
            report["before"] = {"problems": first_count, "lufs": m.get("lufs")}
            count = first_count
            for cycle in range(autofix.MAX_CYCLES):
                safe = [a for a in actions if a["safe"] and a["id"] not in done_ids]
                report["confirm"] = [a for a in actions if not a["safe"]]
                if not safe:
                    break
                say(f"Taisau ({cycle + 1}/{autofix.MAX_CYCLES}): " + ", ".join(a["title"] for a in safe[:3]),
                    round(0.1 + cycle * 0.4, 2))
                with update(user, pid) as cur:
                    if report["version"] is None:
                        report["version"] = project_history.snapshot(pdir(user, pid), cur, "before_autofix")["id"]
                    applied = [a for a in safe if _apply_action(cur, a)]
                done_ids |= {a["id"] for a in safe}
                report["applied"] += [{k: a[k] for k in ("id", "title", "detail")} for a in applied]
                if not applied:
                    break
                say(f"Kuriu video iš naujo ({cycle + 1}/{autofix.MAX_CYCLES})…", round(0.2 + cycle * 0.4, 2))
                render_sync(user, pid)
                say("Tikrinu dar kartą…", round(0.35 + cycle * 0.4, 2))
                proj, m, items, issues, actions = analyse(user, pid)
                new_count = autofix.count(items) + len(issues)
                report["cycles"].append({"applied": [a["id"] for a in applied], "problems": new_count})
                if new_count >= count:  # nebegerėja – stabdom (apsauga nuo begalinio taisymo)
                    break
                count = new_count
            report["after"] = {"problems": autofix.count(items) + len(issues), "lufs": m.get("lufs"),
                               "items": [i for i in items if i["level"] in ("warn", "fail")][:12]}
            report["confirm"] = [a for a in actions if not a["safe"]]
            report["done_at"] = time.time()
            with update(user, pid) as cur:
                cur["autofix"] = report
            jobs["update"](jid, status="done", progress=1.0,
                           message=f"Pataisyta: {len(report['applied'])}", result=report)

        def guarded(jid):
            try:
                job(jid)
            except BaseException as e:  # noqa: B036
                if isinstance(e, jobs["Cancelled"]):
                    jobs["cancelled"](jid)
                    return
                jobs["update"](jid, status="error", message=str(e)[:300] or type(e).__name__)
        return jobs["start"](user, pid, "autofix", False, None, lambda jid, *_: guarded(jid))

    @app.post("/api/projects/{pid}/autofix/apply")
    def autofix_apply(pid: str, body: ApplyBody, user=Depends(current_user)):
        """Patvirtinti kūrybiniai pakeitimai (iš paskutinės ataskaitos). Video reikės sukurti iš naujo."""
        proj = load(user, pid)
        features.require("korekcija")
        pending = {a["id"]: a for a in (proj.get("autofix") or {}).get("confirm", [])}
        chosen = [pending[i] for i in body.ids if i in pending]
        if not chosen:
            raise HTTPException(400, "Pasirinkite pakeitimą")
        with update(user, pid) as cur:
            ver = project_history.snapshot(pdir(user, pid), cur, "before_autofix")
            applied = [a["id"] for a in chosen if _apply_action(cur, a)]
            af = cur.setdefault("autofix", {})
            af["confirm"] = [a for a in af.get("confirm", []) if a["id"] not in applied]
            af.setdefault("applied", []).extend({k: a[k] for k in ("id", "title", "detail")} for a in chosen
                                                if a["id"] in applied)
            af["version"] = af.get("version") or ver["id"]
            proj = cur
        return {"project": public(proj), "applied": applied}

    @app.post("/api/projects/{pid}/autofix/undo")
    def autofix_undo(pid: str, user=Depends(current_user)):
        proj = load(user, pid)
        features.require("korekcija")
        vid = (proj.get("autofix") or {}).get("version")
        version = project_history.load(pdir(user, pid), vid) if vid else None
        if not version:
            raise HTTPException(400, "Nėra ką atšaukti")
        with update(user, pid) as cur:
            project_history.snapshot(pdir(user, pid), cur, "before_restore")
            notes = project_history.apply(cur, version)
            cur.pop("autofix", None)
            proj = cur
        return {"project": public(proj), "notes": notes}
