"""🪟 „Fonas viršuje“: viršutinio fono (nuotraukos ar video) įkėlimas ir pašalinimas.

Atskiras modulis (server.py jau didelis). Serverio pagalbinės funkcijos perduodamos per register(), todėl
importų ciklo nėra. Pakeitimai (sandūra, poslinkiai, perėjimas, šešėlis) – per įprastą /settings.
"""
import os
import re
import subprocess
import threading
import uuid

from fastapi import Depends, File, HTTPException, UploadFile
from PIL import Image, ImageOps

import engine
import splitbg
import video_editor

MAX_BG_SECONDS = 120            # ilgesnis foninis video nukerpamas (jis vis tiek kartojamas)
MAX_SIDE = 1920
_busy = set()                   # vartotojai, kuriems šiuo metu ruošiamas foninis video
_busy_lock = threading.Lock()


def _store(src, d):
    """Įkeltas failas -> topbg_<hex>.jpg (nuotrauka) arba .mp4 (video be garso). Vardas – tik mūsų sukurtas."""
    name = "topbg_" + uuid.uuid4().hex[:12]
    try:
        with Image.open(src) as im:
            im = ImageOps.exif_transpose(im).convert("RGB")
            im.thumbnail((MAX_SIDE * 2, MAX_SIDE * 2))
            im.save(os.path.join(d, name + ".jpg"), quality=92)
            return name + ".jpg", "image"
    except (OSError, ValueError, Image.DecompressionBombError):
        pass
    out = os.path.join(d, name + ".mp4")
    r = subprocess.run(video_editor.limit_threads(
        ["ffmpeg", "-y", "-v", "error", "-i", src, "-t", str(MAX_BG_SECONDS), "-an", "-vf",
         f"scale='min({MAX_SIDE},iw)':'min({MAX_SIDE},ih)':force_original_aspect_ratio=decrease,"
         "scale=trunc(iw/2)*2:trunc(ih/2)*2,fps=30,format=yuv420p",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-movflags", "+faststart", out]),
        capture_output=True)
    if r.returncode != 0 or not os.path.exists(out) or video_editor.media_duration(out) < 0.2:
        if os.path.exists(out):
            os.unlink(out)
        raise HTTPException(400, "Nepavyko atidaryti failo – įkelkite nuotrauką (JPG, PNG) arba vaizdo įrašą")
    return name + ".mp4", "video"


def _drop(d, name):
    if name and re.fullmatch(splitbg.FILE_RE, name) and os.path.exists(os.path.join(d, name)):
        os.unlink(os.path.join(d, name))


def register(app, current_user, load, pdir, save, public, max_upload):
    @app.post("/api/projects/{pid}/split_bg")
    def split_bg_upload(pid: str, file: UploadFile = File(...), user=Depends(current_user)):
        """Viršutinis fonas: nuotrauka arba video (garsas nenaudojamas). Įjungia išdėstymą „Fonas viršuje“."""
        proj = load(user, pid)
        d = pdir(user, pid)
        with _busy_lock:
            if user["username"] in _busy:
                raise HTTPException(429, "Ankstesnis fonas dar ruošiamas – palaukite akimirką")
            _busy.add(user["username"])
        tmp = os.path.join(d, f"upl_{uuid.uuid4().hex[:12]}")
        try:
            size = 0
            with open(tmp, "wb") as f:
                while chunk := file.file.read(1 << 20):
                    size += len(chunk)
                    if size > max_upload:
                        raise HTTPException(413, "Failas per didelis")
                    f.write(chunk)
            name, kind = _store(tmp, d)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)
            with _busy_lock:
                _busy.discard(user["username"])
        cur = dict(proj["settings"].get("split_bg") or {})
        _drop(d, cur.get("file"))
        cur.update(on=True, file=name, kind=kind)
        proj["settings"] = engine.settings_with_defaults(dict(proj["settings"], split_bg=cur))
        save(user, proj)
        return public(proj)

    @app.delete("/api/projects/{pid}/split_bg")
    def split_bg_remove(pid: str, user=Depends(current_user)):
        """Išjungti „Fonas viršuje“ ir ištrinti viršutinį foną (padėtis ir slankikliai išlieka)."""
        proj = load(user, pid)
        cur = dict(proj["settings"].get("split_bg") or {})
        _drop(pdir(user, pid), cur.get("file"))
        cur.update(on=False, file="", kind="")
        proj["settings"] = engine.settings_with_defaults(dict(proj["settings"], split_bg=cur))
        save(user, proj)
        return public(proj)
