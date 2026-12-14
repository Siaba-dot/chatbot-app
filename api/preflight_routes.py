"""✅ Patikra prieš publikuojant per API: matuojamas galutinis video failas, rezultatas saugomas projekte.

Rezultatas pririštas prie konkretaus video (outputs.final.at): video perkūrus – senas rezultatas nebegalioja.
Viena patikra vienu metu vienam naudotojui (429). Matavimas trunka kelias sekundes (tik garsas + 3 s vaizdo).
"""
import os
import threading
import time

from fastapi import Depends, HTTPException

import preflight
from api import features

_busy = set()
_busy_lock = threading.Lock()


def register(app, current_user, load, pdir, save, public, max_upload, update=None, **_):
    @app.post("/api/projects/{pid}/preflight")
    def preflight_run(pid: str, user=Depends(current_user)):
        """Patikrinti galutinį video prieš publikuojant (Reels / TikTok / Shorts)."""
        proj = public(load(user, pid))
        features.require("patikra")
        fin = (proj.get("outputs") or {}).get("final")
        path = os.path.join(pdir(user, pid), (fin or {}).get("file") or "reels.mp4")
        if not fin or not os.path.exists(path):
            raise HTTPException(400, "Pirmiausia sukurkite video")
        with _busy_lock:
            if user["username"] in _busy:
                raise HTTPException(429, "Palaukite – patikra jau vyksta.")
            _busy.add(user["username"])
        try:
            m = preflight.measure(path)
        except Exception:
            raise HTTPException(500, "Nepavyko išmatuoti video – sukurkite jį iš naujo.")
        finally:
            with _busy_lock:
                _busy.discard(user["username"])
        items = preflight.check(m, proj["settings"], stale=bool(fin.get("stale")))
        result = {"items": items, "measured": m, "summary": preflight.summary(items), "video_at": fin.get("at"),
                  "at": time.time()}
        with update(user, pid) as cur:
            cur["preflight"] = result
        return result
