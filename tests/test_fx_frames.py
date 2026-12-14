"""🎞 3D efektai ir kadrų išgavimas: efektai ties įrašo pabaiga, po pauzių iškirpimo / pagreitinimo / trumpinimo,
kai garsas ar įgarsinimas ilgesnis už vaizdą. Klaida „Nepavyko paimti kadrų efektui“ (efektai ties 1, 7, 15 ir 22 s)
atsirasdavo, nes efekto vieta buvo tikrinama pagal konteinerio / įgarsinimo trukmę, o ne pagal tikrus vaizdo kadrus,
ir vieno efekto klaida sustabdydavo visą montažą."""
import logging
import os
import subprocess
import tempfile

import pytest
from PIL import Image

import accents
import director_fx
import frame_io
import fxpack
import logos
import officefx
import reels_studio
import screenfx
from conftest import fake_ai, new_project, upload, wait_job
from test_director import calls, scripted

W, H, FPS = 180, 320, 15


def ff(*a):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *a], check=True)


@pytest.fixture(scope="module")
def vids():
    """Trumpi įrašai: 6 s vaizdas su 6 s garsu, tas pats vaizdas su 14 s garsu (mp4 ir mkv), 14 s įgarsinimas."""
    d = tempfile.mkdtemp(prefix="fx-frames-")
    v = {k: os.path.join(d, n) for k, n in (("short", "short.mp4"), ("long_audio", "long_audio.mp4"),
                                             ("long_audio_mkv", "long_audio.mkv"), ("vo", "vo.wav"))}
    ff("-f", "lavfi", "-i", f"testsrc2=s={W}x{H}:r={FPS}:d=6", "-f", "lavfi", "-i", "sine=f=300:d=6",
       "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", v["short"])
    ff("-f", "lavfi", "-i", f"testsrc2=s={W}x{H}:r={FPS}:d=6", "-f", "lavfi", "-i", "sine=f=300:d=14",
       "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", v["long_audio"])
    ff("-i", v["long_audio"], "-c", "copy", v["long_audio_mkv"])
    ff("-f", "lavfi", "-i", "sine=f=500:d=14", v["vo"])
    v["dir"] = d
    return v


# ---------- tikroji vaizdo trukmė ----------
def test_video_end_is_last_frame_not_container(vids):
    """Konteinerio trukmė = ilgiausias srautas (garsas 14 s), o kadrų – tik 6 s."""
    for k in ("short", "long_audio", "long_audio_mkv"):
        assert abs(frame_io.video_end(vids[k]) - 6.0) < 0.1, k


def test_grab_past_end_logs_ffmpeg_diagnostics(vids, caplog):
    with caplog.at_level(logging.ERROR, logger="reels.fx"):
        with pytest.raises(frame_io.FrameError) as e:
            frame_io.grab(vids["long_audio"], 7.0, 2.0, W, H, FPS)
    assert "7,0" not in str(e.value) and "vaizdas baigiasi 6.0 s" in str(e.value)
    rec = caplog.text
    for part in ("returncode=", "stderr=", "video_end=6.0", "t=7.000", "d=2.000", f"{W}x{H}", "kadrų=0"):
        assert part in rec, part
    assert len(frame_io.grab(vids["short"], 5.5, 2.0, W, H, FPS)) >= 2   # dalis kadrų ties pabaiga – tinka


def test_grab_reports_ffmpeg_error_and_returncode(caplog, tmp_path):
    bad = tmp_path / "bad.mp4"
    bad.write_bytes(b"ne video")
    with caplog.at_level(logging.ERROR, logger="reels.fx"):
        with pytest.raises(frame_io.FrameError):
            frame_io.grab(str(bad), 0.0, 1.0, W, H, FPS)
    assert "returncode=1" in caplog.text and "Invalid data" in caplog.text


# ---------- laikų perskaičiavimas ----------
def test_fit_spins_moves_or_skips_effects_without_frames():
    items = [{"kind": "gold3d", "t": 1.0}, {"kind": "phone3d", "t": 7.0}, {"kind": "frame3d", "t": 15.0},
             {"kind": "laptop3d", "t": 22.0}]
    kept, notes = fxpack.fit_spins(items, 22.0)          # 22 s efektas – baigtųsi 25,2 s → 18,8 s
    assert [(i["kind"], i["t"]) for i in kept] == [("gold3d", 1.0), ("phone3d", 7.0), ("frame3d", 15.0),
                                                   ("laptop3d", 18.8)]
    assert notes == [{"kind": "laptop3d", "t": 22.0, "end": 22.0, "status": "moved", "to": 18.8,
                      "reason": "vaizdas baigiasi 22.0 s – efektas perkeltas į 18.8 s"}]
    kept, notes = fxpack.fit_spins(items, 18.4)          # 15,2 s užimta 15 s efekto – praleidžiama
    assert [n["status"] for n in notes] == ["skipped"] and len(kept) == 3
    kept, notes = fxpack.fit_spins(items, 12.0)          # 15 s → 10,2 s; 22 s – vieta jau užimta
    assert [(i["kind"], i["t"]) for i in kept] == [("gold3d", 1.0), ("phone3d", 7.0), ("frame3d", 10.2)]
    assert [(n["kind"], n["status"]) for n in notes] == [("frame3d", "moved"), ("laptop3d", "skipped")]
    kept, notes = fxpack.fit_spins([{"kind": "laptop3d", "t": 0.0}], 1.0)   # video trumpesnis už pusę efekto
    assert kept == [] and notes[0]["status"] == "skipped"
    assert fxpack.fit_spins([{"kind": "word3d", "t": 4.0, "dur": 1.0}], 5.0)[1] == []   # dur – efekto trukmė


def test_fit_plan_after_pause_cut_speed_and_length_limit():
    """Planas – montažo laiku; pagreitinus ir apribojus trukmę efektai perskaičiuojami galutiniam video."""
    gfx = [{"kind": "phone3d", "t": 1.0}, {"kind": "chart", "t": 2.0}, {"kind": "laptop3d", "t": 20.0}]
    out, rep = fxpack.fit_plan(gfx, 20.0, speed=1.25)     # 20 s sumontuota → 16 s galutinis
    assert rep["video_end"] == 16.0
    lap = next(g for g in out if g["kind"] == "laptop3d")
    assert abs(lap["t"] / 1.25 + fxpack.LEN["laptop3d"] - 16.0) < 0.01           # baigiasi kartu su vaizdu
    assert any(g["kind"] == "chart" for g in out)                                  # ne 3D – nekeičiama
    out, rep = fxpack.fit_plan(gfx, 20.0, speed=1.0, max_length=8)                 # „trukmė 8 s“
    assert rep["video_end"] == 8.0 and next(g for g in out if g["kind"] == "laptop3d")["t"] == 4.8


# ---------- visi 3D efektai, naudojantys tą patį kadrų mechanizmą ----------
def _item(kind, tmp):
    it = {"kind": kind, "text": "Labas"}
    if kind == logos.KIND:
        p = os.path.join(tmp, "logo.png")
        Image.new("RGBA", (120, 80), (217, 119, 87, 255)).save(p)
        it["path"] = p
    if kind == officefx.KIND:
        it["data"] = officefx.clean(None)
        it["dur"] = 2.0
    return it


@pytest.mark.parametrize("kind", fxpack.SPIN_KINDS)
def test_every_3d_effect_past_end_fails_alone_with_reason(vids, kind):
    """Efektas už paskutinio kadro – aiški priežastis, o ne visos programos klaida."""
    d = tempfile.mkdtemp(dir=vids["dir"])
    clip, err = fxpack._render_item((vids["long_audio"], 8.0, _item(kind, d), os.path.join(d, "c.mp4"), W, H, FPS,
                                     1.0))
    assert clip is None and "vaizdas baigiasi 6.0 s" in err, err


@pytest.mark.parametrize("kind", fxpack.SPIN_KINDS)
def test_every_3d_effect_at_very_end_renders(vids, kind):
    """Efektas, prasidedantis 0,4 s iki pabaigos: kadrų mažiau nei efekto trukmė – vis tiek sukuriamas."""
    d = tempfile.mkdtemp(dir=vids["dir"])
    it = _item(kind, d)
    clip, err = fxpack._render_item((vids["short"], 5.6, it, os.path.join(d, "c.mp4"), W, H, FPS, 1.0))
    assert err is None and os.path.getsize(clip) > 500, err


# ---------- vieno efekto klaida nestabdo montažo ----------
def test_one_failing_effect_keeps_the_rest(vids, monkeypatch):
    real = accents.render

    def boom(path, t, it, *a, **k):
        if it.get("text") == "KLAIDA":
            raise RuntimeError("netikėta")
        return real(path, t, it, *a, **k)
    monkeypatch.setattr(accents, "render", boom)
    monkeypatch.setattr(os, "cpu_count", lambda: 1)        # be procesų – kad imitacija galiotų
    d = tempfile.mkdtemp(dir=vids["dir"])
    items = [{"kind": "word3d", "t": 0.5, "text": "Labas"}, {"kind": "word3d", "t": 3.0, "text": "KLAIDA"}]
    failed = []
    out = fxpack.apply_spins(vids["short"], items, os.path.join(d, "o.mp4"), W, H, FPS, d, failed=failed)
    assert out.endswith("o.mp4") and os.path.getsize(out) > 1000
    assert failed == [{"kind": "word3d", "t": 3.0, "reason": "Nepavyko sukurti efekto"}]


# ---------- vartotojos atvejis: efektai ties 1, 7, 15 ir 22 s ----------
@pytest.mark.parametrize("case", ["voiceover", "long_audio", "speed_and_length"])
def test_user_case_effects_at_1_7_15_22(vids, case):
    """Video po montažo – 6 s, o įgarsinimas / garsas 14 s (anksčiau: „Nepavyko paimti kadrų efektui“)."""
    gfx = [{"kind": "gold3d", "t": 1.0, "text": "LABAS"}, {"kind": "phone3d", "t": 7.0},
           {"kind": "frame3d", "t": 15.0}, {"kind": "laptop3d", "t": 22.0}]
    if case == "speed_and_length":   # pagreitinta 1,2× ir apribota 4,5 s – efektų laikai montažo laiku
        gfx = [{"kind": "gold3d", "t": 0.2, "text": "LABAS"}, {"kind": "phone3d", "t": 2.0},
               {"kind": "frame3d", "t": 4.5}, {"kind": "laptop3d", "t": 5.5}]
    kw = {"voiceover": vids["vo"]} if case == "voiceover" else {}
    if case == "speed_and_length":
        kw.update(speed=1.2, max_length=4.5)
    src = vids["long_audio"] if case == "long_audio" else vids["short"]
    out = os.path.join(vids["dir"], f"user_{case}.mp4")
    fin = reels_studio.finish(src, out, anims={"gfx": gfx}, progress_bar="Ne", preview=True, **kw)
    fx = fin["fx"]
    assert fx["failed"] == [] and fx["applied"] >= 2, fx
    end = 4.5 if case == "speed_and_length" else 6.0
    assert abs(fx["video_end"] - end) < 0.1
    for n in fx["notes"]:
        assert n["status"] in ("moved", "skipped") and (n.get("to", 0) + 0.01 <= end)
    msg = director_fx.fx_message(fx)
    assert msg and "vaizdas baigiasi" in msg or "nepritaikytas" in msg
    assert frame_io.video_end(out) > end - 0.2


# ---------- AI režisierius praneša tik po realaus apdorojimo ----------
def test_director_fx_honest_reporting_helpers():
    assert director_fx.PENDING_NOTE in director_fx.reply_note("Pridėjau efektą.", ["add_effect"])
    assert director_fx.reply_note("Gerai.", ["set_graphics"]) == "Gerai."
    s = {"fx_items": []}
    patch, res = director_fx.apply("add_effect", {"kind": "laptop3d", "t": 22}, s, end=18.4)
    assert patch is None and "18.4" in res and "15.2" in res
    patch, res = director_fx.apply("add_effect", {"kind": "laptop3d", "t": 15}, s, end=18.4)
    assert patch and "not applied yet" in res
    proj = {"director": [{"role": "assistant", "text": "x", "fx_pending": True}]}
    director_fx.render_note(proj, {"applied": 3, "failed": [{"kind": "frame3d", "t": 15.0, "reason": "r"}],
                                   "notes": [], "video_end": 12.0})
    assert not proj["director"][0]["fx_pending"]
    assert "Pritaikyta efektų: 3" in proj["director"][-1]["text"] and "15,0 s nepritaikytas" in proj["director"][-1]["text"]
    n = len(proj["director"])
    director_fx.render_note(proj, None)                    # antrą kartą nieko nerašo
    assert len(proj["director"]) == n


def test_director_effect_confirmed_only_after_preview(client, make_user, mocks, media):
    """Režisierius suplanuoja efektą → atsakyme pažadas, ne „pritaikyta“; po peržiūros – tikras rezultatas;
    žinant video trukmę efektas už pabaigos atmetamas dar prieš įrašant."""
    _, h = make_user("premium")
    pid = new_project(client, h)
    upload(client, h, pid, media["portrait"])                       # 4 s vaizdas
    client.put(f"/api/projects/{pid}/settings", json={"settings": {"all_formats": False, "subtitles": False,
                                                                   "remove_silence": False}}, headers=h)
    handler, _ = scripted(calls(("add_effect", {"kind": "word3d", "t": 0.0, "text": "LABAS"}),
                                ("add_effect", {"kind": "phone3d", "t": 3.5})), "Pridėjau efektus.")
    mocks["ai_client"] = fake_ai(handler)
    r = client.post(f"/api/projects/{pid}/director", json={"message": "efektų"}, headers=h).json()
    assert director_fx.PENDING_NOTE in r["reply"] and all("suplanuotas" in d for d in r["done"])
    st = wait_job(client, h, client.post(f"/api/projects/{pid}/render", json={"quick": True}, headers=h).json(), 400)
    assert st["status"] == "done", st
    fx = st["result"]["fx"]
    assert fx["failed"] == [] and fx["applied"] == 2
    assert "perkeltas" in st["result"]["fx_message"]                 # 3,5 s + 2,6 s > 4 s – perkeltas
    msgs = client.get(f"/api/projects/{pid}/director", headers=h).json()["messages"]
    assert "Peržiūra sukurta" in msgs[-1]["text"] and "perkeltas" in msgs[-1]["text"]
    seen = []
    step, _ = scripted(calls(("add_effect", {"kind": "laptop3d", "t": 22})), "Neįdėjau.")
    mocks["ai_client"] = fake_ai(lambda kw: seen.append(kw["messages"][-1]) or step(kw))
    r = client.post(f"/api/projects/{pid}/director", json={"message": "ties 22 s"}, headers=h).json()
    assert r["actions"] == [] and director_fx.PENDING_NOTE not in r["reply"]
    assert any("only" in str(m.get("content")) and "long" in str(m.get("content")) for m in seen)
    assert len(client.get(f"/api/projects/{pid}", headers=h).json()["settings"]["fx_items"]) == 2
