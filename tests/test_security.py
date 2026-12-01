"""🔒 Saugumo testai: neprisijungus, svetimi projektai, administratoriaus sritis, kelių (path traversal) ir teksto
(injection) atakos, apkrova ir limitai.

Testai patys surenka VISUS serverio adresus (app.routes), todėl naujas adresas automatiškai tikrinamas:
- jei jis turi būti pasiekiamas be prisijungimo – įrašykite jį į PUBLIC ir paaiškinkite kodėl;
- jei jis administratoriaus – adresas turi prasidėti /api/admin/;
- jei jis dirba su projektu – {pid} kelyje ir _load(user, pid) (kitaip svetimo projekto testas nepraeis).
Žr. CLAUDE.md → „Saugumas“.
"""
import os
import re
import threading
import time

import pytest
from fastapi.routing import APIRoute

import accounts
import server as srv
from conftest import PASSWORD, new_project, upload

# Adresai be prisijungimo – kiekvienas su priežastimi. Naujas viešas adresas = sąmoningas sprendimas čia.
PUBLIC = {
    ("GET", "/api/health"): "serverio būklė (Docker / Caddy)",
    ("GET", "/api/public/settings"): "prisijungimo puslapio tekstai, kainos",
    ("GET", "/api/options"): "šablonų, muzikos sąrašai (be vartotojo duomenų)",
    ("GET", "/api/scripts/options"): "scenarijų tipai (be vartotojo duomenų)",
    ("GET", "/api/music/{name:path}"): "muzikos pavyzdžiai – tik iš bibliotekos sąrašo",
    ("POST", "/api/login"): "prisijungimas (ribojami bandymai)",
    ("POST", "/api/register"): "registracija (ribojama, honeypot)",
    ("POST", "/api/password/forgot"): "slaptažodžio priminimas (neatskleidžia, ar vartotojas yra)",
    ("POST", "/api/password/reset"): "slaptažodžio keitimas su vienkartiniu žetonu",
    ("POST", "/api/billing/webhook"): "Stripe – tikrinamas parašas",
}

TRAVERSAL = ["../../../../etc/passwd", "..%2F..%2F..%2Fetc%2Fpasswd", "..\\..\\..\\etc\\passwd", "%00", "/etc/passwd"]


def routes():
    for r in srv.app.routes:
        if isinstance(r, APIRoute) and r.path.startswith("/api/"):
            for m in sorted(r.methods - {"HEAD", "OPTIONS"}):
                yield m, r.path


def fill(path, **values):
    """Kelio parametrai -> reikšmės (nenurodyti – „x“)."""
    return re.sub(r"\{(\w+)(?::\w+)?\}", lambda m: values.get(m.group(1), "x"), path)


def call(client, method, url, headers=None):
    kw = {} if method in ("GET", "DELETE") else {"json": {}}
    return client.request(method, url, headers=headers or {}, **kw)


# ---------- neprisijungus ----------
def test_public_list_is_up_to_date():
    """PUBLIC sąraše – tik egzistuojantys adresai (pašalinus adresą, išbraukite ir čia)."""
    assert set(PUBLIC) <= set(routes())


@pytest.mark.parametrize("method,path", [r for r in routes() if r not in PUBLIC])
def test_every_private_route_requires_login(client, method, path):
    url = fill(path, pid="0123456789ab")
    assert call(client, method, url).status_code == 401, f"{method} {path} pasiekiamas neprisijungus"
    assert call(client, method, url, {"Authorization": "Bearer blogas.zetonas"}).status_code == 401


def test_forged_expired_and_disabled_tokens_rejected(client, make_user, monkeypatch):
    name, h = make_user("basic")
    token = h["Authorization"].split()[1]
    body, sig = token.split(".")
    forged = srv.make_token("admin").split(".")[0] + "." + sig            # svetimas vardas su senu parašu
    assert client.get("/api/me", headers={"Authorization": "Bearer " + forged}).status_code == 401
    monkeypatch.setattr(srv, "TOKEN_DAYS", -1)                             # pasibaigęs žetonas
    assert client.get("/api/me", headers={"Authorization": "Bearer " + srv.make_token(name)}).status_code == 401
    monkeypatch.undo()
    users = accounts.managed_users()                                       # išjungta paskyra
    users[name]["active"] = False
    accounts.save_managed_users(users)
    assert client.get("/api/me", headers=h).status_code == 401


# ---------- svetimi duomenys (IDOR) ----------
def test_other_user_cannot_touch_any_project_route(client, make_user, media):
    _, ha = make_user("premium")
    _, hb = make_user("premium")
    pid = new_project(client, ha, title="Slaptas")
    cid = upload(client, ha, pid, media["portrait"])["clips"][0]["id"]
    before = client.get(f"/api/projects/{pid}", headers=ha).json()
    leaks = []
    for method, path in routes():
        if "{pid}" not in path:
            continue
        r = call(client, method, fill(path, pid=pid, cid=cid, name="preview.mp4"), hb)
        if r.status_code < 400 or "Slaptas" in r.text:
            leaks.append(f"{method} {path} -> {r.status_code}")
    assert not leaks, "Svetimas vartotojas pasiekia projektą: " + ", ".join(leaks)
    after = client.get(f"/api/projects/{pid}", headers=ha).json()
    assert after["title"] == before["title"] and len(after["clips"]) == len(before["clips"])


def test_other_user_cannot_see_or_cancel_job(client, make_user):
    a, ha = make_user("basic")
    _, hb = make_user("basic")
    pid = new_project(client, ha)
    srv._jobs["secjob000001"] = {"id": "secjob000001", "user": a, "project": pid, "kind": "render",
                                 "status": "running", "progress": 0.5, "message": "", "created": time.time(),
                                 "result": None}
    try:
        assert client.get("/api/jobs/secjob000001", headers=hb).status_code == 404
        assert client.post("/api/jobs/secjob000001/cancel", headers=hb).status_code == 404
        assert client.get("/api/jobs/secjob000001", headers=ha).status_code == 200
    finally:
        srv._jobs.pop("secjob000001", None)


@pytest.mark.parametrize("plan", ["basic", "premium"])
def test_admin_routes_forbidden_for_clients(client, make_user, plan):
    _, h = make_user(plan)
    open_ = [f"{m} {p}" for m, p in routes()
             if p.startswith("/api/admin/") and call(client, m, fill(p, name="x"), h).status_code != 403]
    assert not open_, "Administratoriaus adresai pasiekiami klientui: " + ", ".join(open_)


# ---------- kelių atakos (path traversal) ----------
def test_path_traversal_in_ids_and_file_names(client, make_user, media):
    _, h = make_user("basic")
    pid = new_project(client, h)
    cid = upload(client, h, pid, media["portrait"])["clips"][0]["id"]
    bad = []
    for method, path in routes():
        params = re.findall(r"\{(\w+)", path)
        if method != "GET" or not params:
            continue
        for p in params:
            for evil in TRAVERSAL:
                vals = {"pid": pid, "cid": cid, "name": "preview.mp4", p: evil}
                r = client.get(fill(path, **vals), headers=h)
                if r.status_code < 400:
                    bad.append(f"{path} [{p}={evil}] -> {r.status_code}")
                assert "root:x:0:0" not in r.text, f"{path} atskleidė sistemos failą"
    assert not bad, bad


def test_upload_filename_cannot_escape_project(client, make_user, media):
    _, h = make_user("basic")
    pid = new_project(client, h)
    with open(media["portrait"], "rb") as f:
        r = client.post(f"/api/projects/{pid}/clips", files={"file": ("../../../../../evil.mp4", f)}, headers=h)
    assert r.status_code == 200
    data = os.environ["REELS_DATA_DIR"]
    stray = [os.path.join(d, n) for d, _, fs in os.walk(data) for n in fs if n == "evil.mp4"]
    assert not stray, stray
    assert not os.path.exists(os.path.join(os.path.dirname(data), "evil.mp4"))


# ---------- teksto atakos (injection) ----------
EVIL_TEXT = ("Labas'; rm -rf / ; $(touch /tmp/reels_pwned) `id` [0:v]drawtext=text=x:fontfile=/etc/passwd; "
             "{\\fs300\\c&HFF&} \\N %{pts} \" \\' <script>alert(1)</script> ąčęėįšųūž")


def test_evil_text_is_safe_in_render(client, make_user, media):
    """Vartotojo tekstas titruose, kabliuke, pavadinime negali sugadinti ffmpeg komandos ar jos paleisti."""
    from conftest import wait_job
    if os.path.exists("/tmp/reels_pwned"):
        os.unlink("/tmp/reels_pwned")
    _, h = make_user("basic")
    pid = new_project(client, h, title=EVIL_TEXT[:60])
    upload(client, h, pid, media["portrait"])
    r = client.put(f"/api/projects/{pid}/settings", headers=h, json={"settings": {
        "subtitle_text": EVIL_TEXT, "hook": EVIL_TEXT[:80], "cta": EVIL_TEXT[:60], "handle": "@x'; ls"}})
    assert r.status_code == 200, r.text
    st = wait_job(client, h, client.post(f"/api/projects/{pid}/render", json={"quick": True}, headers=h).json(),
                  timeout=300)
    assert st["status"] == "done", st
    assert not os.path.exists("/tmp/reels_pwned"), "tekstas buvo įvykdytas kaip komanda"
    r = client.get(f"/api/projects/{pid}/files/preview.mp4", params={"download": True}, headers=h)
    assert r.status_code == 200
    cd = r.headers.get("content-disposition", "")
    assert "\n" not in cd and "\r" not in cd and "/" not in cd.split("filename", 1)[-1]


@pytest.mark.parametrize("username", ["admin' OR '1'='1", "admin\"--", "../admin", "a" * 5000, "admin\x00"])
def test_login_injection_rejected(client, username):
    srv._login_fails.clear()
    r = client.post("/api/login", json={"username": username, "password": "' OR '1'='1"})
    assert r.status_code in (401, 422)
    srv._login_fails.clear()


# ---------- apkrova ir limitai ----------
def test_login_bruteforce_is_blocked(client, make_user, monkeypatch):
    monkeypatch.setattr(srv.time, "sleep", lambda s: None)  # testas greitas
    srv._login_fails.clear()
    name, _ = make_user("basic")
    codes = [client.post("/api/login", json={"username": name, "password": f"blogas{i}"}).status_code
             for i in range(srv.LOGIN_FAILS_PER_USER)]
    assert set(codes) == {401}
    r = client.post("/api/login", json={"username": name, "password": PASSWORD})
    assert r.status_code == 429, "po daugelio bandymų net teisingas slaptažodis turi būti blokuojamas"
    srv._login_fails.clear()
    assert client.post("/api/login", json={"username": name, "password": PASSWORD}).status_code == 200


def test_render_queue_limit_per_user(client, make_user):
    """Vienas vartotojas negali užversti serverio darbais (daugiausia 2 vienu metu)."""
    a, h = make_user("basic")
    pids = [new_project(client, h) for _ in range(3)]
    fake = {}
    for i, p in enumerate(pids[:2]):
        jid = f"loadjob0000{i}"
        fake[jid] = {"id": jid, "user": a, "project": p, "kind": "render", "status": "running", "progress": 0,
                     "message": "", "created": time.time(), "result": None}
    srv._jobs.update(fake)
    try:
        r = client.post(f"/api/projects/{pids[2]}/render", json={"quick": True}, headers=h)
        assert r.status_code == 429
    finally:
        for jid in fake:
            srv._jobs.pop(jid, None)


def test_upload_size_limit(client, make_user, monkeypatch, tmp_path):
    monkeypatch.setattr(srv, "MAX_UPLOAD", 1024)
    name, h = make_user("basic")
    pid = new_project(client, h)
    big = tmp_path / "big.mp4"
    big.write_bytes(os.urandom(4096))
    with open(big, "rb") as f:
        r = client.post(f"/api/projects/{pid}/clips", files={"file": ("big.mp4", f)}, headers=h)
    assert r.status_code == 413
    assert not os.listdir(os.path.join(srv._pdir({"username": name}, pid), "clips"))  # nebaigtas failas ištrintas


def test_parallel_requests_stay_correct(client, make_user):
    """Daug lygiagrečių užklausų: kiekvienas gauna tik savo duomenis, serveris nelūžta."""
    users = [make_user("basic") for _ in range(4)]
    pids = {name: new_project(client, h, title=f"P-{name}") for name, h in users}
    errors = []

    def worker(name, h):
        for _ in range(15):
            r = client.get("/api/projects", headers=h)
            titles = {p["title"] for p in r.json()} if r.status_code == 200 else None
            if titles != {f"P-{name}"}:
                errors.append((name, r.status_code, titles))

    ts = [threading.Thread(target=worker, args=u) for u in users]
    t0 = time.time()
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert not errors, errors[:3]
    assert time.time() - t0 < 30
    assert len(pids) == 4
