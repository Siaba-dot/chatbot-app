"""Atsisiunčiamas visada naujausias video – ne sena naršyklės talpyklos kopija."""
import glob
import os
import re

import server as srv
from conftest import new_project

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_download_is_not_cached_and_returns_new_render(client, make_user):
    name, h = make_user()
    pid = new_project(client, h)
    path = os.path.join(srv._pdir({"username": name}, pid), "reels.mp4")
    open(path, "wb").write(b"senas montazas")
    r = client.get(f"/api/projects/{pid}/files/reels.mp4?download=1", headers=h)
    assert r.status_code == 200 and r.content == b"senas montazas"
    assert r.headers["cache-control"] == "no-cache"                    # naršyklė privalo pasitikrinti
    open(path, "wb").write(b"naujas montazas")                         # perkurtas tuo pačiu vardu
    r = client.get(f"/api/projects/{pid}/files/reels.mp4?download=1",
                   headers=dict(h, **{"If-None-Match": r.headers["etag"]}))     # sena kopija nebetinka
    assert r.status_code == 200 and r.content == b"naujas montazas"
    # svetimas vartotojas šio failo negauna
    _, h2 = make_user()
    assert client.get(f"/api/projects/{pid}/files/reels.mp4?download=1", headers=h2).status_code == 404


def test_web_download_links_carry_version():
    # atsisiuntimo nuorodos dabar ir studijos eksporto skydelyje (web/src/studio/ExportPanel.jsx) – tikrinamos visos
    files = glob.glob(os.path.join(ROOT, "web", "src", "**", "*.jsx"), recursive=True)
    src = "\n".join(open(f, encoding="utf-8").read() for f in files)
    links = re.findall(r'"&download=1[^)]*\)', src)
    assert links and all("&v=" in x for x in links), links
