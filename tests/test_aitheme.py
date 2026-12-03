"""🤖 DI ir automatizavimo grafika: kur dedama, kaip piešiama, ekrano įrašo rėmelis, nustatymai ir kūrimas."""
import os
import subprocess

import numpy as np
import pytest
from PIL import Image

import aitheme
import animations
import engine
import video_editor
from conftest import ff, new_project, upload, wait_job


def words_of(text, start=0.0, step=0.4):
    out, t = [], start
    for w in text.split():
        out.append((w, round(t, 2), round(t + step * 0.9, 2)))
        t += step
    return out


TALK = words_of("Anksčiau rankomis užtrukdavo 2 val. Dabar su DI tik 5 min. Tai labai patogu. "
                "Paklausiau ChatGPT, kaip atsakyti klientams. Jis pasiūlė trumpą šabloną. "
                "Tai buvo tikrai naudingas ir paprastas patarimas. "
                "Mano automatizavimo scenarijus paprastas: gaunu laišką, tada DI parašo atsakymą ir įrašo į lentelę. "
                "Taip sutaupau 10 val. per savaitę.")


# ---------- kur dedama ----------
def test_auto_plan_finds_each_kind_once():
    plan = aitheme.auto_plan(TALK, list(aitheme.KINDS))
    kinds = {p["kind"]: p for p in plan}
    assert set(kinds) == set(aitheme.KINDS), plan
    assert kinds["beforeafter"]["title"] == "2 val." and kinds["beforeafter"]["value"] == "5 min."
    assert kinds["saving"]["value"] == "10 val." and kinds["saving"]["title"] == "sutaupyta"
    assert kinds["flow"]["text"].split(" → ")[:3] == ["gaunu laišką", "DI parašo atsakymą", "įrašo į lentelę"]
    assert "ChatGPT" in kinds["aichat"]["title"] and "šabloną" in kinds["aichat"]["text"]
    ts = sorted(p["t"] for p in plan)
    assert all(b - a >= 4.0 for a, b in zip(ts, ts[1:]))                    # nesikerta


def test_nothing_invented_without_reason():
    calm = words_of("Šiandien papasakosiu apie savo dieną. Buvo labai gražu.")
    assert aitheme.auto_plan(calm, list(aitheme.KINDS)) == []
    assert aitheme.auto_plan(TALK, []) == []
    assert aitheme.auto_plan(words_of("Sutaupau daug laiko."), ["saving"]) == []  # be skaičiaus – nėra skaitiklio


def test_flow_steps():
    assert aitheme.flow_steps("Gaunu užsakymą → DI sukuria sąskaitą → išsiunčia klientui") == \
        ["Gaunu užsakymą", "DI sukuria sąskaitą", "išsiunčia klientui"]
    assert len(aitheme.flow_steps("a, b, c, d, e, f")) == 4


def test_prompt_item_only_when_on_and_safe_word():
    assert aitheme.prompt_item(TALK, {"on": False, "text": "x"}) is None
    assert aitheme.prompt_item(TALK, {"on": True, "text": "  "}) is None
    it = aitheme.prompt_item(TALK, {"on": True, "text": "Tu esi asistentė", "word": "{\\b1}PRO\\NMPT"})
    assert it["t"] == round(TALK[-1][2] - 3.2, 2) and it["value"] == "b1PRONMPT"


# ---------- piešimas ----------
EVIL = "{\\pos(0,0)}\\N{\\fs500}<script>"


@pytest.mark.parametrize("kind", list(aitheme.ASS_KINDS))
def test_every_kind_draws_and_escapes_text(kind):
    it = {"kind": kind, "t": 1.0, "title": EVIL, "text": EVIL + " → " + EVIL, "value": EVIL}
    ev = aitheme.ass_events(it, 1080, 1920, "22D3EE")
    assert ev and all(e.startswith("Dialogue:") for e in ev)
    body = "\n".join(e.split(",,", 1)[1] for e in ev)
    assert "{\\pos(0,0)}" not in body and "{\\fs500}" not in body          # naudotojo tekstas – ne ASS komandos


def test_checklist_steps_stay_until_end():
    cards = [(2.0, "1. Prisijunk"), (4.0, "2. Sukurk scenarijų"), (6.0, "3. Paleisk")]
    ev = aitheme.checklist_events(cards, 1080, 1920, 20.0, "22D3EE")
    assert sum("✓" in e for e in ev) == 3 and all("0:00:20.00" in e for e in ev)
    assert aitheme.checklist_events([], 1080, 1920, 20.0, "22D3EE") == []
    ass = animations.animations_ass({"cards": cards, "checklist": True}, 1080, 1920, 20.0, "22D3EE")
    assert "Prisijunk" in ass and "\\move(" in ass


def test_render_all_graphics_on_video(tmp_path):
    gfx = [dict(p) for p in aitheme.auto_plan(TALK, list(aitheme.KINDS))]
    gfx.append(aitheme.prompt_item(TALK, {"on": True, "text": "Tu esi mano asistentė. Atsakyk trumpai."}))
    ap = str(tmp_path / "a.ass")
    open(ap, "w", encoding="utf-8").write(animations.animations_ass({}, 540, 960, 40.0, "22D3EE", gfx=gfx))
    out = str(tmp_path / "o.mp4")
    ff("-f", "lavfi", "-i", "color=c=0x334455:s=540x960:r=10:d=40", "-vf",
       f"ass={ap}:fontsdir={video_editor.FONT_DIR}", "-pix_fmt", "yuv420p", out)
    assert abs(video_editor.probe(out)["duration"] - 40) < 0.3


# ---------- ekrano įrašas rėmelyje ----------
@pytest.mark.parametrize("tall", [True, False])
def test_device_panel_has_transparent_screen(tmp_path, tall):
    p = str(tmp_path / "d.png")
    x, y, w, h = aitheme.device_panel(1080, 960, tall, p)
    a = np.asarray(Image.open(p))[..., 3]
    assert a[y + h // 2, x + w // 2] == 0 and a[5, 5] == 255
    assert (h > w) == tall and x >= 0 and y >= 0 and x + w <= 1080 and y + h <= 960


def test_broll_device_mode(tmp_path, media):
    tall = str(tmp_path / "tall.mp4")
    ff("-f", "lavfi", "-i", "color=c=0x10a37f:s=360x640:r=30:d=2", "-pix_fmt", "yuv420p", tall)
    out = engine.overlay_broll(media["portrait"], str(tmp_path / "o.mp4"),
                               [{"path": tall, "t": 0.2, "d": 1.5, "mode": "device"}])
    info, src = video_editor.probe(out), video_editor.probe(media["portrait"])
    assert (info["width"], info["height"]) == (src["width"], src["height"])
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", "1.0", "-i", out, "-frames:v", "1", "-f", "rawvideo",
                          "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    img = np.frombuffer(raw, np.uint8).reshape(info["height"], info["width"], 3)
    px = img[info["height"] // 4, info["width"] // 2].astype(int)
    assert abs(px[0] - 16) < 30 and abs(px[1] - 163) < 30                      # ekrano įrašas telefono ekrane


# ---------- nustatymai ir kūrimas ----------
def test_settings_are_cleaned():
    s = engine.settings_with_defaults({"gfx_kinds": ["aichat", "flow", "../x"], "prompt_card": {
        "on": 1, "text": "x" * 900, "word": "y" * 50}})
    assert s["gfx_kinds"] == ["aichat", "flow"]
    assert s["prompt_card"] == {"on": True, "text": "x" * 400, "word": "y" * 16}
    assert engine.settings_with_defaults({"prompt_card": "blogai"})["prompt_card"]["on"] is False
    o = engine.options()
    assert set(o["ai_gfx"]) == set(aitheme.KINDS) and "DI technologijos" in o["templates"]
    assert o["subtitle_looks"]["tech"] and "device" in o["broll_modes"]


def test_anim_spec_with_ai_graphics_checklist_and_prompt():
    w = TALK + words_of("Pirma prisijunk prie sistemos ir pasiruošk darbui. Antra sukurk scenarijų ir išbandyk jį.",
                          TALK[-1][2] + 0.5)
    s = engine.settings_with_defaults({"gfx_kinds": list(aitheme.KINDS), "anims": {"checklist": True},
                                       "prompt_card": {"on": True, "text": "Mano promptas"}})
    spec = engine.anim_spec(w, s)
    kinds = [g["kind"] for g in spec["gfx"]]
    assert kinds[-1] == "promptcard" and spec["checklist"] and spec["plan"]["cards"]
    assert {"aichat", "flow", "saving", "beforeafter"} <= set(kinds)


def test_render_with_ai_theme(client, make_user, media):
    """Visas kelias: šablonas „DI technologijos“ + DI grafika + prompto kortelė (su pavojingu tekstu)."""
    _, h = make_user("basic")
    pid = new_project(client, h)
    upload(client, h, pid, media["portrait"])
    r = client.put(f"/api/projects/{pid}/settings", json={"settings": {
        "all_formats": False, "template": "DI technologijos", "look": "tech",
        "gfx_kinds": list(aitheme.KINDS), "anims": {"checklist": True},
        "prompt_card": {"on": True, "text": EVIL, "word": EVIL},
        "subtitle_text": "Sutaupau 10 val. per savaitę. Pirma prisijunk. Antra paleisk."}}, headers=h)
    assert r.status_code == 200, r.text
    st = wait_job(client, h, client.post(f"/api/projects/{pid}/render", json={"quick": True}, headers=h).json(), 400)
    assert st["status"] == "done", st
    saved = client.get(f"/api/projects/{pid}", headers=h).json()["settings"]
    assert saved["prompt_card"]["on"] is True and len(saved["prompt_card"]["word"]) <= 16


def test_font_license_bundled():
    assert os.path.exists(os.path.join(video_editor.FONT_DIR, "JetBrainsMono_700Bold.ttf"))
    lic = open(os.path.join(video_editor.FONT_DIR, "licenses", "JetBrainsMono-OFL.txt"), encoding="utf-8").read()
    assert "SIL Open Font License" in lic and "JetBrains" in lic
