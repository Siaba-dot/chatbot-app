"""📊 Populiaraus video analizė + tikri rezultatai: statistikos ekrano nuotraukos (peržiūros, žiūrėjimo laikas,
sekėjai, išlaikymo kreivė) -> skaičiai ir kur žiūrovai nustojo žiūrėti.

Atskiras modulis (server.py jau didelis). Serverio pagalbinės funkcijos perduodamos per register(), todėl importų
ciklo nėra. Nuotraukos nesaugomos – išsaugomi tik ištraukti skaičiai ir išvados.
"""
import threading
import time
from typing import List

from fastapi import Depends, File, HTTPException, UploadFile

import analyzer

STATS_MAX_BYTES = 10 * 1024 * 1024   # viena ekrano nuotrauka
_busy = set()                        # vartotojai, kurių statistika šiuo metu skaitoma
_busy_lock = threading.Lock()


def _analysis(proj, aid):
    a = next((x for x in proj.get("analyses", []) if x.get("id") == aid), None)
    if a is None:
        raise HTTPException(404, "Analizė nerasta")
    return a


def register(app, current_user, load, pdir, save, public, max_upload, ai=None, **_):
    @app.post("/api/projects/{pid}/analyses/{aid}/stats")
    def analysis_stats(pid: str, aid: str, files: List[UploadFile] = File(...), user=Depends(current_user)):
        """Statistikos ekrano nuotraukos (1–4) -> tikri video rezultatai prie analizės."""
        a = _analysis(load(user, pid), aid)
        client = ai(user) if ai else None
        if client is None:
            raise HTTPException(400, "Statistikos skaitymas – Premium plane.")
        if not 1 <= len(files) <= analyzer.STATS_MAX_IMAGES:
            raise HTTPException(400, f"Įkelkite 1–{analyzer.STATS_MAX_IMAGES} ekrano nuotraukas")
        images = []
        for f in files:
            data = f.file.read(STATS_MAX_BYTES + 1)
            if len(data) > STATS_MAX_BYTES:
                raise HTTPException(413, "Nuotrauka per didelė (iki 10 MB)")
            try:
                images.append(analyzer.stats_image(data))
            except ValueError as e:
                raise HTTPException(400, str(e))
        with _busy_lock:
            if user["username"] in _busy:
                raise HTTPException(429, "Palaukite – ankstesnė statistika dar skaitoma.")
            _busy.add(user["username"])
        try:
            stats = analyzer.read_stats(client, images, a)
        except Exception:
            raise HTTPException(502, "Nepavyko perskaityti statistikos – pabandykite dar kartą.")
        finally:
            with _busy_lock:
                _busy.discard(user["username"])
        if not any(stats.get(k) is not None for k in analyzer.COUNTS + ("avg_watch_s", "full_watch_pct")):
            raise HTTPException(400, "Nuotraukose neradau statistikos skaičių – įkelkite „Insights“ / „Analytics“ ekraną.")
        proj = load(user, pid)
        a = _analysis(proj, aid)
        a["stats"] = dict(stats, at=time.time())
        save(user, proj)
        return a

    @app.delete("/api/projects/{pid}/analyses/{aid}/stats")
    def analysis_stats_delete(pid: str, aid: str, user=Depends(current_user)):
        proj = load(user, pid)
        a = _analysis(proj, aid)
        a.pop("stats", None)
        save(user, proj)
        return a
