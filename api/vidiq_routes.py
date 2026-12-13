"""🔗 vidIQ prijungimas su vartotojo API raktu: raktas, kreditų likutis, populiarūs Reels / TikTok, kabliuko įvertinimas.

Atskiras modulis (server.py jau didelis). Raktas saugomas tik serveryje, užšifruotas serverio paslaptimi
(HMAC srautas + HMAC parašas – be papildomų bibliotekų), naršyklei rodomos tik paskutinės 4 rakto raidės.
Kiekvienas vartotojas naudoja SAVO vidIQ plano kreditus – vienas raktas keliems vartotojams nedalinamas.
"""
import base64
import hashlib
import hmac
import json
import os
import threading
import time
from typing import Optional

from fastapi import Depends, HTTPException
from pydantic import BaseModel

import accounts
import vidiq

WINDOW, MAX_CALLS = 600, 20      # daugiausia vidIQ užklausų vienam vartotojui per 10 min.
_calls, _busy = {}, set()
_lock = threading.Lock()


class KeyBody(BaseModel):
    key: str


class TrendsBody(BaseModel):
    niche: Optional[str] = None


class HookBody(BaseModel):
    text: str


def _file():
    return os.path.join(accounts.DATA_DIR, "vidiq_keys.json")


def _stream(k, nonce, n):
    out, i = b"", 0
    while len(out) < n:
        out += hmac.new(k, nonce + i.to_bytes(4, "big"), hashlib.sha256).digest()
        i += 1
    return out[:n]


def seal(secret, username, plain):
    """Raktas -> užšifruotas tekstas (atsitiktinis nonce, parašas susietas su vartotoju)."""
    ek = hmac.new(secret, b"vidiq-enc", hashlib.sha256).digest()
    mk = hmac.new(secret, b"vidiq-mac", hashlib.sha256).digest()
    nonce, data = os.urandom(16), plain.encode()
    ct = bytes(a ^ b for a, b in zip(data, _stream(ek, nonce, len(data))))
    tag = hmac.new(mk, nonce + ct + username.encode(), hashlib.sha256).digest()[:16]
    return base64.urlsafe_b64encode(nonce + ct + tag).decode()


def unseal(secret, username, token):
    try:
        raw = base64.urlsafe_b64decode(token.encode())
    except (ValueError, TypeError):
        return None
    if len(raw) < 33:
        return None
    nonce, ct, tag = raw[:16], raw[16:-16], raw[-16:]
    mk = hmac.new(secret, b"vidiq-mac", hashlib.sha256).digest()
    if not hmac.compare_digest(tag, hmac.new(mk, nonce + ct + username.encode(), hashlib.sha256).digest()[:16]):
        return None
    ek = hmac.new(secret, b"vidiq-enc", hashlib.sha256).digest()
    return bytes(a ^ b for a, b in zip(ct, _stream(ek, nonce, len(ct)))).decode("utf-8", "replace")


def _read():
    try:
        with open(_file(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _write(data):
    os.makedirs(accounts.DATA_DIR, exist_ok=True)
    tmp = _file() + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f)
    os.chmod(tmp, 0o600)
    os.replace(tmp, _file())


def _translate(client, items):
    """Idėjų laukai lietuviškai (jei yra AI); nepavykus – paliekama kaip vidIQ grąžino."""
    keys = ("concept", "hook", "hook_text", "format")
    src = [{k: it.get(k, "") for k in keys} for it in items]
    if not client or not src:
        return items
    try:
        r = client.chat.completions.create(
            model="gpt-4.1-mini", temperature=0, response_format={"type": "json_object"},
            messages=[{"role": "system", "content": "Translate every string value to natural Lithuanian. Keep the "
                       "JSON structure and keys. Return {\"items\": [...]} with the same number of items."},
                      {"role": "user", "content": json.dumps({"items": src}, ensure_ascii=False)}])
        out = json.loads(r.choices[0].message.content).get("items")
        if isinstance(out, list) and len(out) == len(items):
            for it, tr in zip(items, out):
                if isinstance(tr, dict):
                    it.update({k: str(tr[k])[:400] for k in keys if isinstance(tr.get(k), str)})
    except Exception:
        pass
    return items


def register(app, current_user, load, pdir, save, public, max_upload, ai=None, secret=None, **_):
    def _key(user):
        tok = _read().get(user["username"])
        return unseal(secret(), user["username"], tok) if tok else None

    def _need_key(user):
        k = _key(user)
        if not k:
            raise HTTPException(400, f"Pirmiausia prijunkite vidIQ: įklijuokite API raktą ({vidiq.KEY_PAGE}).")
        return k

    def _run(user, fn, *a):
        """vidIQ užklausa su ribomis: viena vienu metu ir ne daugiau MAX_CALLS per WINDOW (429)."""
        now, u = time.time(), user["username"]
        with _lock:
            recent = [t for t in _calls.get(u, []) if now - t < WINDOW]
            if u in _busy:
                raise HTTPException(429, "vidIQ užklausa jau vykdoma – palaukite.")
            if len(recent) >= MAX_CALLS:
                raise HTTPException(429, "Per daug vidIQ užklausų – pabandykite po kelių minučių.")
            _calls[u] = recent + [now]
            _busy.add(u)
        try:
            return fn(*a)
        except vidiq.VidiqError as e:
            raise HTTPException(400, str(e))
        finally:
            with _lock:
                _busy.discard(u)

    @app.get("/api/vidiq")
    def vidiq_state(user=Depends(current_user)):
        k = _key(user)
        return {"connected": bool(k), "hint": ("…" + k[-4:]) if k else "", "key_page": vidiq.KEY_PAGE}

    @app.put("/api/vidiq")
    def vidiq_connect(body: KeyBody, user=Depends(current_user)):
        k = body.key.strip()
        if not vidiq.KEY_RE.fullmatch(k):
            raise HTTPException(400, f"Tai nepanašu į vidIQ API raktą. Jį rasite: {vidiq.KEY_PAGE}")
        bal = _run(user, vidiq.balance, k)             # tikrinama nemokama užklausa – blogas raktas neišsaugomas
        with _lock:
            data = _read()
            data[user["username"]] = seal(secret(), user["username"], k)
            _write(data)
        return {"connected": True, "hint": "…" + k[-4:], "balance": bal}

    @app.delete("/api/vidiq")
    def vidiq_disconnect(user=Depends(current_user)):
        with _lock:
            data = _read()
            data.pop(user["username"], None)
            _write(data)
        return {"connected": False}

    @app.get("/api/vidiq/balance")
    def vidiq_balance(user=Depends(current_user)):
        return _run(user, vidiq.balance, _need_key(user))

    @app.post("/api/vidiq/trends")
    def vidiq_trends(body: TrendsBody, user=Depends(current_user)):
        niche = (body.niche or "").strip()[:200] or accounts.get_niche(user["username"])
        if not niche:
            raise HTTPException(400, "Įrašykite savo sritį (pvz. „manikiūro salonas“).")
        res = _run(user, vidiq.outliers, _need_key(user), niche)
        client = ai(user) if ai else None
        for p in res:
            res[p] = _translate(client, res[p])
        return dict(res, niche=niche)

    @app.post("/api/vidiq/hook_score")
    def vidiq_hook_score(body: HookBody, user=Depends(current_user)):
        text = body.text.replace("\n", " ").strip()[:200]
        if not text:
            raise HTTPException(400, "Įrašykite kabliuką, kurį norite įvertinti.")
        return {"score": _run(user, vidiq.score_hook, _need_key(user), text)}
