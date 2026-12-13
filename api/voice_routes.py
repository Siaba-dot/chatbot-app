"""🎙 Savo balso įrašas kaip įgarsinimas: įkėlimas ir pašalinimas (iškelta iš server.py).

Serverio pagalbinės funkcijos perduodamos per register(), todėl importų ciklo nėra.
"""
import os
import re
import subprocess
import uuid

from fastapi import Depends, File, Form, HTTPException, UploadFile

import engine
import video_editor
from api.uploads import save_upload

OWN_RE = r"own_[a-f0-9]{12}\.mp3"


def register(app, current_user, load, pdir, save, public, max_upload, update=None, **_):
    def reset(user, pid, changes, drop=()):
        """Įgarsinimo laukai keičiami naujausioje projekto būsenoje (užrakinus). Grąžina ankstesnį savo įrašą."""
        with update(user, pid) as proj:
            vo = dict(proj["settings"].get("voiceover") or {})
            old = vo.get("own")
            for k in drop:
                vo.pop(k, None)
            vo.update(changes)
            proj["settings"] = engine.settings_with_defaults(dict(proj["settings"], voiceover=vo))
            proj["prepared"], proj["words"], proj["lines"], proj["line_texts"] = False, None, None, None
        if old and old != vo.get("own") and re.fullmatch(OWN_RE, str(old)):
            p = os.path.join(pdir(user, pid), old)
            if os.path.exists(p):
                os.unlink(p)
        return public(proj)

    @app.post("/api/projects/{pid}/voiceover_upload")
    def voiceover_upload(pid: str, file: UploadFile = File(...), script: str = Form(""), user=Depends(current_user)):
        """Nufilmuotas (pvz. su sufleriu) ar įkeltas įrašas naudojamas kaip įgarsinimas – paimamas tik jo garsas.
        Video montažui jis nepridedamas. Titrai – iš įrašo (AI) arba iš suflerio teksto."""
        load(user, pid)
        d = pdir(user, pid)
        ext = os.path.splitext(file.filename or "")[1].lower()[:6] or ".webm"
        tmp = save_upload(file, os.path.join(d, f"vo_upload_{uuid.uuid4().hex[:8]}{re.sub(r'[^.a-z0-9]', '', ext)}"),
                          max_upload)
        name = "own_" + uuid.uuid4().hex[:12] + ".mp3"
        out = os.path.join(d, name)
        r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", tmp, "-vn", "-ac", "1", "-ar", "44100",
                            "-af", "highpass=f=70", "-c:a", "libmp3lame", "-b:a", "160k", out], capture_output=True)
        os.unlink(tmp)
        if r.returncode != 0 or not os.path.exists(out) or video_editor.media_duration(out) < 0.5:
            if os.path.exists(out):
                os.unlink(out)
            raise HTTPException(400, "Įraše nėra garso – patikrinkite mikrofoną ir bandykite dar kartą")
        changes = dict(on=True, own=name, own_length=round(video_editor.media_duration(out), 1))
        if script.strip():
            changes["text"] = script.strip()[:4000]
        return reset(user, pid, changes)

    @app.delete("/api/projects/{pid}/voiceover_upload")
    def voiceover_upload_remove(pid: str, user=Depends(current_user)):
        """Nebenaudoti savo įrašo kaip įgarsinimo (failas ištrinamas)."""
        load(user, pid)
        return reset(user, pid, {"on": False}, drop=("own", "own_length"))
