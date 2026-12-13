"""🔗 vidIQ su vartotojo API raktu: MCP užklausa, atsakymų skaitymas, rakto saugojimas, ribos, svetimas raktas."""
import json

import pytest

import accounts
import server as srv
import vidiq

vidiq_routes = srv.vidiq_routes  # tas pats modulis kaip serveryje
KEY = "vq_test_ABCDEFGHIJKLMNOP1234"
OUTLIERS = """## Instagram

**@salonas_a** — "Prieš ir po 💅 #nails"
   61.4K views (29.1x their median of 2.1K) · 1.3K followers · posted 2026-12-07
   https://www.instagram.com/reel/AAA111
   **reel_concept**: A before-and-after manicure transformation.
   **hook_0_3s**:
     visual: Close-up of unpainted nails, then the finished set on the beat drop.
     text: 1% 🔋
   **format**:
     style: Reveal
     template: Static shot toggling between before and after.

## TikTok

**@nails.b** — "Nail tip tutorial!"
   132.5K views (170.2x their median of 778.5) · 36.2K followers · 50s · posted 2026-12-08
   https://www.tiktok.com/@nails.b/video/123
   **tiktok_concept**: Step-by-step tutorial for nail tips.
   **hook_0_3s**:
     visual: Brush applying liquid to the tip.
"""


def fake(tool_answers):
    def h(key, tool, args):
        if key != KEY:
            raise vidiq.VidiqError("vidIQ raktas netinka arba atšauktas.")
        return tool_answers[tool](args) if callable(tool_answers[tool]) else tool_answers[tool]
    return h


ANSWERS = {"vidiq_balance": json.dumps({"totalCredits": 140, "maxRenewableCredits": 150,
                                        "renewableResetsAt": "2027-01-11T16:33:56Z"}),
           "vidiq_score_title": json.dumps({"score": 76}),
           "vidiq_instagram_tiktok_outlier_search": OUTLIERS}


def test_parse_outliers_and_unsafe_links():
    r = vidiq.parse_outliers(OUTLIERS + "\n**@x** — \"y\"\n   1K views (2x their median) https://evil.example/a\n")
    ig, tt = r["instagram"], r["tiktok"]
    assert ig[0]["handle"] == "salonas_a" and ig[0]["views"] == "61.4K" and ig[0]["ratio"] == 29.1
    assert ig[0]["url"] == "https://www.instagram.com/reel/AAA111" and ig[0]["hook_text"] == "1% 🔋"
    assert "before-and-after" in ig[0]["concept"] and ig[0]["format"].startswith("Static")
    assert tt[0]["handle"] == "nails.b" and tt[0]["ratio"] == 170.2 and tt[1]["url"] == ""   # svetima nuoroda nepraleidžiama
    assert vidiq.parse_outliers("") == {"instagram": [], "tiktok": []}


def test_mcp_call_handshake_sse_and_errors(monkeypatch):
    sent = []

    def post(headers, msg):
        sent.append((dict(headers), msg))
        if msg.get("method") == "initialize":
            return "sess-1", [{"jsonrpc": "2.0", "id": 1, "result": {}}]
        if msg.get("method") == "tools/call":
            return None, vidiq._events('event: message\ndata: {"jsonrpc":"2.0","id":2,"result":{"content":'
                                       '[{"type":"text","text":"{\\"score\\": 81}"}]}}\n\n', "text/event-stream")
        return None, []
    monkeypatch.setattr(vidiq, "_post", post)
    call = vidiq.call  # šiame teste be „mocks“ – tikra funkcija, tik tinklas (_post) imituotas
    assert json.loads(call(KEY, "vidiq_score_title", {"title": "x", "type": "short"}))["score"] == 81
    assert sent[0][0]["Authorization"] == "Bearer " + KEY and sent[2][0]["Mcp-Session-Id"] == "sess-1"
    assert [m.get("method") for _, m in sent] == ["initialize", "notifications/initialized", "tools/call"]
    with pytest.raises(vidiq.VidiqError):
        call("blogas raktas su tarpais", "vidiq_balance")
    monkeypatch.setattr(vidiq, "_post", lambda h, m: (None, [{"jsonrpc": "2.0", "id": 2, "result": {
        "isError": True, "content": [{"type": "text", "text": "Insufficient credits"}]}}]))
    with pytest.raises(vidiq.VidiqError, match="kreditai"):
        call(KEY, "vidiq_balance")


def test_seal_roundtrip_and_tamper():
    s = b"x" * 32
    tok = vidiq_routes.seal(s, "a@b.lt", KEY)
    assert KEY not in tok and vidiq_routes.unseal(s, "a@b.lt", tok) == KEY
    assert vidiq_routes.unseal(s, "kitas@b.lt", tok) is None             # kito vartotojo įrašas netinka
    assert vidiq_routes.unseal(b"y" * 32, "a@b.lt", tok) is None and vidiq_routes.unseal(s, "a@b.lt", "zz") is None


def test_owner_connects_and_uses_vidiq(client, make_user, mocks):
    name, h = make_user("basic")
    mocks["vidiq"] = fake(ANSWERS)
    assert client.get("/api/vidiq", headers=h).json()["connected"] is False
    assert client.post("/api/vidiq/hook_score", json={"text": "x"}, headers=h).status_code == 400   # neprijungta
    assert client.put("/api/vidiq", json={"key": "per trumpas"}, headers=h).status_code == 400
    assert client.put("/api/vidiq", json={"key": KEY[:-1] + "Z"}, headers=h).status_code == 400  # vidIQ atmetė
    r = client.put("/api/vidiq", json={"key": KEY}, headers=h)
    assert r.status_code == 200 and r.json()["balance"]["credits"] == 140 and r.json()["hint"] == "…1234"
    raw = open(vidiq_routes._file(), encoding="utf-8").read()
    assert KEY not in raw                                                  # diske – tik užšifruotas
    st = client.get("/api/vidiq", headers=h).json()
    assert st["connected"] and "key" not in st and KEY not in json.dumps(st)

    assert client.post("/api/vidiq/hook_score", json={"text": "3 klaidos, kurias daro visi"}, headers=h).json() == {"score": 76}
    assert mocks["vidiq_calls"][-1][2] == {"title": "3 klaidos, kurias daro visi", "type": "short"}
    assert client.post("/api/vidiq/trends", json={}, headers=h).status_code == 400              # nėra srities
    accounts.set_niche(name, "manikiūro salonas")
    t = client.post("/api/vidiq/trends", json={}, headers=h).json()
    assert t["niche"] == "manikiūro salonas" and t["instagram"][0]["handle"] == "salonas_a" and len(t["tiktok"]) == 1
    assert "manikiūro salonas" in mocks["vidiq_calls"][-1][2]["query"]
    assert client.get("/api/vidiq/balance", headers=h).json()["max"] == 150

    assert client.delete("/api/vidiq", headers=h).json() == {"connected": False}
    assert client.get("/api/vidiq", headers=h).json()["connected"] is False


def test_trends_translated_when_ai_available(client, make_user, mocks):
    import types
    _, h = make_user("premium")
    mocks["vidiq"] = fake(ANSWERS)

    def create(**kw):
        items = json.loads(kw["messages"][1]["content"])["items"]
        out = [{k: "LT " + v if v else v for k, v in it.items()} for it in items]
        return types.SimpleNamespace(choices=[types.SimpleNamespace(message=types.SimpleNamespace(
            content=json.dumps({"items": out}, ensure_ascii=False)))])
    mocks["ai_client"] = types.SimpleNamespace(chat=types.SimpleNamespace(completions=types.SimpleNamespace(create=create)))
    client.put("/api/vidiq", json={"key": KEY}, headers=h)
    t = client.post("/api/vidiq/trends", json={"niche": "manikiūras"}, headers=h).json()
    assert t["instagram"][0]["concept"].startswith("LT ") and t["tiktok"][0]["hook"].startswith("LT ")


def test_other_user_never_uses_my_key_and_limits(client, make_user, mocks):
    _, h = make_user("basic")
    _, h2 = make_user("basic")
    mocks["vidiq"] = fake(ANSWERS)
    client.put("/api/vidiq", json={"key": KEY}, headers=h)
    assert client.get("/api/vidiq", headers=h2).json()["connected"] is False
    assert client.post("/api/vidiq/hook_score", json={"text": "x"}, headers=h2).status_code == 400
    assert all(k == KEY for k, _, _ in mocks["vidiq_calls"])
    n = len(mocks["vidiq_calls"])
    codes = [client.post("/api/vidiq/hook_score", json={"text": f"k{i}"}, headers=h).status_code
             for i in range(vidiq_routes.MAX_CALLS + 2)]
    assert codes.count(429) >= 2 and len(mocks["vidiq_calls"]) - n < vidiq_routes.MAX_CALLS + 1
