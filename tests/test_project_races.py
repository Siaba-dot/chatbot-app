"""Projekto įrašymai vienu metu (kodo patikros 2 ir 4 pastabos): lėtas veiksmas neperrašo naujesnių pakeitimų,
o po pakeitimų galutinis video pažymimas kaip pasenęs."""
import threading

import engine
import server as srv
from conftest import new_project, upload, wait_job


def _slow_add_clip(monkeypatch, started, release):
    """Klipo apdorojimas „užstringa“, kol testas leidžia tęsti (kaip lėtas ffprobe ar didelis failas)."""
    real = engine.add_clip

    def slow(path, name, recorded=False):
        started.set()
        assert release.wait(20)
        return real(path, name, recorded)
    monkeypatch.setattr(engine, "add_clip", slow)


def test_upload_keeps_settings_saved_meanwhile(client, make_user, media, monkeypatch):
    _, h = make_user("basic")
    pid = new_project(client, h)
    started, release = threading.Event(), threading.Event()
    _slow_add_clip(monkeypatch, started, release)
    res = {}
    t = threading.Thread(target=lambda: res.update(p=upload(client, h, pid, media["portrait"])))
    t.start()
    assert started.wait(20)
    r = client.put(f"/api/projects/{pid}/settings", json={"settings": {"format": "16:9"}}, headers=h)
    assert r.status_code == 200 and r.json()["settings"]["format"] == "16:9"  # nelaukia klipo apdorojimo
    release.set()
    t.join(30)
    p = client.get(f"/api/projects/{pid}", headers=h).json()
    assert len(p["clips"]) == 1 and p["settings"]["format"] == "16:9"
    assert res["p"]["settings"]["format"] == "16:9"


def test_two_parallel_uploads_both_kept(client, make_user, media, monkeypatch):
    _, h = make_user("basic")
    pid = new_project(client, h)
    started, release = threading.Event(), threading.Event()
    _slow_add_clip(monkeypatch, started, release)
    ts = [threading.Thread(target=upload, args=(client, h, pid, media[k])) for k in ("portrait", "silent")]
    [t.start() for t in ts]
    assert started.wait(20)
    release.set()
    [t.join(30) for t in ts]
    assert len(client.get(f"/api/projects/{pid}", headers=h).json()["clips"]) == 2


def test_quick_settings_both_survive(client, make_user):
    """Du skirtingi laukai, siųsti vienas po kito (kaip naršyklė po pataisos), abu išlieka."""
    _, h = make_user("basic")
    pid = new_project(client, h)
    ts = [threading.Thread(target=client.put, args=(f"/api/projects/{pid}/settings",),
                           kwargs={"json": {"settings": patch}, "headers": h})
          for patch in ({"format": "16:9"}, {"fit": "blur"})]
    [t.start() for t in ts]
    [t.join(30) for t in ts]
    st = client.get(f"/api/projects/{pid}", headers=h).json()["settings"]
    assert st["format"] == "16:9" and st["fit"] == "blur"


def test_render_does_not_overwrite_settings_changed_meanwhile(client, make_user, media, monkeypatch):
    _, h = make_user("basic")
    pid = new_project(client, h)
    upload(client, h, pid, media["portrait"])
    started, release = threading.Event(), threading.Event()
    real = engine.build

    def slow_build(*a, **kw):
        started.set()
        assert release.wait(60)
        return real(*a, **kw)
    monkeypatch.setattr(engine, "build", slow_build)
    job = client.post(f"/api/projects/{pid}/render", json={"quick": True}, headers=h).json()
    assert started.wait(120)
    assert client.put(f"/api/projects/{pid}/settings", json={"settings": {"hook": "Naujas kabliukas"}},
                      headers=h).status_code == 200
    release.set()
    assert wait_job(client, h, job)["status"] == "done"
    p = client.get(f"/api/projects/{pid}", headers=h).json()
    assert p["settings"]["hook"] == "Naujas kabliukas"  # darbo pabaiga neperrašė nustatymų sena kopija
    assert p["outputs"]["preview"]["stale"] is True     # peržiūra sukurta prieš šį pakeitimą


def _with_final(client, h, user):
    pid = new_project(client, h)
    proj = srv._load(user, pid)
    proj["outputs"] = {"final": {"file": "reels.mp4", "at": 1.0, "edit_sig": srv._edit_sig(proj)}}
    srv._save(user, proj)
    return pid


def test_final_marked_stale_after_change_but_not_after_rename(client, make_user):
    name, h = make_user("basic")
    user = {"username": name}
    pid = _with_final(client, h, user)
    fin = lambda: client.get(f"/api/projects/{pid}", headers=h).json()["outputs"]["final"]  # noqa: E731
    assert fin()["stale"] is False
    client.put(f"/api/projects/{pid}/settings", json={"settings": {}, "title": "Kitas pavadinimas"}, headers=h)
    assert fin()["stale"] is False  # vien pavadinimas video nekeičia
    client.put(f"/api/projects/{pid}/settings", json={"settings": {"format": "16:9"}}, headers=h)
    assert fin()["stale"] is True and fin()["file"] == "reels.mp4"  # ankstesnis failas lieka atsisiunčiamas


def test_other_user_cannot_change_settings(client, make_user):
    _, h1 = make_user("basic")
    _, h2 = make_user("basic")
    pid = new_project(client, h1)
    assert client.put(f"/api/projects/{pid}/settings", json={"settings": {"format": "16:9"}},
                      headers=h2).status_code == 404
    assert client.get(f"/api/projects/{pid}", headers=h1).json()["settings"]["format"] == "9:16"
