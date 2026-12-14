"""✅ Patikra prieš publikuojant: tikri matavimai (garsumas, juodas kadras, tyla), taisyklės ir pataisymai,
pilna eiga (sukurtas video → patikra → pataisymas → pasenęs video), klaidos, jungiklis, našumas."""
import os
import time

import pytest

import preflight
import server as srv
from conftest import ff, new_project, upload, wait_job


def _ids(items, level=None):
    return {i["id"] for i in items if level is None or i["level"] == level}


@pytest.fixture(scope="module")
def files(tmp_path_factory):
    d = tmp_path_factory.mktemp("preflight")
    good, quiet, black = str(d / "good.mp4"), str(d / "quiet.mp4"), str(d / "black.mp4")
    ff("-f", "lavfi", "-i", "testsrc2=size=1080x1920:rate=30:duration=20", "-f", "lavfi", "-i",
       "aevalsrc=0.35*sin(2*PI*300*t)*(0.6+0.4*sin(2*PI*3*t)):s=44100:d=20", "-af", "loudnorm=I=-14:TP=-1.5",
       "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", good)
    ff("-f", "lavfi", "-i", "testsrc2=size=720x1280:rate=30:duration=20", "-f", "lavfi", "-i",
       "aevalsrc=0.01*sin(2*PI*300*t)*gte(t\\,2):s=44100:d=20", "-c:v", "libx264", "-preset", "ultrafast",
       "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", quiet)
    ff("-f", "lavfi", "-i", "color=black:s=1080x1920:r=30:d=1.5", "-f", "lavfi", "-i",
       "testsrc2=size=1080x1920:rate=30:duration=10", "-f", "lavfi", "-i", "sine=f=400:d=11.5",
       "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0[v]", "-map", "[v]", "-map", "2:a",
       "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", black)
    return {"good": good, "quiet": quiet, "black": black}


def test_measure_real_files(files):
    g = preflight.measure(files["good"])
    assert (g["width"], g["height"], g["vcodec"], g["acodec"]) == (1080, 1920, "h264", "aac")
    assert -16.5 <= g["lufs"] <= -11.5 and g["black_start"] == 0.0 and g["silence_start"] == 0.0
    q = preflight.measure(files["quiet"])
    assert q["lufs"] < -30 and q["silence_start"] >= 1.5
    b = preflight.measure(files["black"])
    assert 1.3 <= b["black_start"] <= 1.7


def test_rules_find_real_problems_and_offer_real_fixes(files):
    good = preflight.check(preflight.measure(files["good"]),
                           {"hook": "3 klaidos", "cta": "Sekite", "subs_pos": "Žemiau", "hook_pos": "Aukščiau"})
    assert preflight.summary(good)["ready"] and not _ids(good, "warn") and not _ids(good, "fail")
    bad = preflight.check(preflight.measure(files["quiet"]), {"hook": "", "subs_pos": "Apačioje"}, stale=True)
    assert {"stale"} <= _ids(bad, "fail") and {"resolution", "loudness", "start", "subs_zone"} <= _ids(bad, "warn")
    fix = next(i for i in bad if i["id"] == "subs_zone")["fix"]
    assert fix == {"settings": {"subs_pos": "Žemiau"}}                       # tikras nustatymų pakeitimas
    assert preflight.check(preflight.measure(files["good"]), {"hook": "X", "subs_pos": "Žemiau",
                                                               "hook_pos": "Viršuje"})[0]["id"] == "hook_zone"
    long_ = dict(preflight.measure(files["good"]), duration=200.0)
    assert next(i for i in preflight.check(long_, {}) if i["id"] == "length")["level"] == "fail"
    black = preflight.check(preflight.measure(files["black"]), {"hook": "X"})
    assert "black" in _ids(black, "warn")


def test_measure_is_fast_for_90s_video(tmp_path):
    p = str(tmp_path / "long.mp4")
    ff("-f", "lavfi", "-i", "color=gray:s=1080x1920:r=30:d=90", "-f", "lavfi", "-i", "sine=f=300:d=90",
       "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", p)
    t0 = time.perf_counter()
    preflight.measure(p)
    assert time.perf_counter() - t0 < 15.0


def test_full_flow_render_check_fix_becomes_stale(client, make_user, media):
    _, h = make_user("basic")
    pid = new_project(client, h)
    assert client.post(f"/api/projects/{pid}/preflight", headers=h).status_code == 400    # video dar nėra
    upload(client, h, pid, media["portrait"])
    client.put(f"/api/projects/{pid}/settings", json={"settings": {"subs_pos": "Apačioje", "all_formats": False,
                                                                    "subtitle_text": "Labas, čia bandymas."}},
               headers=h)
    st = wait_job(client, h, client.post(f"/api/projects/{pid}/render", json={"quick": False}, headers=h).json())
    assert st["status"] == "done", st
    r = client.post(f"/api/projects/{pid}/preflight", headers=h).json()
    assert r["measured"]["height"] == 1920 and r["measured"]["lufs"] is not None
    item = next(i for i in r["items"] if i["id"] == "subs_zone")
    assert item["level"] == "warn"
    p = client.put(f"/api/projects/{pid}/settings", json={"settings": item["fix"]["settings"]}, headers=h).json()
    assert p["outputs"]["final"]["stale"] and p["preflight"]["video_at"] == p["outputs"]["final"]["at"]
    r2 = client.post(f"/api/projects/{pid}/preflight", headers=h).json()
    assert "stale" in _ids(r2["items"], "fail") and not r2["summary"]["ready"]


def test_errors_concurrency_and_switch(client, make_user, media, monkeypatch):
    name, h = make_user("basic")
    pid = new_project(client, h)
    with srv._update({"username": name}, pid) as proj:              # sugadintas „video“ failas
        open(os.path.join(srv._pdir({"username": name}, pid), "reels.mp4"), "w").write("ne video")
        proj["outputs"]["final"] = {"file": "reels.mp4", "at": time.time()}
    r = client.post(f"/api/projects/{pid}/preflight", headers=h)
    assert r.status_code == 500 and "Nepavyko" in r.json()["detail"]
    from api import preflight_routes
    preflight_routes._busy.add(name)
    try:
        assert client.post(f"/api/projects/{pid}/preflight", headers=h).status_code == 429
    finally:
        preflight_routes._busy.discard(name)
    monkeypatch.setenv("REELS_FEATURES_OFF", "patikra")
    assert client.post(f"/api/projects/{pid}/preflight", headers=h).status_code == 404
