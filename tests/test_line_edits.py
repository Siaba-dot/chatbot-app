"""✍ Pataisyti titrai turi patekti į sukurtą video – ir tada, kai medžiaga paruošiama iš naujo."""
import os

from api import server
from conftest import new_project, upload, wait_job

TEXT = "Labas, čia mūsų video. Ateikite pas mus!"


def _prepared(client, h, media):
    pid = new_project(client, h)
    upload(client, h, pid, media["portrait"])
    client.put(f"/api/projects/{pid}/settings", json={"settings": {"subtitle_text": TEXT}}, headers=h)
    assert wait_job(client, h, client.post(f"/api/projects/{pid}/prepare", headers=h).json())["status"] == "done"
    lines = [t for _, _, t in client.get(f"/api/projects/{pid}", headers=h).json()["lines"]]
    assert lines
    edited = ["Sveiki, čia pataisyta eilutė."] + lines[1:]
    r = client.put(f"/api/projects/{pid}/lines", json={"lines": edited}, headers=h)
    assert r.status_code == 200 and r.json()["line_texts"] == edited
    return pid, edited


def _render_words(client, name, h, pid):
    st = wait_job(client, h, client.post(f"/api/projects/{pid}/render", json={"quick": True}, headers=h).json(),
                  timeout=400)
    assert st["status"] == "done", st
    plan = server._load({"username": name}, pid)["plan_cache"]["plan"]
    return " ".join(w for w, _, _ in plan["words"]).replace("*", "")


def test_edited_lines_survive_reprepare_on_render(client, make_user, media):
    name, h = make_user("basic")
    pid, edited = _prepared(client, h, media)
    os.unlink(server._prep_path({"username": name}, pid))  # medžiaga paruošiama iš naujo kuriant video
    assert "pataisyta" in _render_words(client, name, h, pid)
    assert client.get(f"/api/projects/{pid}", headers=h).json()["line_texts"] == edited


def test_edited_lines_survive_format_settings_change(client, make_user, media):
    name, h = make_user("basic")
    pid, edited = _prepared(client, h, media)
    p = client.put(f"/api/projects/{pid}/settings", json={"settings": {"remove_silence": False}}, headers=h).json()
    assert not p["prepared"]
    assert "pataisyta" in _render_words(client, name, h, pid)
    assert client.get(f"/api/projects/{pid}", headers=h).json()["line_texts"] == edited


def test_new_subtitle_text_drops_old_edits(client, make_user, media):
    name, h = make_user("basic")
    pid, _ = _prepared(client, h, media)
    client.put(f"/api/projects/{pid}/settings", json={"settings": {"subtitle_text": "Visai kitas tekstas."}},
               headers=h)
    words = _render_words(client, name, h, pid)
    assert "pataisyta" not in words and "kitas" in words


def test_other_user_cannot_edit_lines(client, make_user, media):
    _, h = make_user("basic")
    _, h2 = make_user("basic")
    pid, _ = _prepared(client, h, media)
    assert client.put(f"/api/projects/{pid}/lines", json={"lines": ["x"]}, headers=h2).status_code == 404
