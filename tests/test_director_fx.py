"""💬 AI režisierius deda efektus, grafiką ir animacijas ant savo video; savą sceną keičia tik aiškiai paprašius."""
import os

import director_fx
import server as srv
from conftest import fake_ai, new_project, upload
from test_director import calls, scripted


def _own(client, h, media):
    pid = new_project(client, h)
    return pid, upload(client, h, pid, media["portrait"])["clips"][0]


def _ask(client, h, mocks, pid, *steps):
    handler, _ = scripted(*steps)
    mocks["ai_client"] = fake_ai(handler)
    return client.post(f"/api/projects/{pid}/director", json={"message": "pridėk efektų"}, headers=h).json()


def test_director_adds_effects_graphics_and_animations_on_own_video(client, make_user, mocks, media):
    _, h = make_user("premium")
    pid, clip = _own(client, h, media)
    r = _ask(client, h, mocks, pid,
             calls(("add_effect", {"kind": "ring3d", "t": 1.2}),
                   ("add_effect", {"kind": "word3d", "t": 0.4, "text": "SVARBU", "color": "#FFCC00"}),
                   ("add_effect", {"kind": "word3d", "t": 2}),                       # be žodžio – atmetama
                   ("add_effect", {"kind": "report2office", "t": 1}),                # reikia duomenų – ne AI'ui
                   ("set_graphics", {"add": ["chart", "nera"]}),
                   ("set_animations", {"on": ["stickers", "outro"], "bubbles": True, "punch": False})),
             "Pridėjau žiedą, žodį, grafiką ir animacijas.")
    s = r["project"]["settings"]
    assert [(i["kind"], i.get("text")) for i in s["fx_items"]] == [("word3d", "SVARBU"), ("ring3d", None)]
    assert "x" not in s["fx_items"][1]                                     # žiedo taikinį ras pati studija
    assert s["gfx_kinds"] == ["chart"]
    assert s["anims"]["stickers"] and s["anims"]["outro"] and s["bubbles"] and not s["punch"]
    assert r["project"]["clips"][0]["id"] == clip["id"]                    # originalus video liko
    assert any("efektas" in d for d in r["done"]) and r["preview"]

    rid = s["fx_items"][1]["id"]
    r = _ask(client, h, mocks, pid, calls(("remove_effect", {"id": rid})), "Pašalinau žiedą.")
    assert [i["kind"] for i in r["project"]["settings"]["fx_items"]] == ["word3d"]


def test_director_sees_effect_catalog_and_state(client, make_user, mocks, media):
    _, h = make_user("premium")
    pid, _ = _own(client, h, media)
    seen = []
    step, _ = scripted(calls(("no_change", {"reason": "klausimas"})), "Gerai.")

    def handler(kw):
        seen.append({"tools": kw["tools"], "system": kw["messages"][0]["content"], "ask": kw["messages"][-1]["content"]})
        return step(kw)
    mocks["ai_client"] = fake_ai(handler)
    client.post(f"/api/projects/{pid}/director", json={"message": "kokie efektai yra?"}, headers=h)
    names = [t["function"]["name"] for t in seen[0]["tools"]]
    assert set(director_fx.NAMES) <= set(names)
    system = seen[0]["system"]
    assert "ring3d" in system and "timeline_effects" in system and "own footage" in system
    assert '"fx"' in seen[0]["ask"]                     # mato esamus efektus


def test_director_replaces_own_scene_only_when_asked_and_keeps_file(client, make_user, mocks, media):
    name, h = make_user("premium")
    pid, clip = _own(client, h, media)
    own_path = srv._load({"username": name}, pid)["clips"][0]["path"]
    r = _ask(client, h, mocks, pid, calls(("replace_scene", {"clip_id": clip["id"], "query": "coffee"})), "Ne.")
    assert r["actions"] == []
    r = _ask(client, h, mocks, pid,
             calls(("replace_scene", {"clip_id": clip["id"], "query": "coffee pour", "replace_own": True})),
             "Pakeičiau jūsų sceną.")
    assert r["actions"] == ["replace_scene"] and r["project"]["clips"][0]["name"] == "🎞 coffee pour"
    assert os.path.exists(own_path)                                         # originalus failas neištrintas


def test_director_fx_other_user_cannot_use_project(client, make_user, mocks, media):
    _, h = make_user("premium")
    pid, _ = _own(client, h, media)
    _, h2 = make_user("premium")
    mocks["ai_client"] = fake_ai(scripted(calls(("add_effect", {"kind": "ring3d", "t": 1})), "x")[0])
    assert client.post(f"/api/projects/{pid}/director", json={"message": "x"}, headers=h2).status_code == 404
    assert client.get(f"/api/projects/{pid}", headers=h).json()["settings"]["fx_items"] == []
