"""📊 Tikri video rezultatai iš statistikos ekrano nuotraukų: skaičių skaitymas, rodikliai, teisės, limitai.

AI ir kalbos atpažinimas imituojami (conftest.fake_ai).
"""
import io
import json
import types

import pytest
from PIL import Image

import analyzer
import server as srv
from conftest import fake_ai, new_project, wait_job

ANALYSIS = {"summary": "Patarimai", "first3": {"what": "Veidas", "why": "Smalsumas", "score": 8},
            "structure": [{"from": 0, "to": 3, "part": "Kabliukas", "what": "Klausimas"},
                          {"from": 3, "to": 9, "part": "Vertė", "what": "Ilgas sąrašas"}],
            "new_script": {"text": "Ar žinote…"}}
STATS = {"platform": "Instagram", "views": "12,3 tūkst.", "followers": "4 100", "likes": 640, "comments": "35",
         "shares": "1.2K", "saves": 210, "follows": 18, "avg_watch_s": "4,6", "full_watch_pct": "18%",
         "retention": [{"at": 0, "pct": 100}, {"at": 3, "pct": 61}, {"at": 5, "pct": 32}, {"at": 99, "pct": 5}],
         "drops": [{"at": 3.2, "what": "Prasideda ilgas sąrašas", "why": "Nėra naujo kabliuko"}],
         "verdict": "Video pasiekė daug naujų žmonių, bet po 3 s dauguma išėjo.",
         "lessons": ["Po 3 s – naujas klausimas", 7]}


def png(color=(20, 30, 40)):
    buf = io.BytesIO()
    Image.new("RGB", (600, 1000), color).save(buf, "PNG")
    return buf.getvalue()


@pytest.fixture()
def ai(mocks, monkeypatch):
    seen = []

    def handler(kw):
        seen.append(kw)
        stats = "analytics screenshots" in kw["messages"][0]["content"]
        return types.SimpleNamespace(content=json.dumps(STATS if stats else ANALYSIS, ensure_ascii=False))
    mocks["ai_client"] = fake_ai(handler)
    monkeypatch.setattr(analyzer.video_editor, "transcribe",
                        lambda path, client, language=None: ([], [("Labas, trys patarimai", 0.2, 2.5)], "lt"))
    return seen


def analysis(client, h, media):
    pid = new_project(client, h)
    with open(media["portrait"], "rb") as f:
        r = client.post(f"/api/projects/{pid}/analyze", files={"file": ("v.mp4", f)},
                        data={"niche": "manikiūro salonas"}, headers=h)
    st = wait_job(client, h, r.json())
    assert st["status"] == "done", st
    return pid, st["result"]


def send(client, h, pid, aid, images):
    return client.post(f"/api/projects/{pid}/analyses/{aid}/stats", headers=h,
                       files=[("files", (f"s{i}.png", d, "image/png")) for i, d in enumerate(images)])


def test_clean_stats_numbers_and_derived_metrics():
    s = analyzer.clean_stats(STATS, 10.0)
    assert s["views"] == 12300 and s["followers"] == 4100 and s["shares"] == 1200 and s["comments"] == 35
    assert s["avg_watch_s"] == 4.6 and s["full_watch_pct"] == 18.0 and s["watch_pct"] == 46
    assert s["views_per_follower"] == 3.0                                        # pasiekė ne tik sekėjus
    assert s["engagement_pct"] == round(100 * (640 + 35 + 1200 + 210) / 12300, 1)  # skaičiuoja serveris
    assert [p["at"] for p in s["retention"]] == [0, 3, 5]                         # už video ribų – išmesta
    assert s["lessons"] == ["Po 3 s – naujas klausimas"]
    empty = analyzer.clean_stats({"views": "daug", "full_watch_pct": 300, "retention": "x"}, 10)
    assert empty["views"] is None and empty["full_watch_pct"] is None and empty["engagement_pct"] is None


def test_owner_adds_real_results_to_analysis(client, make_user, media, ai):
    name, h = make_user("premium")
    pid, a = analysis(client, h, media)
    r = send(client, h, pid, a["id"], [png(), png((200, 200, 200))])
    assert r.status_code == 200, r.text
    s = r.json()["stats"]
    assert s["views"] == 12300 and s["drops"][0]["what"].startswith("Prasideda") and s["platform"] == "Instagram"
    call = ai[-1]
    imgs = [p for p in call["messages"][1]["content"] if p["type"] == "image_url"]
    assert len(imgs) == 2 and imgs[0]["image_url"]["url"].startswith("data:image/jpeg;base64,")
    assert "Ilgas sąrašas" in call["messages"][1]["content"][0]["text"]        # AI mato video struktūrą
    assert call["temperature"] == 0
    saved = client.get(f"/api/projects/{pid}/analyses", headers=h).json()["analyses"][0]
    assert saved["stats"]["followers"] == 4100
    assert all(not f.startswith("s0") for f in __import__("os").listdir(srv._pdir({"username": name}, pid)))  # nuotraukos nesaugomos
    r = client.delete(f"/api/projects/{pid}/analyses/{a['id']}/stats", headers=h)
    assert r.status_code == 200 and "stats" not in r.json()


def test_stats_rejections(client, make_user, media, ai, mocks):
    _, h = make_user("premium")
    pid, a = analysis(client, h, media)
    assert send(client, h, pid, a["id"], [b"not an image"]).status_code == 400
    assert send(client, h, pid, a["id"], [png()] * 5).status_code == 400
    assert send(client, h, pid, a["id"], [b"\x89PNG" + b"0" * (11 * 1024 * 1024)]).status_code == 413
    assert send(client, h, pid, "nera000000", [png()]).status_code == 404
    mocks["ai_client"] = fake_ai(lambda kw: types.SimpleNamespace(content=json.dumps({"verdict": "?"})))
    r = send(client, h, pid, a["id"], [png()])
    assert r.status_code == 400 and "Insights" in r.json()["detail"]            # skaičių nerasta – neišsaugota


def test_other_user_anonymous_and_basic_plan_blocked(client, make_user, media, ai):
    name, h = make_user("premium")
    pid, a = analysis(client, h, media)
    _, hb = make_user("premium")
    assert send(client, hb, pid, a["id"], [png()]).status_code == 404
    assert client.delete(f"/api/projects/{pid}/analyses/{a['id']}/stats", headers=hb).status_code == 404
    assert client.post(f"/api/projects/{pid}/analyses/{a['id']}/stats",
                       files=[("files", ("s.png", png(), "image/png"))]).status_code == 401
    _, hc = make_user("basic")
    assert send(client, hc, new_project(client, hc), "x", [png()]).status_code == 404
    from api import analysis_routes
    analysis_routes._busy.add(name)                                             # ankstesnė dar skaitoma
    try:
        assert send(client, h, pid, a["id"], [png()]).status_code == 429
    finally:
        analysis_routes._busy.discard(name)


def test_basic_plan_gets_premium_message(client, make_user, media, ai):
    name, h = make_user("premium")
    pid, a = analysis(client, h, media)
    users = __import__("accounts").managed_users()
    users[name]["plan"] = "basic"
    __import__("accounts").save_managed_users(users)
    r = send(client, h, pid, a["id"], [png()])
    assert r.status_code == 400 and "Premium" in r.json()["detail"]
