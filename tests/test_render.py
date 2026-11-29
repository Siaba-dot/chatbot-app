"""Video kūrimas ir titrai: visi titrų stiliai, telpa ekrane, efektai, formatai."""
import os
import subprocess
import tempfile

import numpy as np
import pytest

import engine
import video_editor as ve
from conftest import new_project, upload, wait_job

WORDS = [("Bendradarbiavimas", 0.0, 0.8), ("su", 0.8, 1.0), ("klientais", 1.0, 1.6), ("visada", 1.6, 2.0),
         ("džiugina.", 2.0, 2.8), ("Ateikite", 3.0, 3.4), ("pas", 3.4, 3.6), ("mus!", 3.6, 4.2)]


@pytest.mark.parametrize("look", list(ve.SUBTITLE_LOOKS))
def test_every_subtitle_look_renders_inside_frame(look):
    """Kiekvienas titrų stilius sukuriamas be klaidų, o tekstas neišlenda už kadro kraštų."""
    W, H = 540, 960
    d = tempfile.mkdtemp()
    ass = os.path.join(d, "s.ass")
    with open(ass, "w", encoding="utf-8") as f:
        f.write(ve.build_ass(WORDS, W, H, 0.6, look=look, size=1.2))
    for t in (0.7, 2.5, 4.0):
        out = os.path.join(d, f"f{t}.png")
        r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"color=c=0x101010:s={W}x{H}:d=5",
                            "-vf", f"subtitles={ass}:fontsdir={ve.FONT_DIR}", "-ss", str(t), "-frames:v", "1", out],
                           capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        from PIL import Image
        img = np.asarray(Image.open(out).convert("L"), dtype=np.int16)
        edge = np.concatenate([img[:, :3].ravel(), img[:, -3:].ravel()])
        assert (edge > 120).sum() < 15, f"{look}: tekstas išlenda už krašto ties {t} s"


def test_build_video_with_effects_and_graphics(media):
    d = tempfile.mkdtemp()
    clips = [engine.add_clip(media["portrait"]), engine.add_clip(media["image"])]
    st = {"subtitle_text": "Turėjau vieną papūgą nimfą. Ji buvo geltona ir labai linksma.", "look": "wave",
          "effects": ["Lėtas priartėjimas", "Kino juostos"], "gfx_kinds": ["reel"], "cta": "Parašykite mums!",
          "subs_size": 120}
    prep = engine.prepare(clips, st, d)
    fin = engine.build(prep, st, os.path.join(d, "o.mp4"), d, quick=True)
    assert fin["duration"] > 4 and os.path.getsize(os.path.join(d, "o.mp4")) > 10000


def test_youtube_format_keeps_portrait_whole(media):
    """16:9 versijoje stati medžiaga nenukerpama (rodoma su sulietu fonu), net jei šalia ilgas gulsčias video."""
    d = tempfile.mkdtemp()
    clips = [engine.add_clip(media["silent"]), engine.add_clip(media["landscape"])]
    clips[1]["trim"] = [0.0, 2.0]
    src = engine.source_for_format(clips, {"format": "9:16"}, d, "16:9")
    out = os.path.join(d, "f.png")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "1", "-i", src, "-frames:v", "1", out], check=True)
    from PIL import Image
    img = np.asarray(Image.open(out).convert("RGB"), dtype=np.int16)
    h, w, _ = img.shape
    left = img[:, : w // 6].std()
    mid = img[:, w // 2 - 20: w // 2 + 20].std()
    assert left < mid, "šonuose turi būti sulietas fonas, ne ištemptas vaizdas"


def test_render_job_all_formats(client, make_user, media):
    _, h = make_user("basic")
    pid = new_project(client, h)
    upload(client, h, pid, media["portrait"])
    client.put(f"/api/projects/{pid}/settings", json={"settings": {"subtitle_text": "Labas, čia mūsų video."}},
               headers=h)
    st = wait_job(client, h, client.post(f"/api/projects/{pid}/render", json={"quick": False}, headers=h).json(),
                  timeout=400)
    assert st["status"] == "done", st
    assert {f["fmt"] for f in st["result"]["formats"]} == {"9:16"}        # pagrindinis – iš karto
    assert set(st["result"]["formats_pending"]) == {"16:9", "4:5"}         # kiti – fone, po jo
    fj = wait_job(client, h, {"id": st["result"]["formats_job"]}, timeout=600)
    assert fj["status"] == "done", fj
    out = client.get(f"/api/projects/{pid}", headers=h).json()["outputs"]["final"]
    fmts = {f["fmt"] for f in out["formats"]}
    assert fmts == {"9:16", "16:9", "4:5"} and not out["formats_pending"]
    assert client.get(f"/api/projects/{pid}/files/visi_formatai.zip", headers=h).status_code == 200


@pytest.mark.parametrize("kind", ["phone3d", "frame3d", "laptop3d", "gold3d", "shatter3d"])
def test_spin_effects_in_video(media, kind):
    """📱 / 🖼 3D efektai: vaizdas sumažėja į telefoną / rėmą (aplink tamsus fonas) ir video sukuriamas be klaidų."""
    import fxpack
    from PIL import Image
    d = tempfile.mkdtemp()
    out = os.path.join(d, "s.mp4")
    fxpack.render_spin(media["portrait"], 0.2, kind, out, 360, 640, 15)
    mid = os.path.join(d, "m.png")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "1.0", "-i", out, "-frames:v", "1", mid], check=True)
    img = np.asarray(Image.open(mid).convert("L"), dtype=np.int16)
    orig = os.path.join(d, "o.png")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "1.2", "-i", media["portrait"], "-vf",
                    "scale=360:640:force_original_aspect_ratio=increase,crop=360:640", "-frames:v", "1", orig], check=True)
    src = np.asarray(Image.open(orig).convert("L"), dtype=np.int16)
    assert np.abs(img[:, :20] - src[:, :20]).mean() > 15, "aplink telefoną / rėmą turi matytis fonas, ne pats video"
    clips = [engine.add_clip(media["portrait"]), engine.add_clip(media["image"])]
    st = {"subtitle_text": "Štai mūsų naujas salonas. Ateikite!", "gfx_kinds": [kind]}
    prep = engine.prepare(clips, st, d)
    fin = engine.build(prep, st, os.path.join(d, "o.mp4"), d, quick=True)
    assert fin["duration"] > 3


def test_gold_letters_follow_first_word():
    """✨ Auksinės raidės visada su pirmu ištartu žodžiu ir rodo būtent jį."""
    st = dict(engine.DEFAULTS) if hasattr(engine, "DEFAULTS") else {}
    st.update({"anims": {k: False for k in ("stickers", "marks", "cards", "phone", "fx", "intro", "outro")},
               "gfx_kinds": ["gold3d", "reel"], "handle": ""})
    spec = engine.anim_spec(WORDS, st)
    gold = [g for g in spec["gfx"] if g["kind"] == "gold3d"]
    assert gold and gold[0]["t"] == WORDS[0][1] and gold[0]["text"] == "Bendradarbiavimas"
    assert all(g["t"] - gold[0]["t"] >= 2.8 for g in spec["gfx"] if g is not gold[0])


def test_shatter_at_clip_cut_and_has_glass_sound():
    """💥 Dūžtantis ekranas statomas ties kadrų sandūra; garsas – įtrūkimai ir dūžis."""
    import fxpack
    st = {"anims": {k: False for k in ("stickers", "marks", "cards", "phone", "fx", "intro", "outro")},
          "gfx_kinds": ["shatter3d"], "handle": ""}
    spec = engine.anim_spec(WORDS, st, cuts=[2.9])
    sh = [g for g in spec["gfx"] if g["kind"] == "shatter3d"]
    assert sh and abs(sh[0]["t"] + fxpack.SHATTER_AT * fxpack.LEN["shatter3d"] - 2.9) < 0.02
    kinds = [k for _, k in fxpack.sfx_events(sh)]
    assert "shatter" in kinds and kinds.count("crack") >= 3


@pytest.mark.parametrize("kind", ["gold3d", "shatter3d", "laptop3d"])
def test_effect_sounds_heard_without_clip_audio(kind):
    """Efektų garsai girdisi net kai klipai be garso arba jų garsas išjungtas (pvz., su įgarsinimu)."""
    import reels_studio
    d = tempfile.mkdtemp()
    src = os.path.join(d, "v.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=s=360x640:r=15:d=5",
                    "-pix_fmt", "yuv420p", src], check=True)
    out = os.path.join(d, "o.mp4")
    reels_studio.finish(src, out, anims={"gfx": [{"kind": kind, "t": 0.5, "text": "Labas"}]}, clip_gain=0.0,
                        progress_bar="Ne", preview=True)
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", out, "-af", "volumedetect", "-f", "null", "-"],
                       capture_output=True, text=True)
    peak = float(r.stderr.split("max_volume:")[1].split("dB")[0])
    assert peak > -25, f"efekto garsas per tylus arba jo nėra ({peak} dB)"


def test_effects_report_progress_and_all_rendered():
    """3D efektų piešimas praneša eigą (anksčiau kūrimas „sustodavo“ ~48 % be jokios žinios)."""
    import fxpack
    d = tempfile.mkdtemp()
    src = os.path.join(d, "v.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=s=270x480:r=15:d=4",
                    "-pix_fmt", "yuv420p", src], check=True)
    items = [{"kind": "word3d", "t": 0.2, "text": "Labas"}, {"kind": "glass3d", "t": 2.0}]
    log = []
    out = fxpack.apply_spins(src, items, os.path.join(d, "o.mp4"), 270, 480, 15, d, 1.0,
                             on_progress=lambda k, n: log.append((k, n)))
    assert os.path.getsize(out) > 1000
    assert log[0] == (0, 2) and log[-1] == (2, 2)
