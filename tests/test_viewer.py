"""👁 Žiūrovo režimas: tikra kadrų analizė (tekstas, veidas, kontrastas, kraštai), sąsajos konfliktai pagal
platformas, problemos su pataisymais, „Prieš / Po“ kadrai, pataisymų taikymas ir atšaukimas, versijos platformoms,
DI žiūrovas (laiko žymos, be išgalvotos statistikos), saugumas, jungiklis, našumas."""
import json
import os
import tempfile
import time
import types

import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFilter

import server as srv
import viewer_ai
import viewer_report
import viewer_scan
import viewer_zones
from conftest import ff, fake_ai, new_project, upload, wait_job

FONT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fonts",
                    "Montserrat_600SemiBold.ttf")
NS = types.SimpleNamespace


def _face_png(path, cx, cy):
    """Piešto veido paveikslėlis 1080×1920 (OpenCV Haar jį atpažįsta kaip veidą)."""
    im = Image.new("L", (360, 640), 120)
    d = ImageDraw.Draw(im)
    d.ellipse([cx - 70, cy - 90, cx + 70, cy + 95], fill=200)
    d.ellipse([cx - 45, cy - 30, cx - 15, cy - 12], fill=40)
    d.ellipse([cx + 15, cy - 30, cx + 45, cy - 12], fill=40)
    d.rectangle([cx - 52, cy - 48, cx - 10, cy - 40], fill=70)
    d.rectangle([cx + 10, cy - 48, cx + 52, cy - 40], fill=70)
    d.polygon([(cx, cy - 10), (cx - 12, cy + 30), (cx + 12, cy + 30)], fill=160)
    d.ellipse([cx - 35, cy + 45, cx + 35, cy + 62], fill=60)
    im.filter(ImageFilter.GaussianBlur(3)).convert("RGB").resize((1080, 1920)).save(path)


@pytest.fixture(scope="module")
def videos():
    d = tempfile.mkdtemp(prefix="reels-viewer-")
    text = os.path.join(d, "tekstas.mp4")
    # 0–6 s tamsus fonas, 6–10 s šviesus; titrai apačioje (y=1500); 0–3 s tekstas už kairio krašto
    ff("-f", "lavfi", "-i", "color=c=0x303845:s=1080x1920:r=30:d=6", "-f", "lavfi", "-i",
       "color=c=0xF4F4F4:s=1080x1920:r=30:d=4", "-f", "lavfi", "-i", "sine=f=300:d=10", "-filter_complex",
       f"[0:v][1:v]concat=n=2:v=1:a=0,drawtext=fontfile={FONT}:text='LABAS ŽIŪROVE':fontsize=92:fontcolor=white:"
       f"x=(w-tw)/2:y=1500,drawtext=fontfile={FONT}:text='KRAŠTAS TEKSTAS':fontsize=70:fontcolor=white:"
       "borderw=4:x=-40:y=800:enable='lt(t,3)'[v]", "-map", "[v]", "-map", "2:a", "-c:v", "libx264",
       "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", text)
    face_img = os.path.join(d, "veidas.png")
    _face_png(face_img, 180, 530)               # veidas apačioje – po vardu ir aprašymu
    face = os.path.join(d, "veidas.mp4")
    ff("-loop", "1", "-i", face_img, "-t", "4", "-r", "25", "-c:v", "libx264", "-preset", "ultrafast",
       "-pix_fmt", "yuv420p", face)
    return {"text": text, "face": face, "dir": d}


def test_zone_geometry_and_best_position():
    box = viewer_zones.subtitle_box({"subs_pos": "Apačioje", "look": "modern"})
    assert all(viewer_zones.conflict(box, p)[0] for p in viewer_zones.PLATFORM_KEYS)      # apačioje – konfliktas
    best = viewer_zones.best_subs_pos(s={"subs_pos": "Apačioje"})
    assert all(viewer_zones.conflict(viewer_zones.subtitle_box({"subs_pos": best}), p)[0] is None
               for p in viewer_zones.PLATFORM_KEYS)
    pub = viewer_zones.public()
    assert set(pub["platforms"]) == {"tiktok", "instagram", "facebook", "youtube"} and pub["sources"]
    for p in pub["platforms"].values():                                                    # zonos kadro viduje
        assert all(0 <= z["x"] <= 1 and 0 <= z["y"] <= 1 and z["x"] + z["w"] <= 1.001 and z["y"] + z["h"] <= 1.001
                   and z["level"] in ("red", "yellow") for z in p["zones"])


def test_real_frames_text_edge_subtitles_and_contrast(videos):
    r = viewer_scan.analyse(videos["text"], {"subs_pos": "Apačioje", "look": "modern"}, [("labas", 0, 9.5)])
    assert len(r["samples"]) == 20 and r["duration"] == pytest.approx(10, abs=0.1)
    m = viewer_scan.merge(r["events"])
    kinds = {(x["kind"], x["level"]) for x in m}
    assert ("text_edge", "red") in kinds                                     # tekstas už kairio krašto
    edge = next(x for x in m if x["kind"] == "text_edge")
    assert edge["t0"] == 0 and edge["t1"] <= 3.0                             # tik kol rodomas (0–3 s)
    subs = {x["platform"] for x in m if x["kind"] == "subs_ui"}
    assert subs == set(viewer_zones.PLATFORM_KEYS)                           # titrai – zonoje visose
    c = next(x for x in m if x["kind"] == "contrast")
    assert c["t0"] >= 5.5 and c["value"] < 1.5                               # šviesus fonas nuo 6 s
    dark = [s["contrast"] for s in r["samples"] if s["t"] < 5.5 and s["contrast"]]
    assert dark and min(dark) > 3                                            # tamsiame fone – gerai
    # stilius su dėžute – kontrastas užtikrintas, problemos nėra
    r2 = viewer_scan.analyse(videos["text"], {"subs_pos": "Apačioje", "look": "box"}, [("labas", 0, 9.5)])
    assert not any(e["kind"] == "contrast" for e in r2["events"])


def test_real_face_under_platform_buttons(videos):
    r = viewer_scan.analyse(videos["face"], {}, [])
    assert any(s["faces"] for s in r["samples"])
    m = viewer_scan.merge(r["events"])
    under = {x["platform"] for x in m if x["kind"] == "face_ui"}
    assert under & {"tiktok", "instagram", "youtube", "facebook"}
    issues = viewer_report.from_frames(m, {"fit": "fill"})
    face = next(i for i in issues if i["kind"] == "face_ui")
    assert face["creative"] and face["fix"] == {"settings": {"fit": "blur"}} and "veid" in face["detail"]


def test_report_rules_and_fix_merging():
    s = {"hook": "Trys klaidos, kurias daro visi pradedantieji kūrėjai", "hook_pos": "Viršuje", "hook_duration": 2,
         "subs_pos": "Apačioje", "cta": "", "look": "modern"}
    issues = viewer_report.build([], s, 20, has_logo=True, words=[("labas", 0.5, 1.0), ("visi.", 1.0, 1.5)])
    ids = {i["id"] for i in issues}
    assert {"hook_zone", "hook_time", "cta_none", "logo_zone", "subs_zone"} <= ids
    for i in issues:
        assert i["title"] and i["detail"] and i["level"] in ("red", "yellow") and i["platforms"]
    patch, creative = viewer_report.merge_fixes(issues)
    assert patch["subs_pos"] != "Apačioje" and patch["hook_pos"] != "Viršuje" and patch["hook_duration"] >= 3
    assert not creative
    per = viewer_report.per_platform_settings(s)
    assert set(per) == set(viewer_zones.PLATFORM_KEYS) and all("subs_pos" in v for v in per.values())


def test_ai_viewer_timestamps_repeats_and_no_fake_statistics():
    words = []
    t = 2.0                                                      # kalba prasideda tik 2 s
    for k, w in enumerate(("šiandien pakalbėsime apie kainas ir kaip kainos keičia pardavimus. "
                           "kainos svarbiausia tema. trys patarimai apie kainas. "
                           "kaip kainos keičia pardavimus sužinosite dabar. sekite daugiau.").split()):
        words.append((w, t, t + 0.3))
        t += 0.35
    samples = [{"t": k / 2, "motion": 0.5, "faces": [], "texts": []} for k in range(60)]
    r = viewer_ai.analyse(words, 30.0, samples, {"hook": "", "cta": "Sekite"})
    by = {c["id"]: c for c in r["criteria"]}
    assert len(r["criteria"]) == 12 and all(1 <= c["score"] <= 5 for c in r["criteria"])
    assert by["first_second"]["score"] <= 2 and by["first_second"]["times"] == [[0, 1]]
    assert by["repeats"]["times"] and "kainos keičia pardavimus" in by["repeats"]["detail"]
    assert by["drops"]["times"]                                   # 30 s be vaizdo pokyčio
    assert "kain" in " ".join(r["keywords"])
    assert all(r_["t0"] is None or 0 <= r_["t0"] <= 30 for r_ in r["recommendations"])
    blob = json.dumps(r, ensure_ascii=False)
    assert "%" not in blob and "peržiūr" not in blob.lower() and "ne reali auditorijos statistika" in r["note"]
    ok = viewer_ai.validate_deep([{"t0": 3, "t1": 5, "text": "Pradžioje paminėkite temą"},
                                  {"t0": 4, "text": "Išlaikymas pakils 30 %"},              # išgalvota statistika
                                  {"t0": 99, "text": "Už video ribų"}, {"bad": 1}], 30)
    assert [x["text"] for x in ok] == ["Pradžioje paminėkite temą"]


def _render(client, h, media, settings):
    pid = new_project(client, h)
    upload(client, h, pid, media["portrait"])
    client.put(f"/api/projects/{pid}/settings", json={"settings": dict({"all_formats": False}, **settings)},
               headers=h)
    st = wait_job(client, h, client.post(f"/api/projects/{pid}/render", json={"quick": False}, headers=h).json())
    assert st["status"] == "done", st
    return pid


def test_full_flow_scan_compare_fix_undo(client, make_user, media):
    name, h = make_user("basic")
    pid = new_project(client, h)
    assert client.post(f"/api/projects/{pid}/viewer/scan", headers=h).status_code == 400   # nėra video
    pid = _render(client, h, media, {"subs_pos": "Apačioje", "hook": "Trys klaidos", "hook_pos": "Viršuje",
                                     "subtitle_text": "Labas, čia bandymas apie kainas."})
    st = wait_job(client, h, client.post(f"/api/projects/{pid}/viewer/scan", headers=h).json())
    assert st["status"] == "done", st
    res = client.get(f"/api/projects/{pid}/viewer", headers=h).json()
    assert res["video"] == "final" and not res["outdated"] and res["samples"] and len(res["ai"]["criteria"]) == 12
    ids = {i["id"] for i in res["issues"]}
    assert "hook_zone" in ids and set(res["summary"]) == set(viewer_zones.PLATFORM_KEYS)
    # „Prieš / Po“: tikri kadrai su dabartiniais ir pakeistais nustatymais
    before = client.get(f"/api/projects/{pid}/viewer/still?t=0.5", headers=h)
    after = client.get(f"/api/projects/{pid}/viewer/still?t=0.5&patch=" +
                       json.dumps({"hook_pos": "Žemiau", "subs_pos": "Viduryje"}), headers=h)
    assert before.status_code == after.status_code == 200 and before.content[:2] == b"\xff\xd8"
    assert before.content != after.content
    assert client.get(f"/api/projects/{pid}/viewer/still?t=0.5&patch=nejson", headers=h).status_code == 400
    # Pataisyti viską -> nustatymai pakeisti, sukurta versija, video pasenęs
    r = client.post(f"/api/projects/{pid}/viewer/fix", json={"all": True}, headers=h).json()
    p = r["project"]
    assert p["settings"]["hook_pos"] != "Viršuje" and p["settings"]["subs_pos"] != "Apačioje"
    assert p["outputs"]["final"]["stale"]
    vers = client.get(f"/api/projects/{pid}/versions", headers=h).json()["versions"]
    assert any(v["id"] == r["version"]["id"] and v["reason"] == "before_viewer_fix" for v in vers)
    # atšaukti -> grąžinami pradiniai nustatymai
    back = client.post(f"/api/projects/{pid}/versions/{r['version']['id']}/restore", headers=h).json()["project"]
    assert back["settings"]["hook_pos"] == "Viršuje" and back["settings"]["subs_pos"] == "Apačioje"


def test_platform_versions_keep_original(client, make_user, media):
    _, h = make_user("basic")
    pid = _render(client, h, media, {"subs_pos": "Apačioje", "subtitle_text": "Labas."})
    orig = client.get(f"/api/projects/{pid}", headers=h).json()
    r = client.post(f"/api/projects/{pid}/viewer/versions", headers=h).json()
    assert {x["platform"] for x in r["projects"]} == set(viewer_zones.PLATFORM_KEYS)
    for x in r["projects"]:
        p = client.get(f"/api/projects/{x['id']}", headers=h).json()
        assert len(p["clips"]) == 1 and p["source"]["project"] == pid and p["settings"]["subs_pos"] != "Apačioje"
    after = client.get(f"/api/projects/{pid}", headers=h).json()
    assert after["settings"] == orig["settings"] and after["clips"] == orig["clips"]       # originalas nepakeistas


def test_security_other_user_switch_and_deep_ai(client, make_user, media, mocks, monkeypatch):
    _, h = make_user("premium")
    _, other = make_user("premium")
    pid = _render(client, h, media, {"subtitle_text": "Labas."})
    for method, url in (("post", "viewer/scan"), ("get", "viewer"), ("get", "viewer/still?t=0"),
                        ("post", "viewer/fix"), ("post", "viewer/versions"), ("post", "viewer/deep")):
        kw = {"json": {"all": True}} if url == "viewer/fix" else {}
        assert getattr(client, method)(f"/api/projects/{pid}/{url}", headers=other, **kw).status_code == 404
    assert client.post(f"/api/projects/{pid}/viewer/deep", headers=h).status_code == 400   # dar neanalizuota
    wait_job(client, h, client.post(f"/api/projects/{pid}/viewer/scan", headers=h).json())
    calls = []

    def handler(kw):
        calls.append(kw)
        return NS(content=json.dumps({"items": [{"t0": 0.5, "t1": 1.0, "text": "Pradėkite nuo išvados"}]}))
    mocks["ai_client"] = fake_ai(handler)
    est = client.get(f"/api/projects/{pid}/viewer/deep/estimate", headers=h).json()
    assert est["analyses"] == 1 and est["available"] and "api_usd" not in est
    a = client.post(f"/api/projects/{pid}/viewer/deep", headers=h).json()
    assert a["deep"][0]["text"] == "Pradėkite nuo išvados" and a["source"] == "local+ai"
    client.post(f"/api/projects/{pid}/viewer/deep", headers=h)                              # kartoti – nemokama
    assert len(calls) == 1
    monkeypatch.setenv("REELS_FEATURES_OFF", "ziurovas")
    assert client.get(f"/api/projects/{pid}/viewer", headers=h).status_code == 404
    assert client.get("/api/me", headers=h).json()["features"]["ziurovas"] is False


def test_scan_is_fast_for_90s_full_hd(tmp_path):
    p = str(tmp_path / "ilgas.mp4")
    ff("-f", "lavfi", "-i", "testsrc2=size=1080x1920:rate=30:duration=90", "-f", "lavfi", "-i", "sine=f=300:d=90",
       "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", p)
    t0 = time.perf_counter()
    r = viewer_scan.analyse(p, {}, [])
    took = time.perf_counter() - t0
    assert len(r["samples"]) == 180 and took < 60, took
    assert np.mean([s["luma"] for s in r["samples"]]) > 0
