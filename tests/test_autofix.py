"""🔧 Automatinė klaidų korekcija: tikri matavimai (juoda pradžia, tyla pabaigoje, srautų trukmės), saugūs ir
patvirtinimo reikalaujantys veiksmai, pilnas ciklas su tikru video perkūrimu ir pakartotine patikra, ciklų riba,
atšaukimas, saugumas ir jungiklis."""
import os
import tempfile

import pytest

import autofix
import preflight
from conftest import ff, new_project, upload, wait_job


@pytest.fixture(scope="module")
def black_start():
    """1,2 s juodas vaizdas ir tyla, tada vaizdas su garsu (8 s), pabaigoje 2,5 s tylos."""
    d = tempfile.mkdtemp(prefix="reels-autofix-")
    out = os.path.join(d, "juoda_pradzia.mp4")
    ff("-f", "lavfi", "-i", "color=black:s=360x640:r=25:d=1.2", "-f", "lavfi", "-i",
       "testsrc2=size=360x640:rate=25:duration=8", "-f", "lavfi", "-i",
       "aevalsrc=0.4*sin(2*PI*300*t)*between(t\\,1.2\\,6.7):s=44100:d=9.2",
       "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0[v]", "-map", "[v]", "-map", "2:a",
       "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", out)
    return out


def test_measure_and_plan_on_real_file(black_start):
    m = preflight.measure(black_start)
    extra = autofix.extra_measure(black_start, m["duration"])
    assert 1.0 <= m["black_start"] <= 1.4 and extra["tail_silence"] >= 2.0 and abs(extra["av_offset"]) < 0.2
    clip = {"id": "c1", "duration": m["duration"], "trim": None}
    acts = {a["id"]: a for a in autofix.plan(m, extra, {"remove_silence": True}, [clip])}
    assert acts["black"]["safe"] and acts["black"]["patch"]["cut_start"] == pytest.approx(m["black_start"], abs=0.05)
    assert acts["silence_end"]["safe"] and acts["silence_end"]["patch"]["cut_end"] >= 1.5
    # sąmoningos pauzės (tylos šalinimas išjungtas) – tik su patvirtinimu
    acts2 = {a["id"]: a for a in autofix.plan(m, extra, {"remove_silence": False}, [clip])}
    assert not acts2["silence_end"]["safe"] and acts2["silence_end"]["why_confirm"]
    # kūrybinis pakeitimas iš žiūrovo režimo – tik su patvirtinimu, padėtis – automatiškai
    v = [{"id": "x", "title": "Kontrastas", "fix": {"settings": {"look": "box"}}, "creative": True},
         {"id": "y", "title": "Titrai", "fix": {"settings": {"subs_pos": "Viduryje"}}}]
    acts3 = {a["id"]: a for a in autofix.plan(m, extra, {}, [clip], v)}
    assert not acts3["v_x"]["safe"] and acts3["v_y"]["safe"]
    # sinchronizacija: poslinkis nustatytas tik kai srautai tikrai skirtingo ilgio
    assert "av_sync" in {a["id"] for a in autofix.plan(m, dict(extra, av_offset=0.6), {}, [clip])}


def test_trim_applies_from_current_and_never_destroys_clip():
    c = {"duration": 10.0, "trim": [1.0, 9.0]}
    assert autofix.apply_trim(c, {"cut_start": 0.5}) and c["trim"] == [1.5, 9.0]
    assert autofix.apply_trim(c, {"cut_end": 1.0}) and c["trim"] == [1.5, 8.0]
    assert not autofix.apply_trim(c, {"cut_start": 6.8}) and c["trim"] == [1.5, 8.0]   # < 1 s – nekeičiama


def test_full_cycle_render_fix_recheck_and_undo(client, make_user, black_start):
    _, h = make_user("basic")
    _, other = make_user("basic")
    pid = new_project(client, h)
    upload(client, h, pid, black_start)
    client.put(f"/api/projects/{pid}/settings", json={"settings": {
        "all_formats": False, "subtitle_text": "Labas, čia bandymas.", "remove_silence": False, "hook": "Kabliukas",
        "cta": "Sekite"}}, headers=h)
    assert client.post(f"/api/projects/{pid}/autofix", headers=other).status_code == 404
    assert wait_job(client, h, client.post(f"/api/projects/{pid}/render", json={"quick": False},
                                           headers=h).json())["status"] == "done"
    plan = client.get(f"/api/projects/{pid}/autofix/plan", headers=h).json()
    assert "black" in {a["id"] for a in plan["actions"] if a["safe"]}
    st = wait_job(client, h, client.post(f"/api/projects/{pid}/autofix", headers=h).json(), timeout=400)
    assert st["status"] == "done", st
    rep = st["result"]
    assert "black" in {a["id"] for a in rep["applied"]} and 1 <= len(rep["cycles"]) <= autofix.MAX_CYCLES
    assert rep["after"]["problems"] <= rep["before"]["problems"]
    p = client.get(f"/api/projects/{pid}", headers=h).json()
    assert p["clips"][0]["trim"][0] >= 1.0 and not p["outputs"]["final"]["stale"]       # video perkurtas
    d = os.path.join(os.environ["REELS_DATA_DIR"], "projects")
    final = [os.path.join(r, f) for r, _, fs in os.walk(d) for f in fs if f == "reels.mp4" and pid in r][0]
    assert preflight.measure(final)["black_start"] < 0.3                               # pakartotinė patikra – tikra
    back = client.post(f"/api/projects/{pid}/autofix/undo", headers=h).json()["project"]
    assert back["clips"][0].get("trim") is None                                        # atšaukta
    assert client.post(f"/api/projects/{pid}/autofix/undo", headers=h).status_code == 400


def test_cycle_limit_stops_endless_fixing(client, make_user, media, monkeypatch):
    _, h = make_user("basic")
    pid = new_project(client, h)
    upload(client, h, pid, media["portrait"])
    client.put(f"/api/projects/{pid}/settings", json={"settings": {"all_formats": False, "subtitle_text": "A."}},
               headers=h)
    wait_job(client, h, client.post(f"/api/projects/{pid}/render", json={"quick": False}, headers=h).json())
    n = [0]

    def always(m, extra, s, clips, issues=(), stale=False):   # „taisymas“, kuris niekada nepadeda
        n[0] += 1
        return [{"id": f"a{n[0]}", "title": "Visada", "detail": "", "kind": "settings",
                 "patch": {"subs_size": 100 + n[0]}, "safe": True, "why_confirm": ""}]
    monkeypatch.setattr(autofix, "plan", always)
    st = wait_job(client, h, client.post(f"/api/projects/{pid}/autofix", headers=h).json(), timeout=400)
    assert st["status"] == "done" and len(st["result"]["cycles"]) <= autofix.MAX_CYCLES


def test_switch_off(client, make_user, monkeypatch):
    _, h = make_user("basic")
    pid = new_project(client, h)
    monkeypatch.setenv("REELS_FEATURES_OFF", "korekcija")
    assert client.post(f"/api/projects/{pid}/autofix", headers=h).status_code == 404
