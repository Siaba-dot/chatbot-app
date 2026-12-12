"""🔗 vidIQ per jų MCP serverį su vartotojo API raktu (tik skaitymas): populiarūs Reels / TikTok ir kabliuko įvertinimas.

Kiekvienas vartotojas jungiasi savo vidIQ paskyra ir naudoja savo plano kreditus (raktas –
app.vidiq.com/account/settings/mcp). Be žiniatinklio karkasų: tik standartinė biblioteka.
"""
import json
import os
import re
import urllib.error
import urllib.request

URL = os.environ.get("REELS_VIDIQ_MCP", "https://mcp.vidiq.com/mcp")
TIMEOUT = int(os.environ.get("REELS_VIDIQ_TIMEOUT", "60"))
PROTOCOL = "2025-06-18"
KEY_RE = re.compile(r"[A-Za-z0-9_\-.]{16,256}")
KEY_PAGE = "app.vidiq.com/account/settings/mcp"


class VidiqError(Exception):
    """Klaida, kurią galima rodyti vartotojui (lietuviškai, be vidinių detalių)."""


def _events(body, ctype):
    """JSON arba SSE (text/event-stream) atsakymas -> JSON-RPC žinučių sąrašas."""
    if "text/event-stream" in (ctype or ""):
        out = []
        for line in body.splitlines():
            if line.startswith("data:"):
                try:
                    out.append(json.loads(line[5:].strip()))
                except ValueError:
                    continue
        return out
    try:
        j = json.loads(body) if body.strip() else None
    except ValueError:
        return []
    return j if isinstance(j, list) else [j] if j else []


def _post(headers, msg):
    req = urllib.request.Request(URL, data=json.dumps(msg).encode(), headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            return r.headers.get("Mcp-Session-Id"), _events(r.read().decode("utf-8", "replace"),
                                                            r.headers.get("Content-Type"))
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            raise VidiqError(f"vidIQ raktas netinka arba atšauktas. Susikurkite naują: {KEY_PAGE}") from None
        if e.code == 429:
            raise VidiqError("vidIQ šiuo metu riboja užklausas – pabandykite po minutės.") from None
        raise VidiqError("vidIQ neatsakė – pabandykite vėliau.") from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise VidiqError("Nepavyko susisiekti su vidIQ – pabandykite vėliau.") from None


def call(key, tool, args=None):
    """Vienas vidIQ įrankis -> tekstas (MCP: initialize -> initialized -> tools/call)."""
    if not key or not KEY_RE.fullmatch(key):
        raise VidiqError("Neteisingas vidIQ rakto formatas.")
    h = {"Authorization": "Bearer " + key, "Content-Type": "application/json",
         "Accept": "application/json, text/event-stream", "MCP-Protocol-Version": PROTOCOL}
    sid, _ = _post(h, {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
        "protocolVersion": PROTOCOL, "capabilities": {}, "clientInfo": {"name": "reels-studija", "version": "1"}}})
    if sid:
        h["Mcp-Session-Id"] = sid
    _post(h, {"jsonrpc": "2.0", "method": "notifications/initialized"})
    _, evs = _post(h, {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                       "params": {"name": tool, "arguments": args or {}}})
    res = next((e for e in evs if isinstance(e, dict) and e.get("id") == 2), None)
    if res is None:
        raise VidiqError("vidIQ atsakymas neatpažintas – pabandykite vėliau.")
    if res.get("error"):
        raise VidiqError(_friendly(str(res["error"].get("message") or "")))
    r = res.get("result") or {}
    text = "\n".join(c.get("text", "") for c in r.get("content") or [] if c.get("type") == "text").strip()
    if r.get("isError"):
        raise VidiqError(_friendly(text))
    return text


def _friendly(msg):
    if re.search(r"credit|insufficient|balance", msg, re.I):
        return "Baigėsi vidIQ kreditai – jie atsinaujina kitą mėnesį (arba padidinkite vidIQ planą)."
    if re.search(r"auth|token|key|permission", msg, re.I):
        return f"vidIQ raktas netinka arba atšauktas. Susikurkite naują: {KEY_PAGE}"
    return "vidIQ nepavyko atlikti užklausos – pabandykite vėliau."


def _json(text):
    try:
        j = json.loads(text)
        return j if isinstance(j, dict) else {}
    except ValueError:
        return {}


def balance(key):
    """Kreditų likutis (nemokama užklausa – ja ir tikrinamas raktas)."""
    j = _json(call(key, "vidiq_balance"))
    return {"credits": int(j.get("totalCredits") or 0), "max": int(j.get("maxRenewableCredits") or 0),
            "resets": str(j.get("renewableResetsAt") or "")[:10]}


def score_hook(key, text):
    """Kabliuko / antraštės įvertinimas 0–100 (5 kreditai)."""
    j = _json(call(key, "vidiq_score_title", {"title": text[:200], "type": "short"}))
    if not isinstance(j.get("score"), (int, float)):
        raise VidiqError("vidIQ negrąžino įvertinimo – pabandykite vėliau.")
    return int(round(j["score"]))


def outliers(key, niche, per_platform=5):
    """Šiuo metu išsiveržę Reels / TikTok jūsų srityje (5 kreditai)."""
    text = call(key, "vidiq_instagram_tiktok_outlier_search", {
        "query": niche[:300], "resultsPerPlatform": max(1, min(10, per_platform)),
        "audienceQuery": f"Culture/Region: Lithuania/Europe; Global: true; Demographics: people interested in {niche[:200]};"})
    return parse_outliers(text)


_FIELD = re.compile(r"^\s*\*\*(\w+)\*\*:\s*(.*)$")
_SUB = re.compile(r"^\s+(\w+):\s*(.+)$")
_VIEWS = re.compile(r"([\d.,]+[KMB]?)\s+views\s*\(([\d.,]+)x[^)]*\)", re.I)
_URL = re.compile(r"https://(?:www\.)?(?:instagram\.com|tiktok\.com)/\S+")


def parse_outliers(text):
    """vidIQ tekstinis atsakymas -> {"instagram": [...], "tiktok": [...]} (tik saugūs laukai, nuorodos – tik IG/TikTok)."""
    out, platform, item, field = {"instagram": [], "tiktok": []}, None, None, None
    for line in (text or "").splitlines():
        h = re.match(r"^##\s+(Instagram|TikTok)", line, re.I)
        if h:
            platform, item = h.group(1).lower(), None
            continue
        if platform is None:
            continue
        m = re.match(r"^\*\*@([\w.]+)\*\*\s*[—-]\s*\"?(.*)", line)
        if m:
            item = {"handle": m.group(1)[:60], "caption": m.group(2).strip('" ')[:200], "views": "", "ratio": None,
                    "url": "", "concept": "", "hook": "", "hook_text": "", "format": ""}
            out[platform].append(item)
            field = None
            continue
        if item is None:
            continue
        v = _VIEWS.search(line)
        if v and not item["views"]:
            item["views"], item["ratio"] = v.group(1), float(v.group(2).replace(",", ""))
        u = _URL.search(line)
        if u and not item["url"]:
            item["url"] = u.group(0)[:300]
        f = _FIELD.match(line)
        if f:
            field = f.group(1)
            if field.endswith("_concept"):
                item["concept"] = f.group(2)[:400]
            continue
        s = _SUB.match(line)
        if s and field == "hook_0_3s":
            if s.group(1) == "visual":
                item["hook"] = s.group(2)[:300]
            elif s.group(1) == "text":
                item["hook_text"] = s.group(2)[:150]
        elif s and field == "format" and s.group(1) == "template":
            item["format"] = s.group(2)[:300]
    return out
