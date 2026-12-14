"""🛟 Projekto išgelbėjimas ir 💶 išlaidos per API.

Versijos:   GET  /api/projects/{pid}/versions · POST …/versions (išsaugoti ranka) · POST …/versions/{vid}/restore
Darbai:     GET  /api/projects/{pid}/jobs/last – paskutinis darbas su diagnoze (etapas, kas išsaugota, ką daryti)
            POST /api/jobs/{jid}/resume      – kartoti nutrūkusį / nepavykusį darbą (atlikti etapai nekartojami)
Kainos:     GET  /api/projects/{pid}/estimate?op=render|longform|autofix|viewer_deep
            PUT  /api/projects/{pid}/budget  – projekto išlaidų riba (minutėmis)
            GET  /api/spending               – naudotojo išlaidų istorija pagal mėnesius ir projektus
Admin:      GET  /api/admin/costs            – faktinės API sąnaudos, serverio resursai, preliminarus pelningumas

Sluoksnis 4.
"""
import os
import shutil
import time

from fastapi import Depends, HTTPException
from pydantic import BaseModel

import accounts
import cost_estimate
from api import features, job_store, project_history, spend_ledger

SERVER_EUR = float(os.environ.get("REELS_SERVER_EUR", "8"))       # serverio mėnesio kaina (Hetzner)
PRICE_EUR = float(os.environ.get("REELS_PREMIUM_EUR", "19"))      # Premium kaina mėnesiui
USD_EUR = 0.95


class SaveBody(BaseModel):
    label: str = ""


class BudgetBody(BaseModel):
    max_minutes: float | None = None


def _resources():
    """Serverio būklė: apkrova, atmintis, diskas (Linux /proc; kitur – kas prieinama)."""
    out = {}
    try:
        out["load"] = [round(x, 2) for x in os.getloadavg()]
        out["cpus"] = os.cpu_count()
    except OSError:
        pass
    try:
        with open("/proc/meminfo") as f:
            mem = {k.strip(): int(v.split()[0]) for k, v in (ln.split(":", 1) for ln in f if ":" in ln)}
        out["mem_total_mb"] = round(mem["MemTotal"] / 1024)
        out["mem_used_mb"] = round((mem["MemTotal"] - mem.get("MemAvailable", mem["MemFree"])) / 1024)
    except (OSError, KeyError, ValueError):
        pass
    du = shutil.disk_usage(accounts.DATA_DIR if os.path.isdir(accounts.DATA_DIR) else "/")
    out["disk_total_gb"], out["disk_used_gb"] = round(du.total / 1e9, 1), round(du.used / 1e9, 1)
    return out


def register(app, current_user, load, pdir, save, public, max_upload, ai=None, update=None, jobs=None, **_):
    @app.get("/api/projects/{pid}/versions")
    def versions(pid: str, user=Depends(current_user)):
        load(user, pid)
        return {"versions": project_history.list_versions(pdir(user, pid)), "reasons": project_history.REASONS}

    @app.post("/api/projects/{pid}/versions")
    def version_save(pid: str, body: SaveBody, user=Depends(current_user)):
        proj = load(user, pid)
        return project_history.snapshot(pdir(user, pid), proj, "manual", body.label.strip()[:60])

    @app.post("/api/projects/{pid}/versions/{vid}/restore")
    def version_restore(pid: str, vid: str, user=Depends(current_user)):
        """Atkurti versiją. Dabartinė būsena prieš tai išsaugoma (atkūrimą galima atšaukti)."""
        load(user, pid)
        version = project_history.load(pdir(user, pid), vid)
        if not version:
            raise HTTPException(404, "Versija nerasta")
        with update(user, pid) as cur:
            before = project_history.snapshot(pdir(user, pid), cur, "before_restore")
            notes = project_history.apply(cur, version)
            proj = cur
        return {"project": public(proj), "notes": notes, "undo": before["id"]}

    @app.get("/api/projects/{pid}/jobs/last")
    def last_job(pid: str, user=Depends(current_user)):
        proj = load(user, pid)
        j = job_store.latest_for(jobs["table"], user["username"], pid)
        if not j or j.get("internal"):
            return {"job": None}
        out = {k: v for k, v in j.items() if k != "result"}
        if j["status"] in ("error", "interrupted"):
            out["diagnosis"] = job_store.diagnose(j, pdir(user, pid), proj)
        return {"job": out}

    @app.post("/api/jobs/{jid}/resume")
    def resume_job(jid: str, user=Depends(current_user)):
        j = jobs["table"].get(jid)
        if not j or j["user"] != user["username"]:
            raise HTTPException(404, "Darbas nerastas")
        if j["status"] not in ("error", "interrupted") or j.get("kind") not in ("render", "prepare"):
            raise HTTPException(400, "Šio darbo kartoti negalima")
        load(user, j["project"])
        new = jobs["start"](user, j["project"], j["kind"], bool(j.get("quick")), None)
        with jobs["lock"]:
            j["status"], j["message"] = "resumed", "Pakartota"
            j["resumed_by"] = new["id"]
        return new

    @app.get("/api/projects/{pid}/estimate")
    def estimate(pid: str, op: str = "render", user=Depends(current_user)):
        proj = load(user, pid)
        features.require("kainos")
        if op not in ("render", "longform", "autofix", "viewer_deep"):
            raise HTTPException(400, "Nežinoma operacija")
        vids = [c for c in proj.get("clips", []) if not c.get("image")]
        if op == "longform":
            dur = max((float(c.get("duration") or 0) for c in vids), default=0)
        else:
            dur = sum(float(c.get("duration") or 0) - (float((c.get("trim") or [0, 0])[0]) if c.get("trim") else 0)
                      for c in proj.get("clips", []))
        s = proj["settings"]
        est = cost_estimate.estimate(op, dur, {
            "ai": bool(ai and ai(user)), "prepared": bool(proj.get("prepared")), "subtitles": s.get("subtitles", True),
            "silence": s.get("remove_silence", True), "minutes_left": user.get("minutes_left"),
            "analyses_left": user.get("analyses_left"), "budget": (proj.get("budget") or {}).get("max_minutes"),
            "project_spent": spend_ledger.project_spent(user["username"], pid)})
        if op == "longform" and proj.get("longform") and est["minutes"][1]:
            from api.longform_routes import cached_segments
            clip = max(vids, key=lambda c: c.get("duration") or 0) if vids else None
            if clip and cached_segments(pdir(user, pid), clip):
                est["minutes"], est["notes"] = [0.0, 0.0], est["notes"] + ["Kalba jau atpažinta – kartoti nemokama."]
                est["free"] = True
        return cost_estimate.for_user(est)

    @app.get("/api/estimate")
    def estimate_new(op: str = "longform", duration: float = 0, user=Depends(current_user)):
        """Prognozė prieš įkeliant (projekto dar nėra): pagal įrašo trukmę, kurią naršyklė perskaito iš failo."""
        features.require("kainos")
        if op not in ("longform", "render"):
            raise HTTPException(400, "Nežinoma operacija")
        est = cost_estimate.estimate(op, max(0.0, min(4 * 3600.0, float(duration))), {
            "ai": bool(ai and ai(user)), "prepared": False, "subtitles": True, "silence": True,
            "minutes_left": user.get("minutes_left"), "analyses_left": user.get("analyses_left")})
        return cost_estimate.for_user(est)

    @app.put("/api/projects/{pid}/budget")
    def budget(pid: str, body: BudgetBody, user=Depends(current_user)):
        load(user, pid)
        features.require("kainos")
        with update(user, pid) as cur:
            if body.max_minutes is None:
                cur.pop("budget", None)
            else:
                cur["budget"] = {"max_minutes": round(max(0.0, min(1000.0, float(body.max_minutes))), 1)}
            proj = cur
        return {"budget": proj.get("budget"), "spent": spend_ledger.project_spent(user["username"], pid)}

    @app.get("/api/spending")
    def spending(user=Depends(current_user)):
        features.require("kainos")
        root = os.path.dirname(pdir(user, "0" * 12))
        titles = {}
        for pid in os.listdir(root) if os.path.isdir(root) else []:
            try:
                titles[pid] = load(user, pid)["title"]
            except HTTPException:
                continue
        return {"months": spend_ledger.history(user["username"], titles),
                "minutes_left": user.get("minutes_left"), "analyses_left": user.get("analyses_left"),
                "note": "Rodoma nuo išlaidų žurnalo įdiegimo. Ankstesni mėnesiai – bendra minučių suma plane."}

    @app.get("/api/admin/costs")
    def admin_costs(user=Depends(current_user)):
        if user["plan"] != "admin":
            raise HTTPException(403, "Tik administratoriui")
        months = spend_ledger.admin_summary()
        managed = accounts.managed_users()
        paying = sum(1 for c in managed.values() if c.get("stripe_subscription"))
        cur = time.strftime("%Y-%m")
        api_eur = next((m["api_usd"] for m in months if m["month"] == cur), 0.0) * USD_EUR
        revenue = paying * PRICE_EUR
        return {"months": months, "resources": _resources(), "rates_usd": cost_estimate.RATES,
                "profit": {"month": cur, "paying": paying, "revenue_eur": round(revenue, 2),
                           "api_eur": round(api_eur, 2), "server_eur": SERVER_EUR,
                           "stripe_eur": round(paying * (PRICE_EUR * 0.015 + 0.25), 2),
                           "profit_eur": round(revenue - api_eur - SERVER_EUR - paying * (PRICE_EUR * 0.015 + 0.25), 2)},
                "note": "Preliminaru: API kaina – pagal vieneto kainas ir žurnalą, ne pagal tiekėjo sąskaitą; "
                        "pajamos – aktyvios Stripe prenumeratos × REELS_PREMIUM_EUR."}
