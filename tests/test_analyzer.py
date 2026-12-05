"""🔍 Populiaraus video analizė: veikimas, teisės (savininkas / kitas vartotojas), planas, limitai, failo valymas.

AI ir kalbos atpažinimas imituojami (conftest.fake_ai, video_editor.transcribe).
"""
import io
import json
import os
import time
import types

import pytest

import accounts
import analyzer
import server as srv
from conftest import ff, fake_ai, new_project, wait_job

ANSWER = {
    "summary": "Trumpas patarimas su aiškia nauda.",
    "first3": {"what": "Veidas ir klausimas", "why": "Smalsumas", "score": 8},
    "hooks": {"verbal": "Ar žinojote…?", "text": "3 KLAIDOS", "visual": "Artimas planas"},
    "structure": [{"from": 0, "to": 3, "part": "Kabliukas", "what": "Klausimas", "why": "Sustabdo"},
                  {"from": 3, "to": 99, "part": "Vertė", "what": "Patarimai", "why": "Nauda"}],
    "graphics": [{"at": 1.2, "type": "užrašas", "what": "<script>alert(1)</script>"}],
    "pace": "Kirpimas kas 2 s",
    "cta": {"at": 4.5, "text": "Parašykite komentarą", "type": "komentaras", "why": "Įtraukia"},
    "principles": ["Klausimas pradžioje", 5, None],
    "scripts": [
        {"title": "Nauji klientai", "angle": "Klaida", "adapted": "Klausimo kabliukas – apie nagus",
         "text": "Ar žinote, kodėl…", "scenes": [
             {"from": 0, "to": 3, "say": "Ar žinote…", "show": "Veidas", "on_screen": "KODĖL?"}, "blogas"]},
        {"title": "Prieš ir po", "angle": "Rezultatas", "text": "Štai kaip atrodė…", "scenes": []},
        {"title": "Tuščias", "text": ""}, "ne žodynas"],
}


@pytest.fixture()
def ai(mocks, monkeypatch):
    seen = []

    def handler(kw):
        seen.append(kw)
        return types.SimpleNamespace(content=json.dumps(ANSWER, ensure_ascii=False))
    mocks["ai_client"] = fake_ai(handler)
    monkeypatch.setattr(analyzer.video_editor, "transcribe",
                        lambda path, client, language=None: ([], [("Labas, šiandien trys patarimai", 0.2, 2.5)], "lt"))
    return seen


def post(client, h, pid, path, topic="manikiūras", name="populiarus.mp4", niche=None):
    data = {"topic": topic} if niche is None else {"topic": topic, "niche": niche}
    with open(path, "rb") as f:
        return client.post(f"/api/projects/{pid}/analyze", files={"file": (name, f)}, data=data, headers=h)


def leftovers(name, pid):
    return [f for f in os.listdir(srv._pdir({"username": name}, pid)) if f.startswith("analyze_")]


# ---------- analizės dalys ----------
def test_scene_cuts_find_hard_cut(tmp_path):
    src = str(tmp_path / "cut.mp4")
    ff("-f", "lavfi", "-i", "color=c=red:s=320x240:d=2", "-f", "lavfi", "-i", "color=c=blue:s=320x240:d=2",
       "-filter_complex", "[0][1]concat=n=2:v=1", "-r", "25", "-pix_fmt", "yuv420p", src)
    cuts = analyzer.scene_cuts(src)
    assert len(cuts) == 1 and abs(cuts[0] - 2.0) < 0.2


def test_frame_times_cover_start_shots_and_end():
    ts = analyzer.frame_times(60, [5, 10, 20, 30, 40, 50])
    assert ts[:7] == [0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0]   # pirmos 3 s tankiai
    assert 57.5 in ts and 59.2 in ts                        # pabaiga (CTA)
    assert 7.5 in ts and 45.0 in ts                         # planų viduriai
    many = analyzer.frame_times(170, list(range(4, 170, 2)))
    assert len(many) <= analyzer.MAX_FRAMES and many == sorted(many)


def test_clean_limits_and_types():
    j = dict(ANSWER, summary="x" * 5000, first3={"score": "99"}, hooks="ne žodynas", structure=[{"to": 999}] * 50)
    c = analyzer.clean(j, 30)
    assert len(c["summary"]) == 600 and c["first3"]["score"] == 10 and c["hooks"]["verbal"] == ""
    assert len(c["structure"]) == 20 and c["structure"][0]["to"] == 30
    assert c["principles"] == ["Klausimas pradžioje"]                       # ne tekstai išmetami
    assert [x["angle"] for x in c["scripts"]] == ["Klaida", "Rezultatas"]    # tušti ir ne žodynai išmetami
    assert len(c["scripts"][0]["scenes"]) == 1
    assert analyzer.clean({}, 10)["scripts"] == []                            # tuščias atsakymas nelūžta
    old = analyzer.clean({"new_script": {"title": "Senas", "text": "Tekstas"}}, 10)  # senas formatas – 1 scenarijus
    assert [x["title"] for x in old["scripts"]] == ["Senas"]


# ---------- API: savininkas ----------
def test_owner_gets_analysis_and_new_script(client, make_user, media, ai):
    name, h = make_user("premium")
    pid = new_project(client, h)
    r = post(client, h, pid, media["portrait"])
    assert r.status_code == 200, r.text
    st = wait_job(client, h, r.json())
    assert st["status"] == "done", st
    a = st["result"]
    assert a["first3"]["score"] == 8 and a["hooks"]["text"] == "3 KLAIDOS"
    assert len(a["scripts"]) == 2 and a["topic"] == "manikiūras" and a["name"] == "populiarus.mp4"
    assert a["niche"] == "manikiūras"                                        # be srities – imama tema
    assert a["transcript"][0]["text"].startswith("Labas") and a["duration"] > 0
    # AI gavo kadrus ir temą, bet ne failo kelią
    msg = ai[0]["messages"][1]["content"]
    assert any(p["type"] == "image_url" for p in msg) and "manikiūras" in msg[0]["text"]
    assert srv._pdir({"username": name}, pid) not in json.dumps(ai[0], ensure_ascii=False)
    assert not leftovers(name, pid)                                          # svetimas video ištrintas
    lst = client.get(f"/api/projects/{pid}/analyses", headers=h).json()
    assert [x["id"] for x in lst["analyses"]] == [a["id"]] and lst["left"] == 29
    assert "analyses" not in client.get(f"/api/projects/{pid}", headers=h).json()
    r = client.delete(f"/api/projects/{pid}/analyses/{a['id']}", headers=h)
    assert r.status_code == 200 and r.json()["analyses"] == []


def test_strange_file_name_is_cleaned(client, make_user, media, ai):
    _, h = make_user("premium")
    pid = new_project(client, h)
    r = post(client, h, pid, media["portrait"], name="../../<b>x</b>;rm -rf.mp4")
    st = wait_job(client, h, r.json())
    assert st["status"] == "done"
    assert "/" not in st["result"]["name"] and "<" not in st["result"]["name"]


# ---------- API: draudimai ----------
def test_other_user_and_anonymous_are_blocked(client, make_user, media, ai):
    _, ha = make_user("premium")
    _, hb = make_user("premium")
    pid = new_project(client, ha)
    r = post(client, ha, pid, media["portrait"])
    aid = wait_job(client, ha, r.json())["result"]["id"]
    assert post(client, hb, pid, media["portrait"]).status_code == 404
    assert client.get(f"/api/projects/{pid}/analyses", headers=hb).status_code == 404
    assert client.delete(f"/api/projects/{pid}/analyses/{aid}", headers=hb).status_code == 404
    assert client.get(f"/api/projects/{pid}/analyses").status_code == 401
    assert len(client.get(f"/api/projects/{pid}/analyses", headers=ha).json()["analyses"]) == 1


def test_basic_plan_cannot_analyze(client, make_user, media, ai):
    name, h = make_user("basic")
    pid = new_project(client, h)
    r = post(client, h, pid, media["portrait"])
    assert r.status_code == 400 and "Premium" in r.json()["detail"]
    assert not leftovers(name, pid)


def test_monthly_limit(client, make_user, media, ai):
    name, h = make_user("premium")
    pid = new_project(client, h)
    accounts.add_usage(name, "analyses", accounts.limits_for(name)["analyses"])
    r = post(client, h, pid, media["portrait"])
    assert r.status_code == 429 and "limitas" in r.json()["detail"]


def test_one_analysis_at_a_time(client, make_user, media, ai):
    name, h = make_user("premium")
    pid = new_project(client, h)
    srv._jobs["anbusy000001"] = {"id": "anbusy000001", "user": name, "project": pid, "kind": "analyze",
                                 "status": "running", "progress": 0.1, "message": "", "created": time.time(),
                                 "result": None}
    try:
        assert post(client, h, pid, media["portrait"]).status_code == 429
    finally:
        srv._jobs.pop("anbusy000001", None)


def test_not_a_video_rejected_and_deleted(client, make_user, ai):
    name, h = make_user("premium")
    pid = new_project(client, h)
    r = client.post(f"/api/projects/{pid}/analyze", files={"file": ("x.mp4", io.BytesIO(b"<?php echo 1; ?>"))},
                    headers=h)
    assert r.status_code == 400
    assert not leftovers(name, pid)


def test_ai_failure_reports_error_and_keeps_limit(client, make_user, media, mocks, monkeypatch):
    name, h = make_user("premium")
    pid = new_project(client, h)

    def broken(kw):
        raise RuntimeError("tinklas")
    mocks["ai_client"] = fake_ai(broken)
    monkeypatch.setattr(analyzer.video_editor, "transcribe", lambda *a, **k: ([], [], "lt"))
    st = wait_job(client, h, post(client, h, pid, media["portrait"]).json())
    assert st["status"] == "error"
    assert client.get(f"/api/projects/{pid}/analyses", headers=h).json()["left"] == 30  # nepavykusi – neskaičiuojama
    assert not leftovers(name, pid)


# ---------- scenarijai vartotojo sričiai ----------
def test_scripts_are_for_users_niche_and_niche_is_remembered(client, make_user, media, ai):
    name, h = make_user("premium")
    pid = new_project(client, h)
    r = post(client, h, pid, media["portrait"], topic="", niche="Valymo paslaugos biurams Vilniuje")
    st = wait_job(client, h, r.json())
    assert st["status"] == "done", st
    assert st["result"]["niche"] == "Valymo paslaugos biurams Vilniuje"
    system, msg = ai[0]["messages"][0]["content"], ai[0]["messages"][1]["content"]
    assert "user_niche" in system and f"{analyzer.SCRIPTS} NEW ORIGINAL scripts" in system
    assert "NEVER its subject" in system                                     # ne svetimo video tema
    assert json.loads(msg[0]["text"])["user_niche"] == "Valymo paslaugos biurams Vilniuje"
    assert client.get(f"/api/projects/{pid}/analyses", headers=h).json()["niche"] == "Valymo paslaugos biurams Vilniuje"
    # kitą kartą sritis nebūtina – imama įsiminta
    r = post(client, h, pid, media["portrait"], topic="")
    st = wait_job(client, h, r.json())
    assert st["result"]["niche"] == "Valymo paslaugos biurams Vilniuje"


def test_niche_required_when_unknown(client, make_user, media, ai):
    name, h = make_user("premium")
    pid = new_project(client, h)
    r = post(client, h, pid, media["portrait"], topic="")
    assert r.status_code == 400 and "sritį" in r.json()["detail"]
    assert not leftovers(name, pid) and not ai


def test_niche_is_private_to_user(client, make_user, media, ai):
    _, ha = make_user("premium")
    _, hb = make_user("premium")
    pa, pb = new_project(client, ha), new_project(client, hb)
    wait_job(client, ha, post(client, ha, pa, media["portrait"], niche="Kirpykla <b>").json())
    assert client.get(f"/api/projects/{pb}/analyses", headers=hb).json()["niche"] == ""
    assert post(client, hb, pb, media["portrait"], topic="").status_code == 400
