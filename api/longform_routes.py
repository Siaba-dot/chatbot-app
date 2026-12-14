"""✂ Ilgas video → keli Reels per API.

Eiga: naudotoja sukuria projektą ir įkelia ilgą įrašą (įprastas /clips) → POST …/longform randa atkarpas
(darbas fone) → naršyklė parodo pasiūlymus su peržiūra → POST …/longform/create iškerpa pasirinktas ir kiekvienai
sukuria atskirą projektą (su kabliuku ir „Mano stiliumi“). Toliau – įprasta studija (titrai, stilius, eksportas).

Serverio funkcijos perduodamos per register() (create – projekto kūrimas, jobs – darbų eilė), importo ciklo nėra.
"""
import hashlib
import json
import os
import time
import traceback
import uuid

from fastapi import Depends, HTTPException
from pydantic import BaseModel

import context_check
import cost_estimate
import engine
import longform
import studio_memory
import video_editor
from api import features, memory_routes, spend_ledger

MAX_MINUTES = float(os.environ.get("REELS_LONGFORM_MAX_MIN", "60"))  # ilgiausias analizuojamas įrašas (min.)


class FindBody(BaseModel):
    count: int = 4
    min_len: float = longform.DEFAULT_LEN[0]
    max_len: float = longform.DEFAULT_LEN[1]


class CreateBody(BaseModel):
    ids: list[int]


class AdjustBody(BaseModel):
    id: int


def _source(proj):
    """Ilgas įrašas – ilgiausias projekto video (ne nuotrauka)."""
    vids = [c for c in proj.get("clips", []) if not c.get("image")]
    if not vids:
        raise HTTPException(400, "Pirmiausia įkelkite ilgą video")
    return max(vids, key=lambda c: c.get("duration") or 0)


def _transcript(client, path, user):
    """Kalba -> sakiniai [(tekstas, nuo, iki)] su atminties žodynu (vardai, terminai)."""
    gl = memory_routes.glossary(user)
    _, segments, _ = video_editor.transcribe(path, client, None, studio_memory.whisper_prompt(gl) or None)
    if gl:  # pataisymai sakinių tekstui (laikai sakinių lygiu nesikeičia)
        segments = [(" ".join(w for w, _, _ in studio_memory.apply([(x, 0, 0) for x in t.split()], gl)[0]), a, b)
                    for t, a, b in segments]
    return segments


def _seg_path(d, clip):
    return os.path.join(d, f"longform_{clip['id']}.json")


def _clip_key(clip):
    """Tas pats įrašas (failas nepakeistas) = tas pats kalbos atpažinimas – antrą kartą nemokama."""
    try:
        mt = os.path.getmtime(clip["path"])
    except OSError:
        mt = 0
    return "longform:" + hashlib.sha1(f"{clip['id']}|{clip.get('duration')}|{mt:.0f}".encode()).hexdigest()[:20]


def cached_segments(d, clip):
    try:
        with open(_seg_path(d, clip), encoding="utf-8") as f:
            data = json.load(f)
        return [tuple(x) for x in data["segments"]] if data.get("key") == _clip_key(clip) else None
    except (OSError, ValueError, KeyError):
        return None


def _save_segments(d, clip, segments):
    tmp = _seg_path(d, clip) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"key": _clip_key(clip), "segments": [list(x) for x in segments]}, f, ensure_ascii=False)
    os.replace(tmp, _seg_path(d, clip))


def register(app, current_user, load, pdir, save, public, max_upload, ai=None, update=None, jobs=None,
             create=None, **_):
    def run_guarded(jid, fn):
        try:
            fn()
        except BaseException as e:  # noqa: B036 – sustabdytas darbas (JobCancelled) – ne klaida
            if isinstance(e, jobs["Cancelled"]):
                jobs["cancelled"](jid)
                return
            traceback.print_exc()
            jobs["update"](jid, status="error", message=(str(e)[:300] or type(e).__name__))

    def find(jid, user, pid, body):
        say = lambda m, p=None: jobs["update"](jid, message=m, **({"progress": p} if p is not None else {}))  # noqa
        proj = load(user, pid)
        clip = _source(proj)
        dur = float(clip.get("duration") or video_editor.media_duration(clip["path"]))
        client, note, segments = ai(user), "", None
        d = pdir(user, pid)
        cached = cached_segments(d, clip) if client is not None else None
        left = user.get("minutes_left")
        if client is not None and cached is None and left is not None and left < dur / 60:
            client, note = None, (f"Neužtenka kalbos atpažinimo minučių (reikia {dur / 60:.0f}, liko {left:.0f}) – "
                                  "atkarpos parinktos pagal pauzes.")
        cap = (proj.get("budget") or {}).get("max_minutes")
        if client is not None and cached is None and cap is not None \
                and spend_ledger.project_spent(user["username"], pid) + dur / 60 > float(cap) + 1e-6:
            client, note = None, (f"Kalbos atpažinimas viršytų projekto išlaidų ribą ({float(cap):.0f} min.) – "
                                  "atkarpos parinktos pagal pauzes (nemokamai).")
        mode = "pauses"
        if client is not None:
            if cached is not None:  # jau atpažinta (pvz. ankstesnė paieška ar darbas nutrūko) – nemokama
                segments = cached
            else:
                say("Atpažįstu kalbą (ilgam įrašui – kelios minutės)…", 0.1)
                segments = _transcript(client, clip["path"], user)
                _save_segments(d, clip, segments)
            est = cost_estimate.estimate("longform", dur, {"ai": True})
            spend_ledger.charge(user["username"], pid, "longform", _clip_key(clip), minutes=dur / 60,
                                api_usd=est["api_usd"][0], note=clip.get("name", ""))
            say("Ieškau stipriausių vietų…", 0.7)
            try:
                lang = video_editor.LANGUAGES.get(proj["settings"].get("subtitle_language"), "Lithuanian")
                cands = longform.ai_candidates(client, segments, dur, body.count, body.min_len, body.max_len,
                                               lang, memory_routes.rules_prompt(user))
                mode = "ai"
            except Exception:
                traceback.print_exc()
                cands = []
            if not cands:
                cands, mode = longform.rule_candidates(segments, dur, body.count, body.min_len, body.max_len), "rules"
        else:
            say("Ieškau pauzių…", 0.3)
            cands = longform.pause_candidates(clip["path"], dur, body.count, body.min_len, body.max_len)
        if not cands:
            raise ValueError("Tinkamų atkarpų nerasta – įrašas per trumpas arba be aiškių pauzių. "
                             "Pabandykite kitą trukmę.")
        lo, hi = longform.clean_len(body.min_len, body.max_len)
        for k, c in enumerate(cands):
            c["id"] = k
            if segments:  # 🧩 konteksto patikra: ar atkarpa suprantama be viso įrašo
                context_check.annotate(c, segments, lo, hi)
        result = {"clip": clip["id"], "mode": mode, "duration": round(dur, 1), "note": note, "candidates": cands,
                  "at": time.time()}
        with update(user, pid) as cur:
            cur["longform"] = result
        jobs["update"](jid, status="done", progress=1.0, message=f"Rasta atkarpų: {len(cands)}", result=result)

    def make(jid, user, pid, ids):
        proj = load(user, pid)
        lf = proj.get("longform") or {}
        clip = next((c for c in proj["clips"] if c["id"] == lf.get("clip")), None)
        if clip is None:
            raise ValueError("Ilgas įrašas pašalintas – įkelkite jį iš naujo")
        chosen = [c for c in lf.get("candidates", []) if c["id"] in ids]
        made = []
        for n, c in enumerate(chosen):
            jobs["update"](jid, message=f"Kuriu Reels {n + 1}/{len(chosen)}…", progress=round(n / len(chosen), 2))
            new = create(user, f"{proj['title'][:50]} – {c['title']}"[:80], {"hook": c.get("hook") or ""})
            d = os.path.join(pdir(user, new["id"]), "clips")
            os.makedirs(d, exist_ok=True)
            cid = uuid.uuid4().hex[:10]
            path = longform.cut(clip["path"], c["start"], c["end"], os.path.join(d, cid + ".mp4"))
            item = engine.add_clip(path, f"{c['title']}.mp4")
            item["id"] = cid
            with update(user, new["id"]) as p:
                p["clips"].append(item)
                p["source"] = {"project": pid, "start": c["start"], "end": c["end"]}
            made.append({"id": new["id"], "title": new["title"], "candidate": c["id"]})
        with update(user, pid) as cur:
            for m in made:
                for c in (cur.get("longform") or {}).get("candidates", []):
                    if c["id"] == m["candidate"]:
                        c["project"] = m["id"]
        jobs["update"](jid, status="done", progress=1.0, message=f"Sukurta Reels: {len(made)}",
                       result={"projects": made})

    @app.post("/api/projects/{pid}/longform")
    def longform_find(pid: str, body: FindBody, user=Depends(current_user)):
        """Rasti ilgame įraše atkarpas trumpiems Reels (darbas fone)."""
        proj = load(user, pid)
        features.require("iskarpos")
        clip = _source(proj)
        lo, hi = longform.clean_len(body.min_len, body.max_len)
        if (clip.get("duration") or 0) > MAX_MINUTES * 60:
            raise HTTPException(400, f"Įrašas per ilgas – iki {MAX_MINUTES:.0f} min.")
        if (clip.get("duration") or 0) < lo * 1.5:
            raise HTTPException(400, f"Įrašas per trumpas – reikia bent {lo * 1.5:.0f} s")
        body = FindBody(count=max(1, min(longform.MAX_CLIPS, body.count)), min_len=lo, max_len=hi)
        return jobs["start"](user, pid, "longform", False, None,
                             lambda jid, u, p, *_: run_guarded(jid, lambda: find(jid, u, p, body)))

    @app.post("/api/projects/{pid}/longform/adjust")
    def longform_adjust(pid: str, body: AdjustBody, user=Depends(current_user)):
        """Pritaikyti konteksto patikros pasiūlytas ribas (atkarpa praplečiama sakiniais, tekstas nekeičiamas)."""
        features.require("iskarpos")
        proj = load(user, pid)
        lf = proj.get("longform") or {}
        clip = next((c for c in proj["clips"] if c["id"] == lf.get("clip")), None)
        cand = next((c for c in lf.get("candidates", []) if c["id"] == body.id), None)
        sug = ((cand or {}).get("context") or {}).get("suggestion")
        segments = cached_segments(pdir(user, pid), clip) if clip else None
        if not cand or not sug or not segments:
            raise HTTPException(400, "Šiai atkarpai pasiūlymo nėra")
        a, b = sug["seg"]
        keep = {k: cand[k] for k in ("score", "title", "hook", "reason", "context_note", "id") if k in cand}
        new = longform._clip(segments, a, b, lf.get("duration") or segments[-1][2], **keep)
        context_check.annotate(new, segments, longform.MIN_LEN, longform.MAX_LEN)
        new["adjusted"] = True
        with update(user, pid) as cur:
            cur_lf = cur.get("longform") or {}
            cur_lf["candidates"] = [new if c["id"] == body.id else c for c in cur_lf.get("candidates", [])]
        return new

    @app.post("/api/projects/{pid}/longform/create")
    def longform_create(pid: str, body: CreateBody, user=Depends(current_user)):
        """Pasirinktos atkarpos -> atskiri projektai."""
        proj = load(user, pid)
        features.require("iskarpos")
        known = {c["id"] for c in (proj.get("longform") or {}).get("candidates", [])}
        ids = sorted({i for i in body.ids if i in known})[:longform.MAX_CLIPS]
        if not ids:
            raise HTTPException(400, "Pasirinkite bent vieną atkarpą")
        return jobs["start"](user, pid, "longform_create", False, None,
                             lambda jid, u, p, *_: run_guarded(jid, lambda: make(jid, u, p, ids)))
