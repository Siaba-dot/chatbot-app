"""🧠 Studijos atmintis: žodynas mokosi iš titrų pataisymų, taikomas naujiems titrams, taisyklės AI režisieriui,
„Mano stilius“ naujiems projektams, jungiklis, izoliacija tarp naudotojų, sugadintas failas, našumas."""
import json
import time
import types

import pytest

import studio_memory as sm
import server as srv
import video_editor
from api import memory_routes
from conftest import fake_ai, new_project, upload, wait_job

NS = types.SimpleNamespace


# ---------- vienetų testai (be serverio) ----------
def test_diff_learns_names_and_brands_not_rewrites_or_sentence_case():
    fixes = sm.diff_fixes("labas aš sigita, naudoju čia tgpt kasdien.", "Labas aš Sigita, naudoju ChatGPT kasdien.")
    assert ("sigita", "Sigita") in fixes and ("čia tgpt", "ChatGPT") in fixes
    assert not any(w.lower() == "labas" for w, _ in fixes)                 # sakinio pradžia – ne pataisymas
    assert sm.diff_fixes("labai geras darbas", "itin puikus rezultatas") == []   # perrašyta mintis
    assert sm.diff_fixes("tai buvo gerai", "Tai buvo gerai") == []


def test_learn_needs_repetition_then_applies_with_timing_and_punctuation():
    mem = sm.empty()
    assert sm.learn(mem, ["aš sigita"], ["aš Sigita"]) == []                 # 1 kartas – dar netaikoma
    assert not sm.is_active(mem["glossary"][0])
    assert sm.apply([("sigita", 0, 1)], mem["glossary"]) == ([("sigita", 0, 1)], 0)
    act = sm.learn(mem, ["čia sigita kalba"], ["čia Sigita kalba"])
    assert [g["right"] for g in act] == ["Sigita"] and sm.is_active(mem["glossary"][0])
    words = [("su", 0.0, 0.2), ("čia", 0.2, 0.5), ("tgpt,", 0.5, 1.1), ("sigita", 1.1, 1.6)]
    sm.add_term(mem, "čia tgpt", "ChatGPT")                                   # ranka – taikoma iškart
    out, n = sm.apply(words, mem["glossary"])
    assert n == 2 and [w for w, _, _ in out] == ["su", "ChatGPT,", "Sigita"]
    assert out[1][1] == 0.2 and out[1][2] == 1.1                              # frazės laikas išlaikytas


def test_reverting_a_fix_does_not_teach_the_opposite():
    mem = sm.empty()
    sm.learn(mem, ["aš sigita"], ["aš Sigita"])
    sm.learn(mem, ["aš Sigita"], ["aš sigita"])                               # naudotoja atšaukė
    assert len(mem["glossary"]) == 1 and mem["glossary"][0]["count"] == 0


def test_manual_switch_overrides_learning_and_limits():
    mem = sm.empty()
    g = sm.add_term(mem, "kvantas", "Kvantas")
    g["on"] = False
    assert sm.apply([("kvantas", 0, 1)], mem["glossary"])[1] == 0
    with pytest.raises(ValueError):
        sm.add_term(mem, "", "x")
    with pytest.raises(ValueError):
        sm.add_term(mem, "vienas du trys keturi penki", "x")
    for i in range(sm.MAX_RULES):
        sm.add_rule(mem, f"Taisyklė {i}")
    with pytest.raises(ValueError):
        sm.add_rule(mem, "Dar viena")
    with pytest.raises(ValueError):
        sm.add_rule(mem, "Taisyklė 1")


def test_whisper_prompt_only_active_and_bounded():
    mem = sm.empty()
    for i in range(300):
        sm.add_term(mem, f"zodis{i}", f"Terminas{i}")
    p = sm.whisper_prompt(mem["glossary"])
    assert 0 < len(p) <= sm.PROMPT_CHARS and "Terminas299" in p
    assert sm.whisper_prompt([{"wrong": "a", "right": "B", "count": 1, "source": "learned", "on": None}]) == ""


def test_corrupt_memory_file_is_empty_not_crash(tmp_path):
    p = tmp_path / "m.json"
    p.write_text("{nebaigtas json", encoding="utf-8")
    assert sm.load(str(p)) == sm.empty()
    p.write_text(json.dumps({"glossary": [{"wrong": "x"}, "blogas"], "rules": "ne sąrašas"}), encoding="utf-8")
    assert sm.load(str(p))["glossary"] == [] and sm.load(str(p))["rules"] == []


def test_apply_is_fast_on_long_transcript():
    mem = sm.empty()
    for i in range(sm.MAX_TERMS):
        sm.add_term(mem, f"klaida{i} žodis", f"Teisinga{i}")
    words = [(f"žodis{i % 50}", i * 0.3, i * 0.3 + 0.25) for i in range(20000)]  # ~100 min. kalbos
    t0 = time.perf_counter()
    sm.apply(words, mem["glossary"])
    assert time.perf_counter() - t0 < 1.5


# ---------- per API ----------
def test_memory_api_owner_only_and_validation(client, make_user):
    _, ha = make_user("basic")
    _, hb = make_user("basic")
    r = client.post("/api/memory/terms", json={"wrong": "sigita", "right": "Sigita"}, headers=ha)
    assert r.status_code == 200 and r.json()["glossary"][0]["active"]
    tid = r.json()["glossary"][0]["id"]
    assert client.get("/api/memory", headers=hb).json()["glossary"] == []           # kitas naudotojas nemato
    assert client.delete(f"/api/memory/terms/{tid}", headers=hb).status_code == 200  # jo atmintyje nėra – nieko
    assert len(client.get("/api/memory", headers=ha).json()["glossary"]) == 1
    assert client.put(f"/api/memory/terms/{tid}", json={"on": False}, headers=hb).status_code == 404
    assert client.post("/api/memory/terms", json={"wrong": " ", "right": "x"}, headers=ha).status_code == 400
    assert client.post("/api/memory/rules", json={"text": "x"}, headers=ha).status_code == 400
    r = client.post("/api/memory/rules", json={"text": "Kabliukas – iki 5 žodžių"}, headers=ha).json()
    rid = r["rules"][0]["id"]
    assert client.delete(f"/api/memory/rules/{rid}", headers=ha).json()["rules"] == []
    assert client.put(f"/api/memory/terms/{tid}", json={"on": False}, headers=ha).json()["glossary"][0]["active"] is False


def _fake_transcribe(record):
    def transcribe(path, client, language=None, prompt=None):
        record.append(prompt)
        words = [("aš", 0.1, 0.4), ("sigita", 0.45, 0.9), ("ir", 1.0, 1.2), ("čia", 1.25, 1.5), ("tgpt.", 1.5, 2.0)]
        return words, [("aš sigita ir čia tgpt.", 0.1, 2.0)], "lithuanian"
    return transcribe


def test_caption_fix_is_learned_and_applied_in_next_project(client, make_user, mocks, media, monkeypatch):
    seen = []
    monkeypatch.setattr(video_editor, "transcribe", _fake_transcribe(seen))
    mocks["ai_client"] = NS()                                        # Premium: AI raktas yra (Whisper imituotas)
    _, h = make_user("premium")
    for k in range(2):                                               # tas pats pataisymas dviejuose projektuose
        pid = new_project(client, h)
        upload(client, h, pid, media["portrait"])
        st = wait_job(client, h, client.post(f"/api/projects/{pid}/prepare", headers=h).json())
        assert st["status"] == "done", st
        lines = client.get(f"/api/projects/{pid}", headers=h).json()["lines"]
        assert "sigita" in lines[0][2]                                # dar neišmokta
        r = client.put(f"/api/projects/{pid}/lines", json={"lines": ["aš Sigita ir ChatGPT."]}, headers=h).json()
        assert r["line_texts"] == ["aš Sigita ir ChatGPT."]
    assert any("sigita" in x for x in r["learned"])                  # antrą kartą – pradėta taikyti
    pid = new_project(client, h)
    upload(client, h, pid, media["portrait"])
    st = wait_job(client, h, client.post(f"/api/projects/{pid}/prepare", headers=h).json())
    words = [w[0] for w in client.get(f"/api/projects/{pid}", headers=h).json()["words"]]
    assert "Sigita" in words and "sigita" not in words               # naujas projektas – jau ištaisyta
    assert seen[-1] and "Sigita" in seen[-1]                         # užuomina perduota Whisper


def test_memory_switch_off_disables_routes_and_application(client, make_user, mocks, media, monkeypatch):
    _, h = make_user("premium")
    client.post("/api/memory/terms", json={"wrong": "sigita", "right": "Sigita"}, headers=h)
    monkeypatch.setenv("REELS_FEATURES_OFF", "atmintis")
    assert client.get("/api/memory", headers=h).status_code == 404
    assert client.get("/api/me", headers=h).json()["features"]["atmintis"] is False
    seen = []
    monkeypatch.setattr(video_editor, "transcribe", _fake_transcribe(seen))
    mocks["ai_client"] = NS()
    pid = new_project(client, h)
    upload(client, h, pid, media["portrait"])
    wait_job(client, h, client.post(f"/api/projects/{pid}/prepare", headers=h).json())
    assert "sigita" in [w[0] for w in client.get(f"/api/projects/{pid}", headers=h).json()["words"]]
    assert seen[-1] is None


def test_my_style_starts_new_projects_and_can_be_forgotten(client, make_user):
    _, h = make_user("basic")
    _, other = make_user("basic")
    pid = new_project(client, h)
    client.put(f"/api/projects/{pid}/settings", json={"settings": {"look": "karaoke", "handle": "@sigita",
                                                                    "hook": "Tik šiam video"}}, headers=h)
    r = client.put(f"/api/projects/{pid}/memory/style", headers=h).json()
    assert r["style"]["look"] == "karaoke" and "hook" not in r["style"]          # turinys neįsimenamas
    assert client.put(f"/api/projects/{pid}/memory/style", headers=other).status_code == 404  # svetimas projektas
    s = client.post("/api/projects", json={"title": "Naujas"}, headers=h).json()["settings"]
    assert s["look"] == "karaoke" and s["handle"] == "@sigita" and s["hook"] == ""
    assert client.post("/api/projects", json={"title": "Kito"}, headers=other).json()["settings"]["look"] == "modern"
    client.delete("/api/memory/style", headers=h)
    assert client.post("/api/projects", json={"title": "Po"}, headers=h).json()["settings"]["look"] == "modern"


def test_rules_reach_ai_director(client, make_user, mocks):
    _, h = make_user("premium")
    client.post("/api/memory/rules", json={"text": "Niekada nenaudok muzikos „Energinga“"}, headers=h)
    pid = new_project(client, h)
    systems = []

    def handler(kw):
        systems.append(kw["messages"][0]["content"])
        return NS(content="Gerai.", tool_calls=None)
    mocks["ai_client"] = fake_ai(handler)
    with srv._update({"username": client.get("/api/me", headers=h).json()["username"]}, pid) as proj:
        proj["clips"] = [{"id": "c1", "name": "x", "duration": 3.0, "path": "/nera", "audio": "speech"}]
    client.post(f"/api/projects/{pid}/director", json={"message": "Pakeisk muziką"}, headers=h)
    assert systems and "Niekada nenaudok muzikos „Energinga“" in systems[0]
    assert memory_routes.rules_prompt({"username": "nera@x.lt"}) == ""
