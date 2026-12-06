"""🪟 „Fonas viršuje“: nustatymai, sandūra (persidengimas, šešėlis), kartojamas fonas, keli klipai,
peržiūra = eksportas, atmintis ilgame video, savininkas / kitas vartotojas."""
import os
import subprocess
import sys
import tempfile

import numpy as np
import pytest

import engine
import splitbg
import video_editor
from conftest import ff, new_project, upload, wait_job

W, H, FPS = 360, 640, 30


def frame(path, t, w=W, h=H):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", path, "-frames:v", "1", "-vf",
                          f"scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(h, w, 3).astype(int)


@pytest.fixture(scope="module")
def mats():
    d = tempfile.mkdtemp()
    m = {"main": os.path.join(d, "main.mp4"), "img": os.path.join(d, "bg.jpg"), "vid": os.path.join(d, "bg.mp4")}
    # apačia – vienoda mėlyna su tonu, viršus – oranžinė nuotrauka arba 1 s video su skaitikliu
    ff("-f", "lavfi", "-i", f"color=c=0x2040c0:s={W}x{H}:r={FPS}:d=4", "-f", "lavfi", "-i", "sine=frequency=440:d=4",
       "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", m["main"])
    ff("-f", "lavfi", "-i", "color=c=0xe08020:s=800x500", "-frames:v", "1", m["img"])
    ff("-f", "lavfi", "-i", "testsrc2=s=640x360:r=30:d=1", "-f", "lavfi", "-i", "sine=frequency=900:d=1",
       "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", m["vid"])
    return m


def compose(mats, tmp_path, kind="image", **kw):
    cfg = dict(splitbg.clean(dict({"on": True, "file": "topbg_0123456789ab." + ("jpg" if kind == "image" else "mp4")},
                                  **kw)))
    out = str(tmp_path / f"o_{kind}_{len(os.listdir(tmp_path))}.mp4")
    splitbg.compose(mats["main"], mats["img" if kind == "image" else "vid"], cfg, out, W, H, FPS, str(tmp_path))
    return out, splitbg.geometry(cfg, W, H)


# ---------- nustatymai ir geometrija ----------
def test_clean_and_geometry():
    c = splitbg.clean({"on": True, "file": "../../etc/passwd", "split": 9, "feather": -1, "shadow": "x"})
    assert not c["on"] and c["file"] == "" and c["split"] == 0.8 and c["feather"] == 0.0 and c["shadow"] == 0.6
    assert splitbg.clean({"on": True, "file": "topbg_0123456789ab.mp4"})["kind"] == "video"
    assert splitbg.clean({"on": True, "file": "topbg_0123456789AB.jpg"})["on"] is False
    g = splitbg.geometry(splitbg.clean({"split": 0.5, "feather": 0.12}), 1080, 1920)
    assert g["top_h"] - g["bot_y0"] == g["feather"] == 230 and g["bot_y0"] + g["bot_h"] == 1920
    assert abs(g["seam"] - 960) <= 2 and g["shadow_y0"] < 960 < g["shadow_y0"] + g["shadow_h"]
    s = engine.settings_with_defaults({"split_bg": {"on": True, "file": "topbg_0123456789ab.jpg", "bot_y": 3}})
    assert s["split_bg"]["on"] and s["split_bg"]["bot_y"] == 1.0
    assert engine.settings_with_defaults({})["split_bg"]["on"] is False
    assert splitbg.resolve(s["split_bg"], "/nera", "9:16") is None              # failo nėra – įprastas kadras


# ---------- sandūra ----------
def test_layers_overlap_with_soft_seam_and_shadow(mats, tmp_path):
    out, g = compose(mats, tmp_path, shadow=0.0, feather=0.15)
    info = video_editor.probe(out)
    assert (info["width"], info["height"]) == (W, H) and abs(info["duration"] - 4) < 0.1
    f = frame(out, 1.0)
    col = f[:, W // 2].astype(float)
    top, bot = col[10], col[H - 10]
    assert np.abs(top - (224, 128, 32)).max() < 20 and np.abs(bot - (32, 64, 192)).max() < 20
    seam = col[g["bot_y0"]:g["top_h"]]
    k = (seam[:, 0] - bot[0]) / (top[0] - bot[0])                               # viršaus dalis persidengime
    assert k[0] > 0.85 and k[-1] < 0.15 and np.all(np.diff(k) < 0.08)          # be šešėlio – švelnus susiliejimas
    assert np.abs(np.diff(col, axis=0)).max() < 20                              # jokios ryškios horizontalios juostos
    dark, gd = compose(mats, tmp_path, shadow=1.0, feather=0.15)
    d = frame(dark, 1.0)[:, W // 2].astype(float)
    y = int(gd["seam"])
    assert d[y].sum() < col[y].sum() - 60                                       # šešėlis sandūroje
    assert np.abs(d[5] - col[5]).max() < 6 and np.abs(d[H - 5] - col[H - 5]).max() < 6   # toliau – nėra
    assert np.abs(np.diff(d, axis=0)).max() < 20


def test_short_background_video_loops_silently(mats, tmp_path):
    out, g = compose(mats, tmp_path, kind="video", feather=0.1)
    streams = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,duration", "-of", "csv=p=0",
                              out], capture_output=True, text=True).stdout.split()
    assert sorted(s.split(",")[0] for s in streams) == ["audio", "video"]       # vienas garsas – pagrindinio video
    assert all(abs(float(s.split(",")[1]) - 4) < 0.1 for s in streams)
    a, b, c = frame(out, 0.5), frame(out, 1.5), frame(out, 2.5)                 # tas pats foninio video kadras
    top = slice(0, g["bot_y0"] - 4)
    assert np.abs(a[top] - b[top]).mean() < 4 and np.abs(a[top] - c[top]).mean() < 4
    assert np.abs(a[top] - frame(out, 0.9)[top]).mean() > 4                     # o per sekundę jis juda
    pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", out, "-f", "s16le", "-ac", "1", "-ar", "8000", "-"],
                         capture_output=True).stdout
    spec = np.abs(np.fft.rfft(np.frombuffer(pcm, "<i2")[:8000].astype(float)))
    assert spec[440] > 20 * spec[900]                                           # foninio video garso nėra


# ---------- atmintis ----------
def test_long_video_memory(tmp_path, mats):
    long_ = str(tmp_path / "long.mp4")
    ff("-f", "lavfi", "-i", "testsrc2=s=540x960:r=30:d=90", "-f", "lavfi", "-i", "sine=d=90", "-shortest",
       "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", long_)
    cfg = dict(splitbg.clean({"on": True, "file": "topbg_0123456789ab.mp4"}))
    code = ("import resource, sys, splitbg; c = eval(sys.argv[5]);"
            "splitbg.compose(sys.argv[1], sys.argv[2], c, sys.argv[3], 540, 960, 30, sys.argv[4]);"
            "print(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss // 1024)")
    r = subprocess.run([sys.executable, "-c", code, long_, mats["vid"], str(tmp_path / "o.mp4"), str(tmp_path),
                        repr(cfg)], capture_output=True, text=True, check=True,
                       env=dict(os.environ, PYTHONPATH=os.path.dirname(engine.__file__)))
    assert int(r.stdout.split()[-1]) < 700, r.stdout
    assert abs(video_editor.probe(str(tmp_path / "o.mp4"))["duration"] - 90) < 0.3


# ---------- API: visas kelias ir teisės ----------
def _two_clips(tmp_path):
    a, b = str(tmp_path / "a.mp4"), str(tmp_path / "b.mp4")
    for p, col, fq in ((a, "0xc03030", 300), (b, "0x30c030", 500)):
        ff("-f", "lavfi", "-i", f"color=c={col}:s={W}x{H}:r=25:d=3", "-f", "lavfi", "-i", f"sine=frequency={fq}:d=3",
           "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", p)
    return a, b


def test_owner_split_layout_two_clips_preview_equals_export(client, make_user, mats, tmp_path):
    _, h = make_user("basic")
    pid = new_project(client, h)
    for p in _two_clips(tmp_path):
        upload(client, h, pid, p)
    with open(mats["img"], "rb") as f:
        r = client.post(f"/api/projects/{pid}/split_bg", files={"file": ("fonas.jpg", f)}, headers=h)
    assert r.status_code == 200, r.text
    sb = r.json()["settings"]["split_bg"]
    assert sb["on"] and sb["kind"] == "image" and sb["file"].startswith("topbg_")
    assert client.get(f"/api/projects/{pid}/files/{sb['file']}", headers=h).status_code == 200
    r = client.put(f"/api/projects/{pid}/settings", json={"settings": {
        # be viso kadro judesio efektų (lėtas priartėjimas, žodžių „įšokimai“) – tikrinamas tik pats fonas
        "all_formats": False, "effects": [], "punch": False, "subtitle_text": "Labas. Čia mano fonas viršuje ir du klipai.",
        "split_bg": dict(sb, split=0.45, feather=0.14, shadow=0.7, bot_y=0.4)}}, headers=h)
    assert r.json()["settings"]["split_bg"]["split"] == 0.45                     # išsaugota projekte
    st = wait_job(client, h, client.post(f"/api/projects/{pid}/render", json={"quick": True}, headers=h).json(), 400)
    assert st["status"] == "done", st
    st = wait_job(client, h, client.post(f"/api/projects/{pid}/render", json={"quick": False}, headers=h).json(), 600)
    assert st["status"] == "done", st
    a, b = str(tmp_path / "p.mp4"), str(tmp_path / "f.mp4")
    open(a, "wb").write(client.get(f"/api/projects/{pid}/files/preview.mp4", headers=h).content)
    open(b, "wb").write(client.get(f"/api/projects/{pid}/files/reels.mp4", headers=h).content)
    g = splitbg.geometry(splitbg.clean(dict(sb, split=0.45, feather=0.14)), 90, 160)
    dur = video_editor.probe(b)["duration"]
    for p in (a, b):
        ts = np.arange(0.3, dur - 0.3, 0.1)
        fr = [frame(p, t, 90, 160) for t in ts]
        tops = [f[2:g["bot_y0"] - 2] for f in fr]
        bots = [f[g["top_h"] + 4:] for f in fr]
        orange = lambda x: (lambda r, g, b: r > 1.4 * g > 2.5 * b + 20)(*x.mean(axis=(0, 1)))  # noqa: E731
        assert orange(tops[0]), p                                                   # viršuje – fonas nuo pradžios
        reds = [bt[..., 0].mean() > bt[..., 1].mean() for bt in bots]
        assert reds[0] and not reds[-1], p                                          # apačioje – abu klipai
        cut = reds.index(False)
        jumps = [np.abs(tops[i] - tops[i - 1]).mean() for i in range(1, len(tops))]
        assert max(jumps) < 3 and jumps[cut - 1] < 3, (p, max(jumps))              # fonas tęsiasi be šuolio
        assert orange(tops[-1]), p                                                  # iki paskutinio kadro
    for t in (0.6, dur / 2, dur - 0.6):
        diff = np.abs(frame(a, t, 90, 160) - frame(b, t, 90, 160)).mean()
        assert diff < 12, (t, diff)                                                 # peržiūra = eksportas


def test_video_background_upload_and_remove(client, make_user, mats):
    _, h = make_user("basic")
    pid = new_project(client, h)
    with open(mats["vid"], "rb") as f:
        r = client.post(f"/api/projects/{pid}/split_bg", files={"file": ("klipas.mov", f)}, headers=h)
    assert r.status_code == 200, r.text
    sb = r.json()["settings"]["split_bg"]
    assert sb["kind"] == "video" and sb["file"].endswith(".mp4")
    vid = client.get(f"/api/projects/{pid}/files/{sb['file']}", headers=h)
    assert vid.status_code == 200 and vid.headers["content-type"] == "video/mp4"
    r = client.post(f"/api/projects/{pid}/split_bg", files={"file": ("x.jpg", b"ne paveikslas")}, headers=h)
    assert r.status_code == 400 and "nuotrauką" in r.json()["detail"]
    r = client.delete(f"/api/projects/{pid}/split_bg", headers=h)
    assert r.json()["settings"]["split_bg"]["on"] is False
    assert client.get(f"/api/projects/{pid}/files/{sb['file']}", headers=h).status_code == 404   # failas ištrintas


def test_other_user_cannot_upload_change_or_see_background(client, make_user, mats):
    _, ha = make_user("basic")
    _, hb = make_user("basic")
    pid = new_project(client, ha)
    with open(mats["img"], "rb") as f:
        sb = client.post(f"/api/projects/{pid}/split_bg", files={"file": ("a.jpg", f)}, headers=ha).json()["settings"]["split_bg"]
    with open(mats["img"], "rb") as f:
        assert client.post(f"/api/projects/{pid}/split_bg", files={"file": ("a.jpg", f)}).status_code == 401
    with open(mats["img"], "rb") as f:
        assert client.post(f"/api/projects/{pid}/split_bg", files={"file": ("a.jpg", f)}, headers=hb).status_code == 404
    assert client.delete(f"/api/projects/{pid}/split_bg", headers=hb).status_code == 404
    assert client.get(f"/api/projects/{pid}/files/{sb['file']}", headers=hb).status_code == 404
    assert client.get(f"/api/projects/{pid}/files/topbg_../../x.jpg", headers=ha).status_code == 404
    r = client.put(f"/api/projects/{pid}/settings", json={"settings": {"split_bg": {
        "on": True, "file": "../../../etc/passwd"}}}, headers=ha)
    assert r.json()["settings"]["split_bg"]["file"] == "" and not r.json()["settings"]["split_bg"]["on"]
    assert client.get(f"/api/projects/{pid}", headers=ha).json()["settings"]["split_bg"]["on"] is False
