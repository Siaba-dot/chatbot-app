"""🧩 Semantinė konteksto patikra ilgo video atkarpoms: nukirsti sakiniai, įvardžiai be konteksto, išlygos,
klausimas be atsakymo, pasiūlytos ribos (tekstas nekeičiamas), DI pastaba be papildomo kvietimo, adresas."""
import json
import os
import types

import context_check as cc
import longform
from conftest import fake_ai, new_project, upload, wait_job

NS = types.SimpleNamespace
SEG = [
    ("Kalbėsime apie kainų nustatymą mažoje įmonėje.", 0.0, 4.0),
    ("Dauguma savininkų kainą tiesiog nukopijuoja iš konkurentų.", 4.5, 9.0),
    ("Todėl jie ir uždirba mažiau, nei galėtų.", 9.5, 13.0),
    ("Jis tai suprato tik po trejų metų verslo pradžioje.", 13.5, 18.0),
    ("Kaip tada nustatyti teisingą kainą savo paslaugai?", 18.5, 22.0),
    ("Atsakymas paprastas: skaičiuokite savo laiko vertę ir klientų naudą.", 22.5, 28.0),
    ("Bet tai tinka ne visiems, išskyrus labai mažas paslaugas.", 28.5, 33.0),
    ("Ačiū, kad klausėtės iki galo.", 33.5, 36.0),
]


def _ok(r, cid):
    return next(c["ok"] for c in r["checks"] if c["id"] == cid)


def test_detects_missing_context_and_suggests_bounds_without_changing_text():
    r = cc.check(SEG, 2, 4)                                   # „Todėl jie…“ … „Kaip …?“
    assert not _ok(r, "start") and not _ok(r, "meaning") and not _ok(r, "ending")
    assert r["need_before"] >= 1 and r["need_after"] >= 1
    a, b = cc.improve(SEG, 2, 4, 10, 40)
    assert a < 2 and b > 4                                    # praplėsta į abi puses
    assert cc._bad(SEG, a, b) < cc._bad(SEG, 2, 4)
    good = cc.check(SEG, 0, 1)
    assert all(c["ok"] for c in good["checks"] if c["id"] != "topic")


def test_qualifier_after_clip_is_flagged():
    r = cc.check(SEG, 4, 5)                                   # po atsakymo eina „Bet … išskyrus …“
    assert not _ok(r, "meaning") and "išlyga" in next(c["detail"] for c in r["checks"] if c["id"] == "meaning")


def test_orphan_pronoun_reference():
    r = cc.check(SEG, 3, 5)                                   # „Jis tai suprato…“ – kas „jis“?
    assert not _ok(r, "reference")


def test_annotate_adds_explanation_and_suggestion():
    cand = longform._clip(SEG, 2, 4, 36.0, score=7, title="T", hook="H", reason="Stiprus klausimas.",
                          context_note="Žiūrovas supranta, kad kalbama apie kainas.")
    cc.annotate(cand, SEG, 10, 40)
    assert not cand["context"]["ok"] and cand["context"]["suggestion"]["start"] < cand["start"]
    assert "Stiprus klausimas" in cand["why"] and "kainas" in cand["why"]
    assert cand["text"].startswith("Todėl jie")               # pats tekstas nepakeistas


def test_ai_note_comes_from_same_call_and_adjust_endpoint(client, make_user, mocks, monkeypatch, tmp_path):
    import video_editor
    from conftest import ff
    src = str(tmp_path / "ilgas.mp4")
    ff("-f", "lavfi", "-i", "testsrc2=size=320x568:rate=25:duration=40", "-f", "lavfi", "-i", "sine=f=220:d=40",
       "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", src)
    monkeypatch.setattr(video_editor, "transcribe", lambda path, client, language=None, prompt=None:
                        ([], SEG, "lithuanian"))
    calls = []

    def handler(kw):
        calls.append(kw)
        assert "context_note" in kw["messages"][0]["content"]
        return NS(content=json.dumps({"clips": [{"start_seg": 2, "end_seg": 4, "title": "Kainos", "hook": "Kaina",
                                                 "reason": "Klausimas", "context_note": "Kalbama apie kainas.",
                                                 "score": 8}]}))
    mocks["ai_client"] = fake_ai(handler)
    _, h = make_user("premium")
    _, other = make_user("premium")
    pid = new_project(client, h)
    upload(client, h, pid, src)
    st = wait_job(client, h, client.post(f"/api/projects/{pid}/longform", json={"min_len": 15, "max_len": 30},
                                         headers=h).json())
    assert st["status"] == "done", st and len(calls) == 1      # vienas DI kvietimas
    c = st["result"]["candidates"][0]
    assert c["context"]["suggestion"] and "Kalbama apie kainas" in c["why"]
    assert client.post(f"/api/projects/{pid}/longform/adjust", json={"id": 0}, headers=other).status_code == 404
    new = client.post(f"/api/projects/{pid}/longform/adjust", json={"id": 0}, headers=h).json()
    assert new["start"] < c["start"] and new["adjusted"] and new["hook"] == "Kaina"
    # antra paieška – kalba jau atpažinta: nemokama, minutės nenurašomos antrą kartą
    me = client.get("/api/me", headers=h).json()["minutes_left"]
    wait_job(client, h, client.post(f"/api/projects/{pid}/longform", json={"min_len": 15, "max_len": 30},
                                    headers=h).json())
    assert client.get("/api/me", headers=h).json()["minutes_left"] == me
    est = client.get(f"/api/projects/{pid}/estimate?op=longform", headers=h).json()
    assert est["free"] and est["minutes"] == [0.0, 0.0]
