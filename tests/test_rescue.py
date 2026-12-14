"""🛟 Projekto išgelbėjimas ir 💶 kainos: versijos (automatinės, rankinės, atkūrimas), nutrūkę darbai po serverio
perkrovimo (etapas, kas išsaugota, kartojimas), apsauga nuo dvigubo nurašymo, kainos prognozė, projekto išlaidų
riba, išlaidų istorija, administratoriaus sąnaudos, saugumas."""
import json
import os
import time
import types

import pytest

import accounts
import cost_estimate
import server as srv
import video_editor
from api import job_store, project_history, spend_ledger
from conftest import new_project, upload, wait_job

NS = types.SimpleNamespace


def _fake_transcribe(calls):
    def transcribe(path, client, language=None, prompt=None):
        calls.append(path)
        words = [("labas", 0.1, 0.5), ("rytas.", 0.6, 1.0)]
        return words, [("labas rytas.", 0.1, 1.0)], "lithuanian"
    return transcribe


def test_autosave_is_throttled_and_restore_skips_missing_files(tmp_path, monkeypatch):
    d = str(tmp_path)
    clip = tmp_path / "a.mp4"
    clip.write_bytes(b"x")
    proj = {"id": "a" * 12, "title": "T", "settings": {"subs_pos": "Žemiau"}, "clips": [{"id": "c1", "path": str(clip)}]}
    assert project_history.autosave(d, proj)["reason"] == "auto"
    proj["settings"] = {"subs_pos": "Viduryje"}
    assert project_history.autosave(d, proj) is None                   # per dažnai – ne kiekvienas paspaudimas
    monkeypatch.setattr(project_history, "AUTO_EVERY", 0)
    assert project_history.autosave(d, proj) is not None               # montažas pasikeitė ir praėjo laiko
    assert project_history.autosave(d, proj) is None                   # niekas nepasikeitė – nauja nekuriama
    v = project_history.list_versions(d)[-1]                           # pirmoji versija
    os.unlink(clip)
    cur = dict(proj, prepared=True)
    notes = project_history.apply(cur, project_history.load(d, v["id"]))
    assert cur["settings"] == {"subs_pos": "Žemiau"} and cur["clips"] == [] and notes
    assert project_history.load(d, "../../etc") is None


def test_restore_keeps_paid_transcription_when_material_same(tmp_path):
    proj = {"id": "b" * 12, "title": "T", "settings": {"subs_pos": "Žemiau", "format": "9:16"},
            "clips": [{"id": "c1"}], "prepared": True, "words": [["a", 0, 1]]}
    meta = project_history.snapshot(str(tmp_path), proj, "manual")
    proj["settings"] = {"subs_pos": "Viduryje", "format": "9:16"}           # tik išvaizda
    project_history.apply(proj, project_history.load(str(tmp_path), meta["id"]))
    assert proj["prepared"] and proj["settings"]["subs_pos"] == "Žemiau"
    proj["settings"]["format"] = "16:9"
    project_history.apply(proj, project_history.load(str(tmp_path), meta["id"]))
    assert not proj["prepared"]                                              # medžiaga keitėsi – ruošiama iš naujo


def test_versions_api_manual_restore_undo_and_security(client, make_user, media):
    _, h = make_user("basic")
    _, other = make_user("basic")
    pid = new_project(client, h)
    upload(client, h, pid, media["portrait"])
    client.put(f"/api/projects/{pid}/settings", json={"settings": {"hook": "Pirma"}}, headers=h)
    v = client.post(f"/api/projects/{pid}/versions", json={"label": "Mano versija"}, headers=h).json()
    assert v["label"] == "Mano versija"
    client.put(f"/api/projects/{pid}/settings", json={"settings": {"hook": "Antra"}}, headers=h)
    r = client.post(f"/api/projects/{pid}/versions/{v['id']}/restore", headers=h).json()
    assert r["project"]["settings"]["hook"] == "Pirma"
    r2 = client.post(f"/api/projects/{pid}/versions/{r['undo']}/restore", headers=h).json()   # atšaukti atkūrimą
    assert r2["project"]["settings"]["hook"] == "Antra"
    assert client.get(f"/api/projects/{pid}/versions", headers=other).status_code == 404
    assert client.post(f"/api/projects/{pid}/versions/{v['id']}/restore", headers=other).status_code == 404
    assert client.post(f"/api/projects/{pid}/versions/zzzzzzzzzz/restore", headers=h).status_code == 404


def test_server_restart_marks_running_job_interrupted_with_stage(client, make_user, media, monkeypatch):
    name, h = make_user("basic")
    pid = new_project(client, h)
    upload(client, h, pid, media["portrait"])
    jid = "a1b2c3d4e5f6"
    job = {"id": jid, "user": name, "project": pid, "kind": "render", "status": "running", "progress": 0.6,
           "message": "Kuriu video…", "created": time.time(), "result": None, "quick": True}
    job_store.track(dict(job, message="Atpažįstu kalbą…", progress=0.1))
    job_store.track(job)
    restored = job_store.restore()                                       # „serveris paleistas iš naujo“
    j = restored[jid]
    assert j["status"] == "interrupted" and j["stage"] == "build"
    monkeypatch.setitem(srv._jobs, jid, j)
    last = client.get(f"/api/projects/{pid}/jobs/last", headers=h).json()["job"]
    assert last["id"] == jid and last["diagnosis"]["stage_title"] == "Video kūrimas" and last["diagnosis"]["can_resume"]
    _, other = make_user("basic")
    assert client.post(f"/api/jobs/{jid}/resume", headers=other).status_code == 404
    new = client.post(f"/api/jobs/{jid}/resume", headers=h).json()
    st = wait_job(client, h, new)
    assert st["status"] == "done", st                                    # kartojimas baigė darbą
    assert srv._jobs[jid]["status"] == "resumed"
    assert client.post(f"/api/jobs/{jid}/resume", headers=h).status_code == 400


def test_failed_job_diagnosis_lists_real_saved_work(client, make_user, media, mocks, monkeypatch):
    calls = []
    monkeypatch.setattr(video_editor, "transcribe", _fake_transcribe(calls))
    mocks["ai_client"] = NS()
    name, h = make_user("premium")
    pid = new_project(client, h)
    upload(client, h, pid, media["portrait"])
    client.put(f"/api/projects/{pid}/settings", json={"settings": {"all_formats": False}}, headers=h)
    assert wait_job(client, h, client.post(f"/api/projects/{pid}/render", json={"quick": True},
                                           headers=h).json())["status"] == "done"
    import engine

    def boom(*a, **k):
        raise RuntimeError("ffmpeg nulūžo")
    monkeypatch.setattr(engine, "build", boom)                          # klaida montavimo etape
    st = wait_job(client, h, client.post(f"/api/projects/{pid}/render", json={"quick": False}, headers=h).json())
    assert st["status"] == "error"
    d = client.get(f"/api/projects/{pid}/jobs/last", headers=h).json()["job"]["diagnosis"]
    assert d["stage"] == "build" and any("Kalbos atpažinimas" in x for x in d["saved"])
    assert "ffmpeg nulūžo" in d["reason"] and d["can_resume"]
    monkeypatch.undo()
    assert len(calls) == 1                                               # kartojant kalba nebuvo atpažįstama


def test_transcription_is_never_charged_twice_for_same_work(client, make_user, mocks, media, monkeypatch):
    calls = []
    monkeypatch.setattr(video_editor, "transcribe", _fake_transcribe(calls))
    mocks["ai_client"] = NS()
    name, h = make_user("premium")
    pid = new_project(client, h)
    upload(client, h, pid, media["portrait"])
    client.put(f"/api/projects/{pid}/settings", json={"settings": {"all_formats": False}}, headers=h)
    before = accounts.used_minutes(name)
    wait_job(client, h, client.post(f"/api/projects/{pid}/render", json={"quick": True}, headers=h).json())
    once = accounts.used_minutes(name)
    assert once > before
    os.unlink(os.path.join(srv._pdir({"username": name}, pid), "prep.pkl"))   # paruošta medžiaga prarasta
    wait_job(client, h, client.post(f"/api/projects/{pid}/render", json={"quick": True}, headers=h).json())
    assert len(calls) == 2 and accounts.used_minutes(name) == pytest.approx(once)   # atpažinta, bet NEnurašyta
    hist = client.get("/api/spending", headers=h).json()["months"][0]
    assert hist["projects"][0]["id"] == pid and hist["projects"][0]["minutes"] == pytest.approx(once - before, abs=0.01)
    assert "api_usd" not in json.dumps(hist)                              # vidinė kaina naudotojui nerodoma
    # naudotoja pati prašo „Atpažinti iš naujo“ – tai naujas darbas, nurašoma
    wait_job(client, h, client.post(f"/api/projects/{pid}/prepare", headers=h).json())
    assert accounts.used_minutes(name) > once


def test_ledger_charge_is_idempotent():
    assert spend_ledger.charge("ledger@test.lt", "c" * 12, "longform", "k1", minutes=2.0, api_usd=0.01)
    assert not spend_ledger.charge("ledger@test.lt", "c" * 12, "longform", "k1", minutes=2.0, api_usd=0.01)
    assert spend_ledger.project_spent("ledger@test.lt", "c" * 12) == 2.0


def test_estimate_ranges_budget_and_cheaper_option():
    e = cost_estimate.estimate("render", 120, {"ai": True, "silence": True, "minutes_left": 10, "budget": 1,
                                               "project_spent": 0.5})
    assert e["minutes"][0] < e["minutes"][1] == 2.0 and e["minutes_left_after"] == [8.0, 8.8]
    assert e["budget"]["over"] and e["cheaper"] and e["api_usd"][1] > 0
    assert "api_usd" not in cost_estimate.for_user(e)
    assert cost_estimate.estimate("render", 120, {"ai": True, "prepared": True})["free"]
    assert cost_estimate.estimate("longform", 600, {"ai": False})["free"]
    assert cost_estimate.estimate("viewer_deep", 60, {"analyses_left": 0})["enough"] is False
    with pytest.raises(ValueError):
        cost_estimate.estimate("bitcoin", 1)


def test_budget_blocks_paid_transcription_and_estimate_api(client, make_user, mocks, media, monkeypatch):
    calls = []
    monkeypatch.setattr(video_editor, "transcribe", _fake_transcribe(calls))
    mocks["ai_client"] = NS()
    _, h = make_user("premium")
    _, other = make_user("premium")
    pid = new_project(client, h)
    upload(client, h, pid, media["portrait"])
    est = client.get(f"/api/projects/{pid}/estimate?op=render", headers=h).json()
    assert est["minutes"][1] > 0 and "api_usd" not in est and est["services"][0].startswith("Kalbos")
    assert client.put(f"/api/projects/{pid}/budget", json={"max_minutes": 0.01}, headers=h).json()["budget"]
    assert client.get(f"/api/projects/{pid}/estimate?op=render", headers=h).json()["budget"]["over"]
    client.put(f"/api/projects/{pid}/settings", json={"settings": {"all_formats": False, "subtitle_text": "Labas."}},
               headers=h)
    assert wait_job(client, h, client.post(f"/api/projects/{pid}/render", json={"quick": True},
                                           headers=h).json())["status"] == "done"
    assert calls == []                                                  # riba – mokamas atpažinimas nepaleistas
    assert client.get(f"/api/projects/{pid}/estimate?op=bitcoin", headers=h).status_code == 400
    assert client.put(f"/api/projects/{pid}/budget", json={"max_minutes": 5}, headers=other).status_code == 404


def test_admin_costs_only_for_admin(client, make_user):
    _, admin = make_user("admin")
    _, basic = make_user("basic")
    assert client.get("/api/admin/costs", headers=basic).status_code == 403
    r = client.get("/api/admin/costs", headers=admin).json()
    assert "profit_eur" in r["profit"] and r["resources"]["disk_total_gb"] > 0 and "Preliminaru" in r["note"]
