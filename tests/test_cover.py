"""🖼 Viršelio pasirinkimas: kadras, sava nuotrauka, tekstas; išlieka perkūrus video; svetimam – draudžiama."""
import io
import os

import numpy as np
import server as srv
from conftest import new_project, upload, wait_job
from PIL import Image

cover_routes = srv.cover_routes  # tas pats modulis kaip serveryje (api.cover_routes)


def _img(content):
    return np.asarray(Image.open(io.BytesIO(content)).convert("RGB"), dtype=float)


def test_fit_keeps_size_and_blurs_other_proportions():
    tall = Image.new("RGB", (540, 960), (200, 30, 30))
    wide = cover_routes.fit(tall, 1280, 720)
    assert wide.size == (1280, 720)
    a = np.asarray(wide, dtype=float)
    assert abs(a[360, 640] - [200, 30, 30]).sum() < 10                  # kadras per vidurį – neapkarpytas
    assert cover_routes.fit(tall, 1080, 1920).size == (1080, 1920)
    assert cover_routes.clean({"t": -3, "text": "  A\nB  "}) == {"t": 0.0, "text": "A B", "photo": False}
    assert cover_routes.clean({}) is None and cover_routes.clean("x") is None


def test_owner_picks_frame_photo_and_text(client, make_user, media):
    name, h = make_user("basic")
    pid = new_project(client, h)
    upload(client, h, pid, media["portrait"])
    client.put(f"/api/projects/{pid}/settings", json={"settings": {"all_formats": False, "hook": "Kabliukas"}},
               headers=h)
    base = f"/api/projects/{pid}/cover"
    assert client.put(base, json={"t": 1}, headers=h).status_code == 400            # dar nėra galutinio video
    st = wait_job(client, h, client.post(f"/api/projects/{pid}/render", json={"quick": False}, headers=h).json(), 600)
    assert st["status"] == "done", st
    auto = client.get(f"/api/projects/{pid}/files/cover.jpg", headers=h).content

    s = client.get(base, headers=h).json()
    assert s["duration"] > 1 and s["t"] is None and s["hook"] == "Kabliukas" and not s["has_photo"]
    fr = client.get(f"{base}/frame?t=1.2", headers=h)
    assert fr.status_code == 200 and fr.headers["content-type"] == "image/jpeg"
    assert Image.open(io.BytesIO(fr.content)).width == cover_routes.PREVIEW_W

    r = client.put(base, json={"t": 2.5, "text": ""}, headers=h)                       # kitas kadras, be teksto
    assert r.status_code == 200, r.text
    fin = r.json()["project"]["outputs"]["final"]
    assert fin["cover_at"] and r.json()["cover"]["t"] == 2.5 and r.json()["cover"]["text"] == ""
    frame = client.get(f"/api/projects/{pid}/files/cover.jpg", headers=h).content
    assert frame != auto and Image.open(io.BytesIO(frame)).size == (1080, 1920)

    assert client.post(f"{base}/photo", files={"file": ("x.jpg", b"ne nuotrauka")}, headers=h).status_code == 400
    with open(media["image"], "rb") as f:
        assert client.post(f"{base}/photo", files={"file": ("../../x.jpg", f)}, headers=h).json()["has_photo"]
    assert not os.path.exists(os.path.join(srv._pdir({"username": name}, pid), "..", "x.jpg"))
    r = client.put(base, json={"use_photo": True, "text": "Mano viršelis"}, headers=h)
    assert r.status_code == 200, r.text
    photo = client.get(f"/api/projects/{pid}/files/cover.jpg", headers=h).content
    assert np.abs(_img(photo) - _img(frame)).mean() > 8                             # tikrai kitas vaizdas

    # perkūrus video pasirinktas viršelis išlieka
    st = wait_job(client, h, client.post(f"/api/projects/{pid}/render", json={"quick": False}, headers=h).json(), 600)
    assert st["status"] == "done", st
    again = client.get(f"/api/projects/{pid}/files/cover.jpg", headers=h).content
    assert np.abs(_img(again) - _img(photo)).mean() < 4
    assert client.get(base, headers=h).json()["photo"]


def test_other_user_cannot_touch_cover(client, make_user, media):
    _, h = make_user("basic")
    pid = new_project(client, h)
    _, h2 = make_user("basic")
    base = f"/api/projects/{pid}/cover"
    assert client.get(base, headers=h2).status_code == 404
    assert client.get(f"{base}/frame?t=1", headers=h2).status_code == 404
    assert client.put(base, json={"t": 1}, headers=h2).status_code == 404
    with open(media["image"], "rb") as f:
        assert client.post(f"{base}/photo", files={"file": ("p.jpg", f)}, headers=h2).status_code == 404
    assert client.put(base, json={"use_photo": True}, headers=h).status_code == 400   # dar nėra video


def test_cover_busy_returns_429(client, make_user):
    name, h = make_user("basic")
    pid = new_project(client, h)
    srv._load({"username": name}, pid)
    cover_routes._busy.add(name)
    try:
        p = srv._load({"username": name}, pid)
        p["outputs"]["final"] = {"file": "reels.mp4", "at": 1, "duration": 3}
        srv._save({"username": name}, p)
        r = client.put(f"/api/projects/{pid}/cover", json={"t": 1}, headers=h)
        assert r.status_code == 429, r.text
    finally:
        cover_routes._busy.discard(name)
