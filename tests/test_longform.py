"""✂ Ilgas video → keli Reels: AI atsakymo tikrinimas, taisyklių ir pauzių režimai, tikslus kirpimas (vaizdas, garsas,
sinchronizacija), projektų kūrimas, klaidos, jungiklis, našumas."""
import json
import os
import subprocess
import tempfile
import time
import types

import pytest

import longform
import video_editor
from conftest import ff, fake_ai, new_project, upload, wait_job

NS = types.SimpleNamespace


def _segments(n=40, d=3.0):
    texts = ["Kaip sutaupyti dvi valandas per savaitę?", "Štai trys paprasti žingsniai.",
             "Pirmas – automatizuokite sąskaitas.", "Antras – naudokite šablonus.",
             "Ir trečias, svarbiausias, – planuokite iš vakaro.", "Bet grįžkime prie klausimų."]
    return [(texts[i % len(texts)], i * d, i * d + d - 0.4) for i in range(n)]


@pytest.fixture(scope="module")
def long_video():
    """120 s video: spalva keičiasi kas 10 s (raudona, mėlyna…), garsas – 11 s kalbos imitacija ir 2 s tyla."""
    d = tempfile.mkdtemp(prefix="reels-longform-")
    out = os.path.join(d, "ilgas.mp4")
    colors = ["red", "blue", "green", "yellow", "white", "magenta"] * 2
    parts = "".join(f"color=c={c}:s=320x568:r=25:d=10[v{i}];" for i, c in enumerate(colors))
    graph = parts + "".join(f"[v{i}]" for i in range(len(colors))) + f"concat=n={len(colors)}:v=1:a=0[v]"
    ff("-filter_complex", graph, "-f", "lavfi", "-i",
       "aevalsrc=0.5*sin(2*PI*220*t)*lt(mod(t\\,13)\\,11):s=44100:d=120", "-map", "[v]", "-map", "0:a",
       "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", out)
    yield out


# ---------- vienetų testai ----------
def test_validate_rejects_invented_and_fixes_bounds():
    segs = _segments()
    raw = [{"start_seg": 0, "end_seg": 30, "title": "Per ilgas", "hook": "X", "score": 9},   # 90 s -> trumpinama
           {"start_seg": 5, "end_seg": 6, "title": "Persidengia", "score": 3},
           {"start_seg": 99, "end_seg": 120, "title": "Nėra tokių"},                         # išgalvota
           {"start_seg": "a", "end_seg": 2},                                                 # blogas tipas
           {"start_seg": 20, "end_seg": 30, "title": "Gera", "hook": "Planuokite iš vakaro", "score": 8}]
    out = longform.validate(raw, segs, 120.0, 4, 25.0, 60.0)
    assert [c["seg"] for c in out] == [[0, 19], [20, 30]]
    for c in out:
        assert 25.0 <= c["end"] - c["start"] <= 60.0 + longform.LEAD + longform.TAIL
        assert c["start"] == pytest.approx(max(0.0, segs[c["seg"][0]][1] - longform.LEAD,
                                                  (segs[c["seg"][0] - 1][2] + segs[c["seg"][0]][1]) / 2
                                                  if c["seg"][0] else 0), abs=0.01)
    assert all(a["end"] <= b["start"] for a, b in zip(out, out[1:]))                     # nepersidengia


def test_rules_prefer_strong_start_and_finished_sentence():
    segs = _segments()
    out = longform.rule_candidates(segs, 120.0, 3, 20, 40)
    assert out and all(20 <= c["end"] - c["start"] - longform.LEAD - longform.TAIL + 0.01 for c in out)
    assert not out[0]["text"].lower().startswith(("bet", "ir "))
    assert longform.score_window([("Kaip tai padaryti?", 0, 3), ("Štai taip.", 3, 6)]) > \
        longform.score_window([("ir tada", 0, 3), ("na", 3, 6)])


def test_rule_selection_is_fast_for_hour_long_talk():
    segs = _segments(1200, 3.0)  # 60 min.
    t0 = time.perf_counter()
    out = longform.rule_candidates(segs, 3600.0, 8, 25, 60)
    assert len(out) == 8 and time.perf_counter() - t0 < 3.0


def test_ai_prompt_contains_rules_and_bad_json_falls_back():
    seen = []

    def handler(kw):
        seen.append(kw["messages"][0]["content"])
        return NS(content="ne json")
    with pytest.raises(RuntimeError):
        longform.ai_candidates(fake_ai(handler), _segments(), 120.0, 3, extra_rules="\n- Be keiksmažodžių")
    assert "Be keiksmažodžių" in seen[0] and len(seen) == len(longform.AI_MODELS)


def test_cut_is_frame_accurate_and_in_sync(long_video, tmp_path):
    out = longform.cut(long_video, 10.0, 25.0, str(tmp_path / "a.mp4"))
    j = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,duration",
                                   "-of", "json", out], capture_output=True, text=True).stdout)
    durs = {s["codec_type"]: float(s["duration"]) for s in j["streams"]}
    assert durs["video"] == pytest.approx(15.0, abs=0.1) and durs["audio"] == pytest.approx(15.0, abs=0.1)
    assert abs(durs["video"] - durs["audio"]) < 0.1                                    # garsas ir vaizdas kartu
    rgb = subprocess.run(["ffmpeg", "-v", "error", "-i", out, "-frames:v", "1", "-vf", "scale=1:1", "-f", "rawvideo",
                          "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    assert rgb[2] > 150 and rgb[0] < 80                                                # 10,0 s – jau mėlyna
    last = subprocess.run(["ffmpeg", "-v", "error", "-sseof", "-0.2", "-i", out, "-frames:v", "1", "-vf", "scale=1:1",
                           "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    assert last[1] > 100 and last[0] < 80                                              # 24,8 s – žalia


def test_cut_error_is_clear(tmp_path):
    with pytest.raises(RuntimeError, match="Nepavyko iškirpti"):
        longform.cut(str(tmp_path / "nera.mp4"), 0, 5, str(tmp_path / "x.mp4"))


# ---------- per API ----------
def test_pause_mode_without_ai_creates_projects(client, make_user, long_video):
    _, h = make_user("basic")
    pid = new_project(client, h, title="Webinaras")
    upload(client, h, pid, long_video)
    st = wait_job(client, h, client.post(f"/api/projects/{pid}/longform", json={"count": 3, "min_len": 20,
                                                                                "max_len": 40}, headers=h).json())
    assert st["status"] == "done", st
    res = st["result"]
    assert res["mode"] == "pauses" and 1 <= len(res["candidates"]) <= 3
    for c in res["candidates"]:
        assert 20 - 0.5 <= c["end"] - c["start"] <= 40 + 1.0
    ids = [c["id"] for c in res["candidates"][:2]]
    st = wait_job(client, h, client.post(f"/api/projects/{pid}/longform/create", json={"ids": ids},
                                         headers=h).json())
    assert st["status"] == "done", st
    made = st["result"]["projects"]
    assert len(made) == len(ids)
    p = client.get(f"/api/projects/{made[0]['id']}", headers=h).json()
    want = res["candidates"][0]["end"] - res["candidates"][0]["start"]
    assert len(p["clips"]) == 1 and p["clips"][0]["duration"] == pytest.approx(want, abs=0.15)
    assert p["source"]["project"] == pid and p["title"].startswith("Webinaras – ")
    src = client.get(f"/api/projects/{pid}", headers=h).json()["longform"]["candidates"]
    assert src[0]["project"] == made[0]["id"]                                          # pažymėta, kad jau sukurta


def test_ai_mode_uses_transcript_hooks_and_counts_minutes(client, make_user, mocks, long_video, monkeypatch):
    monkeypatch.setattr(video_editor, "transcribe", lambda path, client, language=None, prompt=None:
                        ([], _segments(), "lithuanian"))

    def handler(kw):
        return NS(content=json.dumps({"clips": [
            {"start_seg": 0, "end_seg": 9, "title": "Dvi valandos per savaitę", "hook": "Sutaupykite 2 val.",
             "reason": "Stiprus klausimas", "score": 9},
            {"start_seg": 200, "end_seg": 201, "title": "Išgalvota"}]}))
    mocks["ai_client"] = fake_ai(handler)
    name, h = make_user("premium")
    before = client.get("/api/me", headers=h).json()["minutes_left"]
    pid = new_project(client, h)
    upload(client, h, pid, long_video)
    st = wait_job(client, h, client.post(f"/api/projects/{pid}/longform", json={}, headers=h).json())
    assert st["status"] == "done", st
    c = st["result"]["candidates"]
    assert st["result"]["mode"] == "ai" and len(c) == 1 and c[0]["hook"] == "Sutaupykite 2 val."
    assert client.get("/api/me", headers=h).json()["minutes_left"] == pytest.approx(before - 2.0, abs=0.05)
    st = wait_job(client, h, client.post(f"/api/projects/{pid}/longform/create", json={"ids": [0]},
                                         headers=h).json())
    p = client.get(f"/api/projects/{st['result']['projects'][0]['id']}", headers=h).json()
    assert p["settings"]["hook"] == "Sutaupykite 2 val."


def test_ai_failure_falls_back_to_rules(client, make_user, mocks, long_video, monkeypatch):
    monkeypatch.setattr(video_editor, "transcribe", lambda path, client, language=None, prompt=None:
                        ([], _segments(), "lithuanian"))

    def boom(kw):
        raise RuntimeError("AI neveikia")
    mocks["ai_client"] = fake_ai(boom)
    _, h = make_user("premium")
    pid = new_project(client, h)
    upload(client, h, pid, long_video)
    st = wait_job(client, h, client.post(f"/api/projects/{pid}/longform", json={"count": 2}, headers=h).json())
    assert st["status"] == "done" and st["result"]["mode"] == "rules" and st["result"]["candidates"]


def test_not_enough_minutes_uses_pauses_with_note(client, make_user, mocks, long_video):
    mocks["ai_client"] = NS()
    _, h = make_user("premium", minutes=1)
    pid = new_project(client, h)
    upload(client, h, pid, long_video)
    st = wait_job(client, h, client.post(f"/api/projects/{pid}/longform", json={}, headers=h).json())
    assert st["result"]["mode"] == "pauses" and "minučių" in st["result"]["note"]


def test_errors_and_switch(client, make_user, media, monkeypatch):
    _, h = make_user("basic")
    pid = new_project(client, h)
    assert client.post(f"/api/projects/{pid}/longform", json={}, headers=h).status_code == 400   # nėra video
    upload(client, h, pid, media["portrait"])                                                   # 4 s
    r = client.post(f"/api/projects/{pid}/longform", json={}, headers=h)
    assert r.status_code == 400 and "per trumpas" in r.json()["detail"]
    assert client.post(f"/api/projects/{pid}/longform/create", json={"ids": [0]}, headers=h).status_code == 400
    monkeypatch.setenv("REELS_FEATURES_OFF", "iskarpos")
    assert client.post(f"/api/projects/{pid}/longform", json={}, headers=h).status_code == 404
    assert client.get("/api/me", headers=h).json()["features"]["iskarpos"] is False
