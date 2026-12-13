"""🖼 Viršelio pasirinkimas: kadras iš video arba sava nuotrauka, kabliukas / kitas tekstas / be teksto.

Atskiras modulis (server.py jau didelis). Serverio pagalbinės funkcijos perduodamos per register(), todėl
importų ciklo nėra. Pasirinkimas saugomas projekte (proj["cover"]) – perkūrus video viršelis išlieka.
Viršeliai perkuriami per kelias sekundes visiems formatams, video iš naujo kurti nereikia.
"""
import io
import os
import subprocess
import threading
import time
from typing import Optional

from fastapi import Depends, File, HTTPException, UploadFile
from fastapi.responses import Response
from PIL import Image, ImageFilter, ImageOps
from pydantic import BaseModel

import engine
from api.uploads import save_upload

PHOTO = "coverphoto.jpg"        # sava nuotrauka – vardas tik mūsų, ne iš vartotojo
PHOTO_SIDE = 2400
PREVIEW_W = 360
TEXT_MAX = 80
WIDE_GAP = 0.25                 # kai kadro ir formato proporcijos skiriasi daugiau – kadras per vidurį su sulietu fonu
_busy = set()                   # vartotojai, kuriems šiuo metu kuriami viršeliai
_busy_lock = threading.Lock()


class CoverBody(BaseModel):
    t: Optional[float] = None       # sekundė galutiniame video (None – kaip anksčiau, automatiškai)
    text: Optional[str] = None      # None – kabliukas; "" – be teksto; kitas – savas tekstas
    use_photo: bool = False


def clean(c):
    """Projekto pasirinkimas -> patikrintas žodynas arba None (numatytas automatinis viršelis)."""
    if not isinstance(c, dict):
        return None
    out = {"t": None, "text": None, "photo": bool(c.get("photo"))}
    try:
        out["t"] = None if c.get("t") is None else round(max(0.0, float(c["t"])), 2)
    except (TypeError, ValueError):
        pass
    if c.get("text") is not None:
        out["text"] = str(c["text"]).replace("\n", " ").strip()[:TEXT_MAX]
    return out if (out["t"] is not None or out["text"] is not None or out["photo"]) else None


def src_time(prep, t, speed=1.0):
    """Galutinio video sekundė -> paruoštos medžiagos sekundė (pauzės iškirptos, greitis)."""
    t = max(0.0, float(t)) * float(speed or 1.0)
    if prep and not prep.get("vo"):
        return engine._to_src(t, (prep.get("analysis") or {}).get("keep"))
    return t


def grab(src, t, width=None):
    """Vienas kadras iš video (PIL). Nepavykus – None."""
    vf = ["-vf", f"scale={width}:-2"] if width else []
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{max(0.0, t):.3f}", "-i", src, "-frames:v", "1", *vf,
                        "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True)
    try:
        return Image.open(io.BytesIO(r.stdout)).convert("RGB") if r.returncode == 0 and r.stdout else None
    except OSError:
        return None


def fit(img, w, h):
    """Paveikslas tiksliai formatui: panašios proporcijos – apkarpoma, kitokios – per vidurį ant sulieto fono."""
    a, b = img.width / img.height, w / h
    if abs(a - b) / b <= WIDE_GAP:
        return ImageOps.fit(img, (w, h), Image.LANCZOS)
    bg = ImageOps.fit(img, (w, h), Image.LANCZOS).filter(ImageFilter.GaussianBlur(max(w, h) // 40))
    fg = ImageOps.contain(img, (w, h), Image.LANCZOS)
    bg.paste(fg, ((w - fg.width) // 2, (h - fg.height) // 2))
    return bg


def make(choice, d, src, out, settings, w, h, to_src=None):
    """Viršelis: be pasirinkimo – kaip anksčiau (engine.cover); su pasirinkimu – kadras / nuotrauka ir tekstas.
    to_src – galutinio video sekundė -> src sekundė (numatytai ta pati)."""
    c = clean(choice)
    if c is None:
        return engine.cover(src, out, settings, width=w, height=h)
    s = dict(settings)
    if c["text"] is not None:
        s["hook"] = c["text"]
    photo = os.path.join(d, PHOTO)
    if c["photo"] and os.path.exists(photo):
        with Image.open(photo) as im:
            img = im.convert("RGB")
    else:
        t = 0.5 if c["t"] is None else c["t"]
        img = grab(src, to_src(t) if to_src else t)
        if img is None:
            return engine.cover(src, out, s, width=w, height=h)
    base = out + ".base.jpg"
    try:
        fit(img, w, h).save(base, quality=95)
        return engine.cover(base, out, s, at=0, width=w, height=h)
    finally:
        if os.path.exists(base):
            os.unlink(base)


def register(app, current_user, load, pdir, save, public, max_upload, prep=None, update=None, **_):
    def _final(proj):
        fin = (proj.get("outputs") or {}).get("final")
        if not fin:
            raise HTTPException(400, "Pirmiausia sukurkite galutinį video.")
        return fin

    def _state(user, proj):
        fin = (proj.get("outputs") or {}).get("final") or {}
        c = clean(proj.get("cover")) or {"t": None, "text": None, "photo": False}
        return dict(c, duration=fin.get("duration"), hook=proj["settings"].get("hook", ""),
                    has_photo=os.path.exists(os.path.join(pdir(user, proj["id"]), PHOTO)))

    @app.get("/api/projects/{pid}/cover")
    def cover_state(pid: str, user=Depends(current_user)):
        return _state(user, load(user, pid))

    @app.get("/api/projects/{pid}/cover/frame")
    def cover_frame(pid: str, t: float = 0.0, user=Depends(current_user)):
        """Kadro peržiūra slankikliui – tas pats kadras, kuris taps viršeliu."""
        proj = load(user, pid)
        fin = _final(proj)
        p = prep(user, proj) if prep else None
        d = pdir(user, pid)
        t = min(max(0.0, t), float(fin.get("duration") or 0) or 0.0)
        img = grab(p["src"], src_time(p, t, proj["settings"].get("speed", 1.0)), PREVIEW_W) if p else None
        if img is None:  # medžiaga dar neparuošta – kadras iš galutinio video
            img = grab(os.path.join(d, fin.get("file") or "reels.mp4"), t, PREVIEW_W)
        if img is None:
            raise HTTPException(404, "Kadro gauti nepavyko")
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=80)
        return Response(buf.getvalue(), media_type="image/jpeg", headers={"Cache-Control": "private, max-age=600"})

    @app.post("/api/projects/{pid}/cover/photo")
    def cover_photo(pid: str, file: UploadFile = File(...), user=Depends(current_user)):
        proj = load(user, pid)
        d = pdir(user, pid)
        tmp = os.path.join(d, "coverphoto_upload.tmp")
        save_upload(file, tmp, max_upload)
        try:
            with Image.open(tmp) as im:
                img = ImageOps.exif_transpose(im).convert("RGB")
                img.thumbnail((PHOTO_SIDE, PHOTO_SIDE))
                img.save(os.path.join(d, PHOTO), quality=92)
        except (OSError, ValueError, Image.DecompressionBombError):
            raise HTTPException(400, "Tai ne nuotrauka. Įkelkite JPG ar PNG failą.")
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)
        return _state(user, proj)

    @app.put("/api/projects/{pid}/cover")
    def cover_set(pid: str, body: CoverBody, user=Depends(current_user)):
        proj = load(user, pid)
        _final(proj)
        d = pdir(user, pid)
        if body.use_photo and not os.path.exists(os.path.join(d, PHOTO)):
            raise HTTPException(400, "Pirmiausia įkelkite nuotrauką.")
        with _busy_lock:
            if user["username"] in _busy:
                raise HTTPException(429, "Viršelis jau kuriamas – palaukite kelias sekundes.")
            _busy.add(user["username"])
        try:
            proj["cover"] = clean({"t": body.t, "text": body.text, "photo": body.use_photo})
            p = prep(user, proj) if prep else None
            fin = proj["outputs"]["final"]
            src = p["src"] if p else os.path.join(d, fin.get("file") or "reels.mp4")
            speed = proj["settings"].get("speed", 1.0)
            to_src = (lambda t: src_time(p, t, speed)) if p else None
            main = proj["settings"].get("format", "9:16")
            fmts = fin.get("formats") or [{"fmt": main, "file": fin.get("file") or "reels.mp4"}]
            for f in fmts:
                w, h = engine.FORMAT_SIZES.get(f["fmt"], (1080, 1920))
                name = f.get("cover") or ("cover.jpg" if f["fmt"] == main else f"cover_{f['fmt'].replace(':', 'x')}.jpg")
                try:
                    make(proj["cover"], d, src, os.path.join(d, name), dict(proj["settings"], format=f["fmt"]),
                         w, h, to_src)
                except Exception:
                    raise HTTPException(500, "Viršelio sukurti nepavyko. Pabandykite kitą kadrą.")
                f["cover"] = name
                if f["fmt"] == main:
                    fin["cover"] = name
            covers = {f["fmt"]: f["cover"] for f in fmts}
            with update(user, pid) as proj:  # viršeliai sukurti – įrašomi į naujausią projekto būseną
                proj["cover"] = clean({"t": body.t, "text": body.text, "photo": body.use_photo})
                cur = proj["outputs"].get("final") or {}
                if cur.get("formats"):
                    cur["formats"] = [dict(f, cover=covers.get(f["fmt"], f.get("cover"))) for f in cur["formats"]]
                if main in covers:
                    cur["cover"] = covers[main]
                cur["cover_at"] = time.time()
        finally:
            with _busy_lock:
                _busy.discard(user["username"])
        return {"project": public(proj), "cover": _state(user, proj)}
