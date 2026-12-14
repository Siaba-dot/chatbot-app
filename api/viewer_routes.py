"""👁 Žiūrovo režimas per API: kadrų analizė, sąsajos konfliktai, „Prieš / Po“, pataisymai, versijos platformoms,
DI žiūrovas.

Adresai:
  GET  /api/viewer/platforms                       – platformų zonos (simuliacijai naršyklėje)
  POST /api/projects/{pid}/viewer/scan             – analizuoti galutinį video (ar peržiūrą) – darbas fone
  GET  /api/projects/{pid}/viewer                  – paskutinės analizės rezultatas (problemos, kadrų radiniai, DI)
  GET  /api/projects/{pid}/viewer/still            – kadras su nustatymų pakeitimu („Prieš / Po“), JPEG
  POST /api/projects/{pid}/viewer/fix              – pritaikyti pasirinktus / visus pataisymus (prieš tai – versija)
  POST /api/projects/{pid}/viewer/versions         – 4 atskiri projektai kiekvienai platformai (originalas nekeičiamas)
  POST /api/projects/{pid}/viewer/deep             – gilesnė DI analizė (Premium, 1 analizė, nekartojama tam pačiam video)
Rezultatas saugomas projekto aplanke viewer.json (didelis), project.json – tik santrauka.

Sluoksnis 4. Serverio funkcijos – per register() parametrus.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import threading
import time
import uuid

from fastapi import Depends, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel

import accounts
import cost_estimate
import engine
import reels_studio
import viewer_ai
import viewer_report
import viewer_scan
import viewer_zones
from api import features, project_history, spend_ledger
from style import HOOK_POSITIONS, SUBTITLE_POSITIONS

FIX_KEYS = {"subs_pos": set(SUBTITLE_POSITIONS), "hook_pos": set(HOOK_POSITIONS), "look": {"box", "modern"},
            "fit": {"blur", "fill"}}
NUM_KEYS = {"subs_size": (60, 160), "text_size": (60, 160), "hook_duration": (1.0, 8.0), "speed": (0.5, 2.0)}
_still_lock = threading.Lock()


class FixBody(BaseModel):
    ids: list[str] = []
    all: bool = False


def clean_patch(patch):
    """Tik leistini nustatymai ir reikšmės (naršyklė ar senas rezultatas negali įrašyti bet ko)."""
    out = {}
    for k, v in (patch or {}).items():
        if k in FIX_KEYS and v in FIX_KEYS[k]:
            out[k] = v
        elif k in NUM_KEYS:
            try:
                lo, hi = NUM_KEYS[k]
                out[k] = max(lo, min(hi, float(v)))
            except (TypeError, ValueError):
                continue
    return out


def _words(proj):
    """Galutinio video titrų žodžiai (kūrimo planas) galutiniu laiku."""
    speed = float(proj["settings"].get("speed") or 1.0)
    words = ((proj.get("plan_cache") or {}).get("plan") or {}).get("words") or []
    return [(w, float(a), float(b)) for w, a, b in words], speed


def _video(proj, d):
    outs = proj.get("outputs") or {}
    for key, name in (("final", "reels.mp4"), ("preview", "preview.mp4")):
        o = outs.get(key)
        if o and os.path.exists(os.path.join(d, o.get("file") or name)):
            return key, os.path.join(d, o.get("file") or name), o.get("at")
    return None, None, None


def _logo_path(user):
    return os.path.join(accounts.DATA_DIR, "brand", re.sub(r"[^\w.@-]", "_", user["username"]) + "_logo.png")


def _result_path(d):
    return os.path.join(d, "viewer.json")


def read_result(d):
    try:
        with open(_result_path(d), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def run_scan(user, pid, d, proj, say):
    """Visa analizė vienam video. Grąžina rezultatą (įrašo viewer.json)."""
    which, path, at = _video(proj, d)
    if not path:
        raise ValueError("Pirmiausia sukurkite peržiūrą arba video")
    words, speed = _words(proj)
    s = proj["settings"]
    say("Žiūriu kadrus: veidai, tekstas, kontrastas…", 0.05)
    res = viewer_scan.analyse(path, s, words, speed, progress=lambda p: say(None, round(0.05 + p * 0.8, 3)))
    merged = viewer_scan.merge(res["events"])
    final_words = [(w, a / speed, b / speed) for w, a, b in words]
    issues = viewer_report.build(merged, s, res["duration"], os.path.exists(_logo_path(user)), final_words)
    say("Vertinu žiūrovo akimis…", 0.9)
    ai = viewer_ai.analyse(final_words, res["duration"], res["samples"], s, issues)
    out = {"video": which, "video_at": at, "duration": res["duration"], "issues": issues,
           "summary": viewer_report.summary(issues), "samples": res["samples"], "ai": ai,
           "subs": viewer_scan.subtitle_spans(words, speed), "caption": ((proj.get("outputs") or {}).get("final") or
                                                                          {}).get("caption"),
           "settings_sig": hashlib.sha1(json.dumps(s, sort_keys=True, default=str).encode()).hexdigest()[:12],
           "at": time.time()}
    tmp = _result_path(d) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)
    os.replace(tmp, _result_path(d))
    return out


def base_frame(proj, t, d):
    """Šaltinio kadras (be titrų) galutinio video akimirkai t: klipas ir laikas jame (apytiksliai, be tylų)."""
    speed = float(proj["settings"].get("speed") or 1.0)
    pt = float(t) * speed
    spans = proj.get("clip_spans") or {}
    acc = 0.0
    chosen, local = None, 0.0
    for c in proj.get("clips", []):
        sp = spans.get(c["id"])
        a, b = (sp[0], sp[1]) if sp else (acc, acc + (c.get("duration") or 0))
        acc = b
        trim0 = (c.get("trim") or [0])[0]
        if chosen is None or a <= pt <= b:
            chosen, local = c, max(0.0, pt - a) + trim0
        if a <= pt <= b:
            break
    if chosen is None:
        raise HTTPException(400, "Projekte nėra medžiagos")
    out = os.path.join(d, "tiles", f"vbase_{chosen['id']}_{local:.1f}.jpg")
    if not os.path.exists(out):
        os.makedirs(os.path.dirname(out), exist_ok=True)
        reels_studio.grab_frame(chosen["path"], out, at=0 if chosen.get("image") else
                                min(local, max(0.0, (chosen.get("duration") or 1) - 0.1)))
    return out


def _blur_fit(src, out):
    """„Rodyti visą kadrą“: visas kadras centre, fonas – sulietas tas pats kadras (kaip fit=blur)."""
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", src, "-filter_complex",
                    "[0:v]split[a][b];[a]scale=360:640:force_original_aspect_ratio=increase,crop=360:640,boxblur=18[bg];"
                    "[b]scale=360:640:force_original_aspect_ratio=decrease[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2",
                    "-frames:v", "1", out], check=True)
    return out


def render_still(proj, d, t, patch):
    s = engine.settings_with_defaults(dict(proj["settings"], **patch))
    key = hashlib.sha1(json.dumps([t, s, [c["id"] for c in proj.get("clips", [])]], sort_keys=True,
                                  default=str).encode()).hexdigest()[:16]
    out = os.path.join(d, "tiles", f"vstill_{key}.jpg")
    if os.path.exists(out):
        return out
    base = base_frame(proj, t, d)
    with _still_lock:
        if s.get("fit") == "blur":
            base = _blur_fit(base, os.path.join(d, "tiles", f"vblur_{key}.jpg"))
        hook = s["hook"] if float(t) <= float(s.get("hook_duration") or 3) else ""
        reels_studio.style_preview(base, out, s["template"], s["accent"], s["color"], (), hook,
                                   s["look"] if s.get("subtitles", True) else None, width=360, height=640,
                                   subs_ypos=SUBTITLE_POSITIONS.get(s["subs_pos"], 0.72),
                                   hook_ypos=HOOK_POSITIONS.get(s["hook_pos"], 0.2), subs_size=s["subs_size"] / 100,
                                   text_size=s["text_size"] / 100)
    return out


def _apply(proj, patch):
    """Nustatymų pakeitimas (kaip /settings): pakeitus apkarpymą medžiaga bus paruošta iš naujo."""
    old = proj["settings"]
    proj["settings"] = engine.settings_with_defaults(dict(old, **patch))
    if proj["settings"].get("fit") != old.get("fit"):
        proj["keep_texts"] = proj.get("line_texts") or proj.get("keep_texts")
        proj["prepared"], proj["words"], proj["lines"], proj["line_texts"] = False, None, None, None


def register(app, current_user, load, pdir, save, public, max_upload, ai=None, update=None, jobs=None,
             create=None, **_):
    def guarded(jid, fn):
        try:
            fn()
        except BaseException as e:  # noqa: B036 – sustabdytas darbas – ne klaida
            if jobs and isinstance(e, jobs["Cancelled"]):
                jobs["cancelled"](jid)
                return
            jobs["update"](jid, status="error", message=(str(e)[:300] or type(e).__name__))

    @app.get("/api/viewer/platforms")
    def viewer_platforms(user=Depends(current_user)):
        features.require("ziurovas")
        return viewer_zones.public()

    @app.post("/api/projects/{pid}/viewer/scan")
    def viewer_scan_start(pid: str, user=Depends(current_user)):
        """Analizuoti video žiūrovo akimis (kadrai, sąsajos konfliktai, DI žiūrovas)."""
        proj = load(user, pid)
        features.require("ziurovas")
        d = pdir(user, pid)
        if not _video(proj, d)[1]:
            raise HTTPException(400, "Pirmiausia sukurkite peržiūrą arba video")

        def job(jid):
            def say(m, p=None):
                kw = {"progress": p} if p is not None else {}
                if m:
                    kw["message"] = m
                jobs["update"](jid, **kw)
            out = run_scan(user, pid, d, load(user, pid), say)
            with update(user, pid) as cur:
                cur["viewer"] = {"at": out["at"], "video_at": out["video_at"], "summary": out["summary"]}
            jobs["update"](jid, status="done", progress=1.0, message=f"Rasta problemų: {len(out['issues'])}",
                           result={"issues": len(out["issues"])})
        return jobs["start"](user, pid, "viewer", False, None, lambda jid, *_: guarded(jid, lambda: job(jid)))

    @app.get("/api/projects/{pid}/viewer")
    def viewer_result(pid: str, user=Depends(current_user)):
        proj = load(user, pid)
        features.require("ziurovas")
        res = read_result(pdir(user, pid))
        if not res:
            return {"empty": True}
        which, _, at = _video(proj, pdir(user, pid))
        res["outdated"] = res.get("video_at") != at or res.get("video") != which
        return res

    @app.get("/api/projects/{pid}/viewer/still")
    def viewer_still(pid: str, t: float = Query(0.0, ge=0, le=3600), patch: str = "", user=Depends(current_user)):
        """Kadras su dabartiniais (patch tuščias) ar pakeistais nustatymais – „Prieš / Po“ palyginimui."""
        proj = load(user, pid)
        features.require("ziurovas")
        try:
            p = clean_patch(json.loads(patch)) if patch else {}
        except ValueError:
            raise HTTPException(400, "Netinkamas pakeitimas")
        try:
            path = render_still(proj, pdir(user, pid), round(t, 1), p)
        except (OSError, subprocess.CalledProcessError, RuntimeError):
            raise HTTPException(500, "Nepavyko paruošti kadro")
        return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=3600"})

    @app.post("/api/projects/{pid}/viewer/fix")
    def viewer_fix(pid: str, body: FixBody, user=Depends(current_user)):
        """„Pataisyti“ / „Pataisyti viską“: nustatymų pakeitimai iš analizės. Prieš tai sukuriama versija (atšaukti)."""
        proj = load(user, pid)
        features.require("ziurovas")
        res = read_result(pdir(user, pid)) or {}
        chosen = [i for i in res.get("issues", []) if body.all or i["id"] in set(body.ids)]
        patch, _ = viewer_report.merge_fixes(chosen)
        patch = clean_patch(patch)
        if not patch:
            raise HTTPException(400, "Šioms problemoms automatinio pataisymo nėra")
        with update(user, pid) as cur:
            ver = project_history.snapshot(pdir(user, pid), cur, "before_viewer_fix")
            _apply(cur, patch)
            cur["viewer_fixed"] = {"at": time.time(), "patch": patch, "version": ver["id"],
                                   "issues": [i["id"] for i in chosen]}
            proj = cur
        return {"project": public(proj), "applied": patch, "version": ver}

    @app.post("/api/projects/{pid}/viewer/versions")
    def viewer_versions(pid: str, user=Depends(current_user)):
        """Keturios optimizuotos kopijos (po vieną platformai). Originalus projektas nekeičiamas."""
        proj = load(user, pid)
        features.require("ziurovas")
        if not proj.get("clips"):
            raise HTTPException(400, "Projekte nėra medžiagos")
        made = []
        for p, patch in viewer_report.per_platform_settings(proj["settings"]).items():
            title = f"{proj['title'][:56]} – {viewer_zones.PLATFORMS[p]['title']}"[:80]
            new = create(user, title, dict(proj["settings"], **clean_patch(patch)))
            nd = os.path.join(pdir(user, new["id"]), "clips")
            os.makedirs(nd, exist_ok=True)
            clips = []
            for c in proj["clips"]:
                c2 = json.loads(json.dumps(c))
                for key in ("path", "orig_path"):
                    if c2.get(key) and os.path.exists(c2[key]):
                        dst = os.path.join(nd, uuid.uuid4().hex[:8] + "_" + os.path.basename(c2[key]))
                        try:
                            os.link(c2[key], dst)   # tas pats failas be papildomos vietos diske
                        except OSError:
                            shutil.copy2(c2[key], dst)
                        c2[key] = dst
                clips.append(c2)
            with update(user, new["id"]) as cur:
                cur["clips"] = clips
                cur["line_texts"] = proj.get("line_texts")
                cur["keep_texts"] = proj.get("line_texts") or proj.get("keep_texts")
                cur["broll"] = [b for b in proj.get("broll", []) if os.path.exists(b.get("path", ""))]
                cur["source"] = {"project": pid, "platform": p}
            made.append({"id": new["id"], "title": title, "platform": p, "settings": clean_patch(patch)})
        return {"projects": made}

    @app.get("/api/projects/{pid}/viewer/deep/estimate")
    def viewer_deep_estimate(pid: str, user=Depends(current_user)):
        load(user, pid)
        features.require("ziurovas")
        res = read_result(pdir(user, pid)) or {}
        est = cost_estimate.estimate("viewer_deep", res.get("duration") or 0,
                                     {"analyses_left": user.get("analyses_left")})
        return dict(cost_estimate.for_user(est), available=bool(ai and ai(user)) and bool(res),
                    cached=bool((res.get("ai") or {}).get("deep")))

    @app.post("/api/projects/{pid}/viewer/deep")
    def viewer_deep(pid: str, user=Depends(current_user)):
        """Gilesnė DI analizė (Premium). Tam pačiam video ir nustatymams – tik vieną kartą (nemokama kartoti)."""
        load(user, pid)
        features.require("ziurovas")
        d = pdir(user, pid)
        res = read_result(d)
        if not res:
            raise HTTPException(400, "Pirmiausia paleiskite žiūrovo analizę")
        if (res.get("ai") or {}).get("deep") is not None:
            return res["ai"]
        client = ai(user) if ai else None
        if client is None:
            raise HTTPException(403, "Gilesnė DI analizė – Premium plane")
        left = user.get("analyses_left")
        if left is not None and left < 1:
            raise HTTPException(429, "Šį mėnesį analizių nebeliko – naudokite vietinę analizę (nemokama).")
        proj = load(user, pid)
        words, speed = _words(proj)
        final_words = [(w, a / speed, b / speed) for w, a, b in words]
        try:
            items, (tin, tout) = viewer_ai.deep(client, final_words, res["duration"], res["ai"])
        except Exception:
            raise HTTPException(502, "DI analizė nepavyko – nieko nenurašyta. Bandykite vėliau.")
        key = f"viewer_deep:{pid}:{res.get('video_at')}:{res.get('settings_sig')}"
        spend_ledger.charge(user["username"], pid, "viewer_deep", key, analyses=1,
                            api_usd=tin * cost_estimate.RATES["llm_in"] + tout * cost_estimate.RATES["llm_out"])
        res["ai"]["deep"] = items
        res["ai"]["recommendations"] = sorted(res["ai"]["recommendations"] + items,
                                              key=lambda r: (r["t0"] is None, r["t0"] or 0))
        res["ai"]["source"] = "local+ai"
        tmp = _result_path(d) + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False)
        os.replace(tmp, _result_path(d))
        return res["ai"]
