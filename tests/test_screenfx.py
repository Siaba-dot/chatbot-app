"""📺 3D ekrano efektai: piešimas 9:16 klipe, trukmė, nustatymai, atmintis, peržiūra = eksportas, savininkas / kitas."""
import os
import subprocess
import sys
import tempfile

import numpy as np
import pytest

import engine
import fxpack
import officefx
import screenfx
import video_editor
from conftest import ff, new_project, upload, wait_job

W, H, FPS = 360, 640, 30
CLIP_KINDS = [k for k in screenfx.KINDS if k != officefx.KIND]   # 📊 ilgas pokalbio efektas – test_officefx.py


def frame(path, t, w=W, h=H):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", path, "-frames:v", "1", "-vf",
                          f"scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(h, w, 3).astype(int)


@pytest.fixture(scope="module")
def src():
    p = os.path.join(tempfile.mkdtemp(), "v.mp4")
    ff("-f", "lavfi", "-i", f"testsrc2=s={W}x{H}:r={FPS}:d=5", "-c:v", "libx264", "-pix_fmt", "yuv420p", p)
    return p


# ---------- piešimas ----------
@pytest.mark.parametrize("kind", CLIP_KINDS)
def test_effect_moves_and_returns_to_full_screen(tmp_path, src, kind):
    out = str(tmp_path / "o.mp4")
    screenfx.render(src, 1.0, {"kind": kind, "dur": 1.5}, out, W, H, FPS)
    info = video_editor.probe(out)
    assert abs(info["duration"] - 1.5) < 0.1 and (info["width"], info["height"]) == (W, H)
    first, mid, last = frame(out, 0.0), frame(out, 0.6), frame(out, 1.45)
    assert np.abs(first - frame(src, 1.0)).mean() < 6                 # pradžia – originalus kadras (be šuolio)
    assert np.abs(last - frame(src, 1.0 + 1.5 - 1 / FPS)).mean() < 10  # pabaiga – vėl pilnas ekranas
    assert np.abs(mid - frame(src, 1.6)).mean() > (3 if kind == "glasspass" else 8)  # viduryje – efektas matomas
    if kind in ("tvscreen", "cardspin", "filmcurve"):
        assert mid[3, 3].max() < 70                                      # kampe – tamsus rėmas / fonas


def test_glass_bends_image_behind_pane(tmp_path, src):
    out = str(tmp_path / "g.mp4")
    screenfx.render(src, 1.0, {"kind": "glasspass", "dur": 1.2}, out, W, H, FPS)
    diff = np.abs(frame(out, 0.6) - frame(src, 1.6)).mean(axis=(0, 2))
    assert diff.max() > 15 and (diff < 4).sum() > W * 0.2     # dalis kadro po stiklu pasikeitė, kita – ne


def test_settings_options_and_sounds():
    s = engine.settings_with_defaults({"fx_items": [
        {"kind": "cardspin", "t": 3, "dur": 99}, {"kind": "tvscreen", "t": 1}, {"kind": "../x", "t": 1}],
        "gfx_kinds": ["tvscreen"]})
    assert [(i["kind"], i.get("dur")) for i in s["fx_items"]] == [("tvscreen", None), ("cardspin", 6.0)]
    assert s["gfx_kinds"] == []                               # vieta parenkama tik rankomis
    o = engine.options()
    assert o["screen_fx"]["kinds"] == list(screenfx.KINDS) and all(o["gfx"][k] for k in screenfx.KINDS)
    assert set(screenfx.KINDS) <= set(o["timeline_fx"]) and set(screenfx.KINDS) <= set(fxpack.SPIN_KINDS)
    assert fxpack.sfx_events([{"kind": "glasspass", "t": 2.0}])
    for k in screenfx.KINDS:
        assert os.path.exists(os.path.join(os.path.dirname(engine.__file__), "web", "public", "fx3d", f"{k}.mp4"))


def test_late_effects_in_long_video_memory(tmp_path):
    """Visi keturi efektai 80-ą sekundę 90 s video: atmintis nepriklauso nuo vietos ir trukmės (serveryje 4 GB)."""
    long_ = str(tmp_path / "long.mp4")
    ff("-f", "lavfi", "-i", "testsrc2=s=540x960:r=30:d=90", "-c:v", "libx264", "-preset", "ultrafast",
       "-pix_fmt", "yuv420p", long_)
    items = repr([{"kind": k, "t": 78.0 + i * 0.5, "dur": 4.0} for i, k in enumerate(CLIP_KINDS)])
    code = ("import resource, sys; sys.path.insert(0, sys.argv[1]); import fxpack;"
            f"fxpack.apply_spins(sys.argv[2], {items}, sys.argv[3], 540, 960, 30, sys.argv[4]);"
            "hwm = [l for l in open('/proc/self/status') if l.startswith('VmHWM')][0].split()[1];"
            "print(int(hwm) // 1024, resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss // 1024)")
    out = subprocess.run([sys.executable, "-c", code, os.path.dirname(engine.__file__), long_,
                          str(tmp_path / "out.mp4"), str(tmp_path)], capture_output=True, text=True, check=True)
    py_mb, ch_mb = (int(x) for x in out.stdout.split()[-2:])
    assert py_mb < 500 and ch_mb < 700, out.stdout
    assert abs(video_editor.probe(str(tmp_path / "out.mp4"))["duration"] - 90) < 0.3


# ---------- API: visas kelias ir teisės ----------
def test_owner_previews_applies_and_exports_same_as_preview(client, make_user, tmp_path):
    """9:16 klipas su visais keturiais efektais: peržiūra ir eksportas sutampa efekto pradžioje, viduryje ir gale;
    garsas tokio pat ilgio kaip vaizdas (balsas sinchronizuotas)."""
    clip = str(tmp_path / "talk.mp4")
    ff("-f", "lavfi", "-i", f"testsrc2=size={W}x{H}:rate=25:duration=12", "-f", "lavfi", "-i",
       "sine=frequency=300:duration=12", "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", clip)
    _, h = make_user("basic")
    pid = new_project(client, h)
    upload(client, h, pid, clip)
    client.put(f"/api/projects/{pid}/settings", json={"settings": {
        "all_formats": False, "subtitle_text": "Labas. Šiandien parodysiu keturis efektus."}}, headers=h)
    st = wait_job(client, h, client.post(f"/api/projects/{pid}/render", json={"quick": True}, headers=h).json(), 400)
    assert st["status"] == "done", st
    st = wait_job(client, h, client.post(f"/api/projects/{pid}/fx_preview", json={
        "kind": "filmcurve", "t": 2.0, "item": {"dur": 1.6}}, headers=h).json(), 300)
    assert st["status"] == "done", st
    assert st["result"]["item"]["dur"] == 1.6
    assert client.get(f"/api/projects/{pid}/files/{st['result']['file']}", headers=h).status_code == 200
    items = [{"id": f"s{i}", "kind": k, "t": 0.4 + i * 2.6, "dur": 1.8} for i, k in enumerate(CLIP_KINDS)]
    client.put(f"/api/projects/{pid}/settings", json={"settings": {"fx_items": items}}, headers=h)
    st = wait_job(client, h, client.post(f"/api/projects/{pid}/render", json={"quick": True}, headers=h).json(), 400)
    assert st["status"] == "done", st
    st2 = wait_job(client, h, client.post(f"/api/projects/{pid}/render", json={"quick": False}, headers=h).json(), 600)
    assert st2["status"] == "done", st2
    a, b = str(tmp_path / "p.mp4"), str(tmp_path / "f.mp4")
    open(a, "wb").write(client.get(f"/api/projects/{pid}/files/preview.mp4", headers=h).content)
    open(b, "wb").write(client.get(f"/api/projects/{pid}/files/reels.mp4", headers=h).content)
    for p in (a, b):
        streams = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,duration", "-of",
                                  "csv=p=0", p], capture_output=True, text=True).stdout.split()
        durs = {s.split(",")[0]: float(s.split(",")[1]) for s in streams}
        assert abs(durs["video"] - durs["audio"]) < 0.2, streams
    for it in items:
        for part in (0.05, 0.5, 0.95):
            tm = it["t"] + part * it["dur"]
            diff = np.abs(frame(a, tm, 90, 160) - frame(b, tm, 90, 160)).mean()
            assert diff < 22, (it["kind"], part, diff)
        mid = frame(a, it["t"] + 0.5 * it["dur"], 90, 160)
        if it["kind"] != "glasspass":
            assert mid[80, 1].max() < 80, it["kind"]              # kairysis kraštas – rėmas / fonas (efektas yra)


def test_other_user_cannot_preview_or_change_effects(client, make_user, media):
    _, ha = make_user("basic")
    _, hb = make_user("basic")
    pid = new_project(client, ha)
    upload(client, ha, pid, media["portrait"])
    body = {"kind": "cardspin", "t": 0.5, "item": {"dur": 1.0}}
    assert client.post(f"/api/projects/{pid}/fx_preview", json=body).status_code == 401
    assert client.post(f"/api/projects/{pid}/fx_preview", json=body, headers=hb).status_code == 404
    r = client.put(f"/api/projects/{pid}/settings", json={"settings": {"fx_items": [
        {"kind": "tvscreen", "t": 0.5}]}}, headers=hb)
    assert r.status_code == 404
    assert client.get(f"/api/projects/{pid}", headers=ha).json()["settings"]["fx_items"] == []
    bad = client.post(f"/api/projects/{pid}/fx_preview", json=dict(body, kind="../tvscreen"), headers=ha)
    assert bad.status_code == 400


def test_film_strip_has_projector_sound_while_scrolling(tmp_path):
    """🎞 Kino juosta: projektoriaus spragsėjimai visą slinkimo laiką – tankiausi, kai juosta greičiausia."""
    ev = screenfx.sfx({"kind": "filmcurve"}, 10.0, 2.4)
    clicks = [t for t, k in ev if k == "projector"]
    assert len(clicks) >= 40
    a, span, _ = screenfx.FILM_SCROLL
    assert 10.0 + a * 2.4 <= clicks[0] and clicks[-1] <= 10.0 + (a + span) * 2.4     # tik kol juosta slenka
    gaps = np.diff(clicks)
    assert gaps[len(gaps) // 2] < gaps[0] / 2 and gaps[len(gaps) // 2] < gaps[-1] / 2  # greitėja ir lėtėja
    wav = fxpack.sfx_wav(ev, str(tmp_path / "s.wav"))
    import wave
    with wave.open(wav) as w:
        y = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float)
    mid = y[int(11.2 * 44100):int(11.4 * 44100)]
    assert 300 < np.abs(mid).mean() and np.abs(y).max() < 32767 * 0.5               # girdisi, bet tyliai
