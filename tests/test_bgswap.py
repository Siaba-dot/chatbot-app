"""🖼 Kokybiškas fono keitimas serveryje: veikimas, teisės, limitai ir atmintis.

Tikras modelis (RVM) testuose nenaudojamas – jį imituoja fake_matting.FakeMatting.
"""
import io
import os
import subprocess
import sys
import time

import numpy as np
import pytest

import bgswap
import server as srv
from conftest import ff, new_project, upload, wait_job
from fake_matting import FakeMatting


@pytest.fixture()
def fake_model(monkeypatch):
    monkeypatch.setattr(bgswap, "_session", FakeMatting())
    monkeypatch.setattr(bgswap, "available", lambda: True)


def pixel(path, x, y, t=1.0):
    info = bgswap.video_editor.probe(path)
    w, h = info["width"], info["height"]
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", path, "-frames:v", "1", "-f", "rawvideo",
                          "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(h, w, 3)[int(y * h), int(x * w)].astype(int)


# ---------- veikimas ----------
@pytest.mark.parametrize("bg", ["white", "kavine", "blur"])
def test_replace_keeps_person_changes_background(tmp_path, media, fake_model, bg):
    out = str(tmp_path / "out.mp4")
    bgswap.replace(media["portrait"], out, bg)
    src, dst = bgswap.video_editor.probe(media["portrait"]), bgswap.video_editor.probe(out)
    assert abs(dst["duration"] - src["duration"]) < 0.25 and dst["width"] == 360
    streams = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type", "-of", "csv=p=0", out],
                             capture_output=True, text=True).stdout.split()
    assert "audio" in streams                                              # garsas išlieka
    center_src, center_dst = pixel(media["portrait"], 0.5, 0.5), pixel(out, 0.5, 0.5)
    assert np.abs(center_src - center_dst).sum() < 40                       # žmogus – nepakeistas
    if bg == "white":
        assert np.abs(pixel(out, 0.03, 0.03) - [247, 245, 242]).sum() < 40   # kampas – naujas fonas


def test_own_photo_background(tmp_path, media, fake_model):
    own = str(tmp_path / "own.jpg")
    ff("-f", "lavfi", "-i", "color=c=0x2060c0:s=300x500", "-frames:v", "1", own)
    out = str(tmp_path / "out.mp4")
    bgswap.replace(media["portrait"], out, "own", own)
    assert np.abs(pixel(out, 0.03, 0.03) - [32, 96, 192]).sum() < 45


def test_unknown_background_rejected(tmp_path, media, fake_model):
    with pytest.raises(ValueError):
        bgswap.replace(media["portrait"], str(tmp_path / "o.mp4"), "../../etc/passwd")
    with pytest.raises(ValueError):
        bgswap.replace(media["portrait"], str(tmp_path / "o.mp4"), "own", None)


def test_backgrounds_match_browser_list():
    js = open(os.path.join(bgswap.ROOT, "web", "src", "background.js"), encoding="utf-8").read()
    for bg_id, (kind, value) in bgswap.BACKGROUNDS.items():
        assert f'"{bg_id}"' in js, bg_id
        if kind == "image":
            assert os.path.exists(os.path.join(bgswap.BG_DIR, value))
        if kind == "solid":
            assert value in js


# ---------- API: savininkas ir kitas vartotojas ----------
def test_owner_replaces_and_reverts_background(client, make_user, media, fake_model):
    _, h = make_user("basic")
    pid = new_project(client, h)
    cid = upload(client, h, pid, media["portrait"])["clips"][0]["id"]
    r = client.post(f"/api/projects/{pid}/clips/{cid}/background", data={"bg": "white"}, headers=h)
    assert r.status_code == 200, r.text
    assert wait_job(client, h, r.json())["status"] == "done"
    p = client.get(f"/api/projects/{pid}", headers=h).json()
    clip = p["clips"][0]
    assert clip["background"] == "white" and "orig_path" not in clip and "path" not in clip  # be vidinių kelių
    assert client.get(f"/api/projects/{pid}/clips/{cid}/thumb", headers=h).status_code == 200
    r = client.delete(f"/api/projects/{pid}/clips/{cid}/background", headers=h)
    assert r.status_code == 200 and "background" not in r.json()["clips"][0]
    assert client.delete(f"/api/projects/{pid}/clips/{cid}/background", headers=h).status_code == 400


def test_own_photo_via_api_and_bad_file(client, make_user, media, fake_model):
    _, h = make_user("basic")
    pid = new_project(client, h)
    cid = upload(client, h, pid, media["portrait"])["clips"][0]["id"]
    url = f"/api/projects/{pid}/clips/{cid}/background"
    bad = client.post(url, data={"bg": "own"}, files={"file": ("x.jpg", io.BytesIO(b"<?php echo 1; ?>"))}, headers=h)
    assert bad.status_code == 400
    assert client.post(url, data={"bg": "own"}, headers=h).status_code == 400
    with open(media["image"], "rb") as f:
        r = client.post(url, data={"bg": "own"}, files={"file": ("../../evil.jpg", f)}, headers=h)
    assert r.status_code == 200, r.text
    assert wait_job(client, h, r.json())["status"] == "done"
    names = os.listdir(srv._pdir({"username": srv._jobs[r.json()["id"]]["user"]}, pid))
    assert f"bg_{cid}.jpg" in names and not any("evil" in n for n in names)  # vardas – tik serverio


def test_other_user_cannot_change_background(client, make_user, media, fake_model):
    _, ha = make_user("basic")
    _, hb = make_user("basic")
    pid = new_project(client, ha)
    cid = upload(client, ha, pid, media["portrait"])["clips"][0]["id"]
    assert client.post(f"/api/projects/{pid}/clips/{cid}/background", data={"bg": "white"},
                       headers=hb).status_code == 404
    assert client.delete(f"/api/projects/{pid}/clips/{cid}/background", headers=hb).status_code == 404
    assert client.post(f"/api/projects/{pid}/clips/{cid}/background", data={"bg": "white"}).status_code == 401


def test_bad_background_and_missing_model(client, make_user, media, monkeypatch):
    _, h = make_user("basic")
    pid = new_project(client, h)
    cid = upload(client, h, pid, media["portrait"])["clips"][0]["id"]
    url = f"/api/projects/{pid}/clips/{cid}/background"
    monkeypatch.setattr(bgswap, "available", lambda: True)
    assert client.post(url, data={"bg": "../x"}, headers=h).status_code == 400
    monkeypatch.setattr(bgswap, "available", lambda: False)
    r = client.post(url, data={"bg": "white"}, headers=h)
    assert r.status_code == 400 and "neįdiegtas" in r.json()["detail"]


def test_one_background_job_per_user(client, make_user, media, fake_model):
    name, h = make_user("basic")
    pid = new_project(client, h)
    cid = upload(client, h, pid, media["portrait"])["clips"][0]["id"]
    srv._jobs["bgbusy000001"] = {"id": "bgbusy000001", "user": name, "project": pid, "kind": "background",
                                 "status": "running", "progress": 0.1, "message": "", "created": time.time(),
                                 "result": None}
    try:
        r = client.post(f"/api/projects/{pid}/clips/{cid}/background", data={"bg": "white"}, headers=h)
        assert r.status_code == 429
    finally:
        srv._jobs.pop("bgbusy000001", None)


def test_delete_clip_removes_both_files(client, make_user, media, fake_model):
    name, h = make_user("basic")
    pid = new_project(client, h)
    cid = upload(client, h, pid, media["portrait"])["clips"][0]["id"]
    r = client.post(f"/api/projects/{pid}/clips/{cid}/background", data={"bg": "grey"}, headers=h)
    assert wait_job(client, h, r.json())["status"] == "done"
    d = os.path.join(srv._pdir({"username": name}, pid), "clips")
    assert len([f for f in os.listdir(d) if f.endswith(".mp4") or f.endswith(".mkv")]) >= 2
    client.delete(f"/api/projects/{pid}/clips/{cid}", headers=h)
    assert not [f for f in os.listdir(d) if f.startswith(cid) and not f.endswith((".jpg", ".mp4.preview.mp4"))]


# ---------- atmintis: ilgas video ----------
def test_long_video_memory_stays_small(tmp_path):
    """90 s Full HD video: kadrai apdorojami po vieną – atmintis neauga su video ilgiu (serveryje 4 GB)."""
    src = str(tmp_path / "long.mp4")
    ff("-f", "lavfi", "-i", "testsrc2=s=1080x1920:r=30:d=90", "-f", "lavfi", "-i", "sine=f=200:d=90",
       "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", src)
    code = (
        # Matuojama be „didžiųjų puslapių“ (THP): kai kuriuose serveriuose jie išpučia RSS keliasdešimt kartų,
        # nors tikroji atmintis ta pati (serveryje – numatytasis „madvise“). Galioja ir ffmpeg procesams.
        "import ctypes; ctypes.CDLL(None).prctl(41, 1, 0, 0, 0);"
        "import resource, sys, time; sys.path.insert(0, sys.argv[1]); sys.path.insert(0, sys.argv[2]);"
        "import bgswap; from fake_matting import FakeMatting; bgswap._session = FakeMatting();"
        "t = time.time(); bgswap.replace(sys.argv[3], sys.argv[4], 'white');"
        "print(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024,"
        " resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss // 1024, round(time.time() - t))")
    out = subprocess.run([sys.executable, "-c", code, bgswap.ROOT, os.path.dirname(__file__), src,
                          str(tmp_path / "out.mp4")], capture_output=True, text=True, check=True).stdout.split()
    py_mb, ff_mb = int(out[-3]), int(out[-2])
    thp = open("/sys/kernel/mm/transparent_hugepage/enabled").read().strip() \
        if os.path.exists("/sys/kernel/mm/transparent_hugepage/enabled") else "?"
    assert py_mb < 700 and ff_mb < 500, (out, thp)   # be modelio; tikras modelis prideda ~300 MB (matuota)
    assert abs(bgswap.video_editor.probe(str(tmp_path / "out.mp4"))["duration"] - 90) < 0.5


def test_dockerfile_downloads_the_pinned_model():
    """Serveris atsisiunčia tą patį modelį, kurį tikrina bgswap (adresas ir kontrolinė suma)."""
    docker = open(os.path.join(bgswap.ROOT, "deploy", "Dockerfile"), encoding="utf-8").read()
    assert bgswap.MODEL_URL in docker and bgswap.MODEL_SHA256 in docker
    assert "REELS_MATTING_MODEL=/opt/models/" in docker
