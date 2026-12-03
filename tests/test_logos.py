"""🏷 Paminėti logotipai: atpažinimas pagal žodžius, biblioteka (savininkas / kitas vartotojas), animacija, atmintis."""
import io
import os
import subprocess
import sys

import pytest
from PIL import Image

import engine
import fxpack
import logos
from conftest import ff

W = [("Šiandien", 0.0, 0.5), ("naudoju", 0.5, 1.0), ("ChatGPT'ą", 1.0, 1.6), ("ir", 1.6, 1.8), ("Claude", 1.8, 2.2),
     ("Code", 2.2, 2.6), ("automatizavimui.", 6.0, 7.0), ("Chat", 12.0, 12.3), ("GPT", 12.3, 12.6),
     ("chatgpt", 13.0, 13.4), ("Klaudas", 20.0, 20.5)]


def lib(tmp_path):
    return [{"id": "a" * 10, "words": logos.parse_words(logos.PRESETS[0]["words"]), "path": "gpt.png"},
            {"id": "b" * 10, "words": logos.parse_words(logos.PRESETS[1]["words"]), "path": "claude.png"},
            {"id": "c" * 10, "words": logos.parse_words(logos.PRESETS[2]["words"]), "path": "robot.png"}]


def png(color=(217, 119, 87, 255), size=(300, 200), pad=40):
    im = Image.new("RGBA", size, (0, 0, 0, 0))
    im.paste(Image.new("RGBA", (size[0] - 2 * pad, size[1] - 2 * pad), color), (pad, pad))
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


# ---------- atpažinimas ----------
def test_mentions_with_endings_phrases_and_longest_match(tmp_path):
    got = [(m["t"], m["logo"][0]) for m in logos.find_mentions(W, lib(tmp_path))]
    # ChatGPT'ą (galūnė) -> GPT; „Claude Code“ -> robotukas, ne Claude (per arti – praleidžiama, nes LEN);
    # automatizavimui -> robotukas; „Chat GPT“ (du žodžiai) -> GPT; 13 s – tas pats per anksti; „Klaudas“ -> Claude
    assert got == [(1.0, "a"), (6.0, "c"), (12.0, "a"), (20.0, "b")]


def test_claude_code_beats_claude():
    words = [("Claude", 5.0, 5.3), ("Code", 5.3, 5.7)]
    assert [m["logo"][0] for m in logos.find_mentions(words, lib(None))] == ["c"]
    assert [m["logo"][0] for m in logos.find_mentions([("Claude", 5.0, 5.3), ("padeda", 5.3, 5.7)], lib(None))] == ["b"]


def test_parse_words_and_limit():
    assert logos.parse_words("ChatGPT, čat GPT;; a,  ąčę ") == ["chatgpt", "catgpt", "ace"]
    many = [(f"gpt{i}", i * 10.0, i * 10.0 + 0.4) for i in range(20)]
    assert len(logos.find_mentions(many, lib(None))) == logos.MAX_PER_VIDEO


def test_anim_spec_adds_logos_and_respects_switch():
    s = engine.settings_with_defaults({})
    spec = engine.anim_spec(W, s, None, (), lib(None))
    assert [g["kind"] for g in spec["gfx"]] == ["logo3d"] * 4
    s_off = engine.settings_with_defaults({"anims": {"logos": False}})
    assert engine.anim_spec(W, s_off, None, (), lib(None)) is None
    assert engine.anim_spec(W, s, None, (), []) is None          # be logotipų – niekas nesikeičia


# ---------- paruošimas ----------
def test_prepare_trims_and_rejects_bad_files():
    im = logos.prepare(png())
    assert im.size == (220, 120) and im.mode == "RGBA"
    for bad in (b"<?php echo 1; ?>", b"<svg xmlns='http://www.w3.org/2000/svg'/>", png(color=(0, 0, 0, 0))):
        with pytest.raises(ValueError):
            logos.prepare(bad)


# ---------- animacija ----------
def test_logo_animation_draws_logo_at_mention(tmp_path):
    src = str(tmp_path / "v.mp4")
    ff("-f", "lavfi", "-i", "color=c=0x203040:s=360x640:r=30:d=4", "-pix_fmt", "yuv420p", src)
    p = str(tmp_path / "logo.png")
    logos.prepare(png((217, 119, 87, 255))).save(p)
    clip = str(tmp_path / "clip.mp4")
    fxpack._render_item((src, 1.0, {"kind": "logo3d", "t": 1.0, "path": p}, clip, 360, 640, 30, 1.0))
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", "1.0", "-i", clip, "-frames:v", "1", "-f", "rawvideo",
                          "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    img = Image.frombytes("RGB", (360, 640), raw)
    colors = img.getcolors(360 * 640)
    assert any(c[0] > 200 and abs(c[1][0] - 217) < 30 and abs(c[1][1] - 119) < 30 for c in colors)  # logotipas
    assert any(c[0] > 500 and min(c[1]) > 235 for c in colors)                                     # balta plytelė
    assert fxpack.sfx_events([{"kind": "logo3d", "t": 1.0}])


def test_late_logo_in_long_video_memory(tmp_path):
    """Logotipas 85-ą sekundę 90 s video: atmintis nepriklauso nuo vietos video (serveryje 4 GB)."""
    src = str(tmp_path / "long.mp4")
    ff("-f", "lavfi", "-i", "testsrc2=s=540x960:r=30:d=90", "-c:v", "libx264", "-preset", "ultrafast",
       "-pix_fmt", "yuv420p", src)
    p = str(tmp_path / "logo.png")
    logos.prepare(png()).save(p)
    code = ("import resource, sys; sys.path.insert(0, sys.argv[1]); import fxpack;"
            "fxpack.apply_spins(sys.argv[2], [{'kind': 'logo3d', 't': 85.0, 'path': sys.argv[3]}], sys.argv[4],"
            " 540, 960, 30, sys.argv[5]);"
            "hwm = [l for l in open('/proc/self/status') if l.startswith('VmHWM')][0].split()[1];"
            "print(int(hwm) // 1024, resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss // 1024)")
    out = subprocess.run([sys.executable, "-c", code, fxpack.geom.__file__.rsplit(os.sep, 1)[0], src, p,
                          str(tmp_path / "out.mp4"), str(tmp_path)], capture_output=True, text=True, check=True)
    py_mb, ff_mb = (int(x) for x in out.stdout.split()[-2:])
    assert py_mb < 500 and ff_mb < 500, out.stdout


# ---------- API: savininkas ir kitas vartotojas ----------
def add(client, h, data=None, name="ChatGPT", words="ChatGPT, chat GPT", fname="logo.png"):
    return client.post("/api/logos", files={"file": (fname, io.BytesIO(data or png()))},
                       data={"name": name, "words": words}, headers=h)


def test_owner_adds_lists_views_and_deletes(client, make_user):
    _, h = make_user("basic")
    r = add(client, h, fname="../../evil.png", name="<b>ChatGPT</b>")
    assert r.status_code == 200, r.text
    lg = r.json()["logos"][0]
    assert lg["name"] == "bChatGPTb" and "path" not in lg and len(r.json()["presets"]) == 3
    img = client.get(f"/api/logos/{lg['id']}/image", headers=h)
    assert img.status_code == 200 and img.headers["content-type"] == "image/png"
    assert client.delete(f"/api/logos/{lg['id']}", headers=h).json()["logos"] == []
    assert client.get(f"/api/logos/{lg['id']}/image", headers=h).status_code == 404


def test_other_user_cannot_see_or_delete(client, make_user):
    _, ha = make_user("basic")
    _, hb = make_user("basic")
    lid = add(client, ha).json()["logos"][0]["id"]
    assert client.get("/api/logos", headers=hb).json()["logos"] == []
    assert client.get(f"/api/logos/{lid}/image", headers=hb).status_code == 404
    assert client.delete(f"/api/logos/{lid}", headers=hb).status_code == 404
    assert len(client.get("/api/logos", headers=ha).json()["logos"]) == 1
    assert client.get("/api/logos").status_code == 401
    assert client.post("/api/logos", files={"file": ("x.png", io.BytesIO(png()))}).status_code == 401


def test_bad_inputs(client, make_user, monkeypatch):
    _, h = make_user("basic")
    assert add(client, h, data=b"<?php echo 1; ?>").status_code == 400
    assert add(client, h, words="ab, ,").status_code == 400
    for bad in ("..%2F..%2Fx", "x" * 10, "../index"):
        assert client.get(f"/api/logos/{bad}/image", headers=h).status_code == 404
        assert client.delete(f"/api/logos/{bad}", headers=h).status_code in (404, 405)
    monkeypatch.setattr(logos, "MAX_BYTES", 100)
    assert add(client, h).status_code == 413


def test_logo_count_limit(client, make_user, monkeypatch):
    _, h = make_user("basic")
    monkeypatch.setattr(logos, "MAX_LOGOS", 2)
    assert add(client, h).status_code == 200 and add(client, h).status_code == 200
    r = add(client, h)
    assert r.status_code == 400 and "Daugiausia" in r.json()["detail"]


def test_render_shows_uploaded_logo_when_mentioned(client, make_user, media, monkeypatch):
    """Visas kelias: logotipas įkeltas -> video tekste „ChatGPT“ -> peržiūroje logotipas tą akimirką."""
    from conftest import new_project, upload, wait_job
    seen = []
    real = fxpack.apply_spins
    monkeypatch.setattr(fxpack, "apply_spins", lambda path, items, *a, **k: seen.append(items) or real(path, items, *a, **k))
    _, h = make_user("basic")
    add(client, h)
    pid = new_project(client, h)
    upload(client, h, pid, media["portrait"])
    client.put(f"/api/projects/{pid}/settings", json={"settings": {
        "all_formats": False, "subtitle_text": "Šiandien ChatGPT padeda man kurti."}}, headers=h)
    st = wait_job(client, h, client.post(f"/api/projects/{pid}/render", json={"quick": True}, headers=h).json(), 400)
    assert st["status"] == "done", st
    assert [it["kind"] for it in seen[-1]] == ["logo3d"]
    client.put(f"/api/projects/{pid}/settings", json={"settings": {"anims": {"logos": False}}}, headers=h)
    seen.clear()
    st = wait_job(client, h, client.post(f"/api/projects/{pid}/render", json={"quick": True}, headers=h).json(), 400)
    assert st["status"] == "done" and not seen                      # išjungus – logotipo nėra
