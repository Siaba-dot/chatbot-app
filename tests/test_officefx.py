"""📊 „Iš ataskaitos į Excel ir Word“: duomenys, laiko planas (skaitymo pauzės), piešimas, atmintis,
peržiūra = eksportas 9:16 klipe, savininkas / kitas vartotojas."""
import os
import subprocess
import sys

import numpy as np
from PIL import Image

import engine
import fxpack
import officefx
import screenfx
import video_editor
from conftest import ff, new_project, upload, wait_job
from test_screenfx import frame

W, H, FPS = 360, 640, 30
K = officefx.KIND


# ---------- duomenys ----------
def test_clean_limits_and_evil_text():
    d = officefx.clean({"assistant": "Evil'; rm -rf /", "msg1": "x" * 500, "title": "",
                        "rows": [{"label": "Sausis", "amount": "-5"}, {"label": "", "amount": 3},
                                 {"label": "{\\an8}Vasaris\n", "amount": "1 234,5 €"}, "blogai"] + [{"label": "M", "amount": 1}] * 9,
                        "word_hold": 999, "final_hold": "abc", "word_msg": "a\nb\nc\nd\ne"})
    assert d["assistant"] == "Claude Code" and len(d["msg1"]) == 120 and d["title"] == officefx.DEFAULTS["title"]
    assert len(d["rows"]) == officefx.MAX_ROWS and d["rows"][0]["amount"] == 0.0
    assert d["rows"][1] == {"label": "{\\an8}Vasaris", "amount": 1234.5}        # tik piešiama, niekur nevykdoma
    assert d["word_hold"] == 15.0 and d["final_hold"] == 4.0 and d["word_msg"].count("\n") == 2
    assert officefx.clean(None) == officefx.clean({}) and officefx.clean({"assistant": "ChatGPT"})["assistant"] == "ChatGPT"


def test_table_and_summary_use_same_numbers():
    f = officefx.facts(officefx.clean({}))
    assert (f["total"], f["top"]["label"], f["formula"]) == (450.0, "Vasaris", "=SUM(B2:B4)")
    assert f["body"] == "Bendra trijų mėnesių suma – 450 €. Didžiausia suma buvo vasarį – 180 €."
    assert f["reply1"] == "Perkėliau 3 eilutes."
    d = officefx.clean({"rows": [{"label": "Sausis", "amount": 100}, {"label": "Vasaris", "amount": 50},
                                 {"label": "Kovas", "amount": 300.5}, {"label": "Balandis", "amount": 1000}]})
    f = officefx.facts(d)
    assert f["total"] == 1450.5 and f["formula"] == "=SUM(B2:B5)"
    assert f["body"] == "Bendra keturių mėnesių suma – 1 450,50 €. Didžiausia suma buvo balandį – 1 000 €."


def test_reading_pauses_and_order():
    d = officefx.clean({})
    t = officefx.timeline(d)
    assert t["word_msg"] < t["hold"] < t["hold_end"] < t["heading"] < t["body"] < t["last"] < t["final_msg"] < t["end"]
    assert abs(t["hold_end"] - t["hold"] - 5.0) < 1e-6 and abs(t["end"] - t["last"] - 4.0) < 1e-6
    assert 20 <= t["end"] <= 25
    longer = officefx.length({"word_hold": 8, "final_hold": 6})
    assert abs(longer - officefx.length({}) - 5.0) < 0.02                   # ilgesnės pauzės – ilgesnis efektas
    dr = officefx.make_draw({"kind": K}, W, H, 0, FPS)
    end = t["end"]
    fr = Image.new("RGB", (W, H))
    st = dr.state(t["hold"])
    assert st["word_msg"] and st["heading_chars"] == 0 and st["body_chars"] == 0   # žinutė matoma, puslapis tuščias
    assert not dr.state(t["word_msg"] - 0.05)["word_msg"]
    a, b = (np.asarray(dr(fr, x / end), int) for x in (t["hold"] + 0.05, t["hold_end"] - 0.05))
    assert np.abs(a - b).mean() < 0.5                                       # kamera nejuda, niekas nesikeičia
    a, b = (np.asarray(dr(fr, x / end), int) for x in (t["last"] + 0.75, end - 0.4))
    assert np.abs(a - b).mean() < 0.5 and dr.state(t["last"])["body_chars"] == len(dr.facts["body"])


def test_drawn_excel_and_word_show_same_total(monkeypatch):
    """Ką iš tikrųjų nupiešia „Excel“ sumos langelis ir „Word“ suvestinė – pakeitus sumas abu perskaičiuojami."""
    data = {"rows": [{"label": "Sausis", "amount": 70}, {"label": "Vasaris", "amount": 30}]}
    drawn = []
    real = officefx.text
    monkeypatch.setattr(officefx, "text", lambda g, v, x, y, s, *a, **k: (drawn.append(s), real(g, v, x, y, s, *a, **k)))
    dr = officefx.make_draw({"kind": K, "data": data}, W, H, 0, FPS)
    t, end = dr.timeline, dr.timeline["end"]
    dr(Image.new("RGB", (W, H)), (t["value"] + 0.2) / end)
    assert "100 €" in drawn and "=SUM(B2:B3)" in drawn
    drawn.clear()
    dr(Image.new("RGB", (W, H)), (end - 1) / end)
    page = " ".join(drawn)
    assert "Bendra dviejų mėnesių suma – 100 €." in page and "sausį – 70 €" in page


def test_engine_settings_options_and_sounds():
    s = engine.settings_with_defaults({"fx_items": [{"kind": K, "t": 1, "dur": 2, "data": {"word_hold": 9}}]})
    it = s["fx_items"][0]
    assert it["data"]["word_hold"] == 9.0 and it["dur"] == officefx.length({"word_hold": 9}) > 6
    o = engine.options()["screen_fx"]
    assert K in o["kinds"] and o["office"]["defaults"]["rows"][1] == {"label": "Vasaris", "amount": 180.0}
    assert K in fxpack.SPIN_KINDS and K in fxpack.TIMELINE_KINDS
    assert fxpack.calm_windows([it, {"kind": "tvscreen", "t": 0}], 2.0) == [(1, 1 + it["dur"] / 2)]  # be „įšokimų“
    ev = fxpack.sfx_events([it])
    assert ev and all(1.0 <= x <= 1.0 + it["dur"] for x, _ in ev)
    assert os.path.exists(os.path.join(os.path.dirname(engine.__file__), "web", "public", "fx3d", f"{K}.mp4"))


# ---------- atmintis ----------
def test_late_in_long_video_memory(tmp_path):
    """Efektas 65-ą sekundę 90 s video (540×960): atmintis nepriklauso nuo vietos ir trukmės."""
    long_ = str(tmp_path / "long.mp4")
    ff("-f", "lavfi", "-i", "testsrc2=s=540x960:r=30:d=90", "-c:v", "libx264", "-preset", "ultrafast",
       "-pix_fmt", "yuv420p", long_)
    it = engine.clean_fx_item({"kind": K, "t": 65.0})
    code = ("import resource, sys; sys.path.insert(0, sys.argv[1]); import fxpack;"
            f"fxpack.apply_spins(sys.argv[2], [{it!r}], sys.argv[3], 540, 960, 30, sys.argv[4]);"
            "hwm = [l for l in open('/proc/self/status') if l.startswith('VmHWM')][0].split()[1];"
            "print(int(hwm) // 1024, resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss // 1024)")
    out = subprocess.run([sys.executable, "-c", code, os.path.dirname(engine.__file__), long_,
                          str(tmp_path / "out.mp4"), str(tmp_path)], capture_output=True, text=True, check=True)
    py_mb, ch_mb = (int(x) for x in out.stdout.split()[-2:])
    assert py_mb < 500 and ch_mb < 700, out.stdout
    assert abs(video_editor.probe(str(tmp_path / "out.mp4"))["duration"] - 90) < 0.3


# ---------- API: visas kelias ir teisės ----------
def test_owner_preview_and_export_keep_both_reading_pauses(client, make_user, tmp_path):
    """9:16 klipas: peržiūra ir eksportas sutampa; „Word“ žinutė rodoma prieš pildant puslapį; abi pauzės išlieka."""
    clip = str(tmp_path / "talk.mp4")
    ff("-f", "lavfi", "-i", f"testsrc2=size={W}x{H}:rate=25:duration=30", "-f", "lavfi", "-i",
       "sine=frequency=300:duration=30", "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", clip)
    _, h = make_user("basic")
    pid = new_project(client, h)
    upload(client, h, pid, clip)
    client.put(f"/api/projects/{pid}/settings", json={"settings": {  # lėtas viso video priartėjimas – vartotojos pasirinkimas
        "all_formats": False, "effects": [], "subtitle_text": "Labas. *Šiandien* parodysiu *ataskaitą* ir *suvestinę*."}},
        headers=h)
    st = wait_job(client, h, client.post(f"/api/projects/{pid}/render", json={"quick": True}, headers=h).json(), 400)
    assert st["status"] == "done", st
    data = {"assistant": "ChatGPT", "rows": [{"label": "Sausis", "amount": 120}, {"label": "Vasaris", "amount": 180},
                                             {"label": "Kovas", "amount": 150}], "word_hold": 5, "final_hold": 4}
    st = wait_job(client, h, client.post(f"/api/projects/{pid}/fx_preview", json={
        "kind": K, "t": 25.0, "item": {"data": data}}, headers=h).json(), 400)
    assert st["status"] == "done", st
    assert st["result"]["item"]["dur"] == officefx.length(data)
    fx = str(tmp_path / "fx.mp4")
    open(fx, "wb").write(client.get(f"/api/projects/{pid}/files/{st['result']['file']}", headers=h).content)
    assert video_editor.probe(fx)["duration"] >= officefx.length(data)       # trumpas likutis – peržiūroje visas efektas
    r = client.put(f"/api/projects/{pid}/settings", json={"settings": {"fx_items": [
        {"id": "o1", "kind": K, "t": 0.5, "data": data}]}}, headers=h)
    assert r.json()["settings"]["fx_items"][0]["dur"] == officefx.length(data)
    st = wait_job(client, h, client.post(f"/api/projects/{pid}/render", json={"quick": True}, headers=h).json(), 600)
    assert st["status"] == "done", st
    st2 = wait_job(client, h, client.post(f"/api/projects/{pid}/render", json={"quick": False}, headers=h).json(), 900)
    assert st2["status"] == "done", st2
    a, b = str(tmp_path / "p.mp4"), str(tmp_path / "f.mp4")
    open(a, "wb").write(client.get(f"/api/projects/{pid}/files/preview.mp4", headers=h).content)
    open(b, "wb").write(client.get(f"/api/projects/{pid}/files/reels.mp4", headers=h).content)
    t = {k: 0.5 + v for k, v in officefx.timeline(officefx.clean(data)).items()}
    for p in (a, b):                                                        # be eigos juostos ir titrų
        before = frame(p, t["word_msg"] - 0.3, 90, 160)[8:95]
        h0, h1 = frame(p, t["hold"] + 0.3, 90, 160)[8:95], frame(p, t["hold_end"] - 0.3, 90, 160)[8:95]
        f0, f1 = frame(p, t["last"] + 0.9, 90, 160)[8:95], frame(p, t["end"] - 0.5, 90, 160)[8:95]
        filling = frame(p, (t["body"] + t["last"]) / 2, 90, 160)[8:95]
        assert np.abs(h0 - h1).mean() < 3, p                               # „Word“ žinutės pauzė išlieka
        assert np.abs(f0 - f1).mean() < 3, p                               # galutinės suvestinės pauzė išlieka
        assert np.abs(before - h0).mean() > 3, p                            # žinutė pasirodo (prieš ją – kitaip)
        assert np.abs(h0 - filling).mean() > 3, p                           # puslapis pildomas tik po pauzės
    for x in (t["pairs"] + 0.5, t["value"] + 0.3, t["hold"] + 1, t["body"] + 0.5, t["end"] - 1):
        diff = np.abs(frame(a, x, 90, 160) - frame(b, x, 90, 160)).mean()
        assert diff < 22, (x, diff)                                         # peržiūra = eksportas


def test_other_user_cannot_preview_or_change(client, make_user, media):
    _, ha = make_user("basic")
    _, hb = make_user("basic")
    pid = new_project(client, ha)
    upload(client, ha, pid, media["portrait"])
    body = {"kind": K, "t": 0.5, "item": {"data": {"title": "Svetimas"}}}
    assert client.post(f"/api/projects/{pid}/fx_preview", json=body).status_code == 401
    assert client.post(f"/api/projects/{pid}/fx_preview", json=body, headers=hb).status_code == 404
    r = client.put(f"/api/projects/{pid}/settings", json={"settings": {"fx_items": [
        {"kind": K, "t": 0.5, "data": {"title": "Svetimas"}}]}}, headers=hb)
    assert r.status_code == 404
    assert client.get(f"/api/projects/{pid}", headers=ha).json()["settings"]["fx_items"] == []
    r = client.put(f"/api/projects/{pid}/settings", json={"settings": {"fx_items": [
        {"kind": K, "t": 0.5, "data": {"title": "Mano"}}]}}, headers=ha)
    assert r.json()["settings"]["fx_items"][0]["data"]["title"] == "Mano"


def test_render_streams_whole_effect(tmp_path):
    src = str(tmp_path / "v.mp4")
    ff("-f", "lavfi", "-i", f"testsrc2=s={W}x{H}:r={FPS}:d=26", "-c:v", "libx264", "-pix_fmt", "yuv420p", src)
    it = engine.clean_fx_item({"kind": K, "t": 1.0, "data": {"word_hold": 2, "final_hold": 2}})
    out = screenfx.render(src, 1.0, it, str(tmp_path / "o.mp4"), W, H, FPS, it["dur"])
    assert abs(video_editor.probe(out)["duration"] - it["dur"]) < 0.1
    assert np.abs(frame(out, 0.0) - frame(src, 1.0)).mean() < 6            # švelniai išeina iš klipo
