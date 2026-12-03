"""🤖 Grafika video apie DI ir automatizavimą.

ASS vektoriai (lengvi, be didelės atminties), piešiami kartu su kita grafika (animations.animations_ass):
  aichat      – DI pokalbio langas: klausimas „įsirašo“, DI „galvoja“, atsakymas atsiranda eilutė po eilutės
  flow        – automatizavimo schema: blokeliai su rodyklėmis, per kuriuos „bėga“ šviesos taškas
  saving      – sutaupytas laikas / pinigai: skaičius greitai suskaičiuoja (fxpack skaitiklis su užrašu)
  beforeafter – prieš ir po: „Rankomis“ (pilka, lėta juosta) prieš „Su DI“ (ryški, akimirksniu)
  promptcard  – prompto kortelė pabaigoje su kvietimu („Parašyk PROMPT – atsiųsiu“)
Taip pat: žingsnių sąrašas su varnelėmis (checklist_events) ir telefono / kompiuterio rėmelis ekrano įrašui
(device_panel – intarpų režimas „device“).
Planas be AI: auto_plan() pagal ištartus žodžius (neprigalvojama – nėra skaičių, nėra skaitiklio).
"""
import re

import fxpack
import video_editor
from fxpack import SEMI, _c, _circle, _f, _light, _rrect, _wrap
from video_editor import FONT_NAME, _ass_escape

MONO = "JetBrains Mono"
KINDS = {"aichat": "🤖 DI pokalbis", "flow": "🔗 Automatizavimo schema", "saving": "⏱ Sutaupytas laikas",
         "beforeafter": "⚖️ Prieš ir po"}
PROMPT_KIND = "promptcard"
ASS_KINDS = tuple(KINDS) + (PROMPT_KIND,)
LEN = {"aichat": 5.5, "flow": 4.6, "saving": 2.6, "beforeafter": 4.2, PROMPT_KIND: 4.5}
fxpack.LEN.update(LEN)  # bendras ilgių žodynas (kur efektas baigiasi, kas su kuo nesikerta)

_UNIT = r"(\d+(?:[.,]\d+)?)\s*(val\w*|h\b|min\w*|sek\w*|eur\w*|€|dien\w*|savait\w*|kart\w*)"
_AI_RE = re.compile(r"(paklaus|paprašiau|paprašykit|parašiau|klausiu|prompt|užklaus|chatgpt|claude|gemini)", re.I)
_FLOW_RE = re.compile(r"(automatiz|scenarij|procesas|proces[ąo]|integracij|automatišk|make\b|zapier|n8n)", re.I)
_SAVE_RE = re.compile(r"(sutaup|taupo|taupau|greičiau|vietoj|užtrunk|užtrukdavo|uždirb|kainuo|kainav)", re.I)
_BEFORE_RE = re.compile(r"(rankomis|ranka\b|anksčiau|seniau|prieš tai|užtrukdavo)", re.I)
_AFTER_RE = re.compile(r"(dabar|su di|automatišk|per kelias|tik\b)", re.I)
_SPLIT_RE = re.compile(r"\s*(?:→|->|\btada\b|\bpo to\b|\bpaskui\b|\bir tada\b|[,;:])\s*", re.I)


def _short(s, n):
    s = s.strip(" .,!?…–—-")
    return s if len(s) <= n else s[:n - 1].rstrip() + "…"


def _units(text):
    """„2 val.“, „5 min.“, „30 eurų“ – sutrumpinimai su tašku."""
    return [f"{m.group(1)} {m.group(2)}" + ("." if m.group(2).lower() in ("val", "min", "sek") else "")
            for m in re.finditer(_UNIT, text, re.I)]


def flow_steps(text, n=4):
    """„Gaunu laišką, tada DI parašo atsakymą ir įrašo į lentelę“ -> ['Gaunu laišką', 'DI parašo atsakymą', …]."""
    text = str(text or "").split(":", 1)[-1] if ":" in str(text or "") else str(text or "")  # po dvitaškio – žingsniai
    parts = [p for p in _SPLIT_RE.split(text) if p and not _SPLIT_RE.fullmatch(p)]
    out = []
    for p in parts:
        for q in re.split(r"\s+ir\s+", p):
            w = q.split()
            if 1 <= len(w) <= 6 and len(out) < n:
                out.append(_short(" ".join(w), 26))
    return out


# ======================= planas be AI =======================
def _sentences(words):
    plain = [video_editor.plain(w) for w, _, _ in words]
    sents, cur = [], []
    for i, p in enumerate(plain):
        cur.append(i)
        if re.search(r"[.!?…]$", p):
            sents.append(cur)
            cur = []
    if cur:
        sents.append(cur)
    return [(words[idx[0]][1], " ".join(plain[i] for i in idx).strip()) for idx in sents]


def auto_plan(words, allowed, busy=(), gap=4.0):
    """Kur dėti DI grafiką: pagal tai, kas sakoma. Kiekviena rūšis – vieną kartą."""
    allowed = [k for k in allowed if k in KINDS]
    if not allowed or not words:
        return []
    sents = _sentences(list(words))
    plan = []

    def free(t, kind):  # nesikerta: ankstesnis efektas jau baigėsi, o šis baigsis iki kito pradžios
        spans = [(p["t"], LEN[p["kind"]]) for p in plan] + [(b, gap) for b in busy]
        return all((t >= a + max(gap, la + 0.4)) or (a >= t + max(gap, LEN[kind] + 0.4)) for a, la in spans)

    for i, (t, s) in enumerate(sents):
        nxt = sents[i + 1][1] if i + 1 < len(sents) else ""
        used = {p["kind"] for p in plan}
        cand = None
        u = _units(s)
        if "beforeafter" in allowed and "beforeafter" not in used and _BEFORE_RE.search(s) \
                and (_AFTER_RE.search(s) or _AFTER_RE.search(nxt)):
            vals = (u + _units(nxt))[:2]
            cand = {"kind": "beforeafter", "title": vals[0] if vals else "", "value": vals[1] if len(vals) > 1 else ""}
        elif "saving" in allowed and "saving" not in used and u and _SAVE_RE.search(s):
            cand = {"kind": "saving", "value": u[0], "title": "sutaupyta" if re.search("sutaup|taup", s, re.I)
                    else ""}
        elif "flow" in allowed and "flow" not in used and _FLOW_RE.search(s):
            steps = flow_steps(s) if len(flow_steps(s)) >= 3 else flow_steps(s + ", " + nxt)
            if len(steps) >= 2:
                cand = {"kind": "flow", "text": " → ".join(steps)}
        elif "aichat" in allowed and "aichat" not in used and _AI_RE.search(s) and nxt:
            cand = {"kind": "aichat", "title": _short(s, 90), "text": _short(nxt, 170)}
        if cand and free(t, cand["kind"]):
            plan.append(dict(cand, t=round(t, 2)))
    return sorted(plan, key=lambda p: p["t"])


def prompt_item(words, prompt):
    """Prompto kortelė – paskutinėmis sekundėmis (kai tekstas įrašytas)."""
    text = str((prompt or {}).get("text") or "").strip()
    if not (prompt or {}).get("on") or not text or not words:
        return None
    end = words[-1][2]
    return {"kind": PROMPT_KIND, "t": round(max(0.0, end - 3.2), 2), "text": text[:400],
            "value": re.sub(r"[^\wĄČĘĖĮŠŲŪŽąčęėįšųūž-]", "", str(prompt.get("word") or "PROMPT"))[:16] or "PROMPT"}


# ======================= piešimas (ASS) =======================
def ass_events(item, W, H, accent_rgb):
    t, kind = item["t"], item["kind"]
    d = LEN[kind]
    ref = min(W, H * 0.75)
    acc = _c(accent_rgb)
    acc_txt = "&H00101010&" if _light(accent_rgb) else "&H00FFFFFF&"
    out = []

    def ev(layer, a, b, tags, text):
        out.append(f"Dialogue: {layer},{video_editor._ass_time(max(0.0, a))},{video_editor._ass_time(b)},A,,0,0,0,,"
                   f"{{{tags}}}{text}")

    def reveal(layer, a, dur, x, y, w, lh, lines, tags):
        """Eilutės atsiranda iš kairės į dešinę (lyg rašoma): kiekviena eilutė – savo laiko dalis."""
        total = sum(max(1, len(ln)) for ln in lines) or 1
        cur = a
        for li, ln in enumerate(lines):
            dt = dur * max(1, len(ln)) / total
            yy = y + li * lh
            ms = _f(dt * 1000)
            ev(layer, cur, e, f"\\an7\\pos({_f(x)},{_f(yy)}){tags}\\clip({_f(x)},{_f(yy - lh * 0.2)},{_f(x)},"
               f"{_f(yy + lh)})\\t(0,{ms},\\clip({_f(x)},{_f(yy - lh * 0.2)},{_f(x + w)},{_f(yy + lh)}))\\fad(0,250)",
               _ass_escape(ln))
            cur += dt

    e = t + d
    if kind == "aichat":
        q = (item.get("title") or "Kaip sutaupyti laiko?").strip()
        ans = (item.get("text") or "Štai trys būdai…").strip()
        fs = round(ref * 0.046)
        cw = W * 0.9
        x, y = (W - cw) / 2, H * 0.1
        qlines = _wrap(q, SEMI, fs, cw * 0.66)[:3]
        alines = _wrap(ans, SEMI, fs, cw - fs * 4.2)[:5]
        lh = fs * 1.32
        head = fs * 2.2
        qh = len(qlines) * lh + fs * 1.2
        ah = len(alines) * lh + fs * 0.6
        ch = head + qh + fs * 1.3 + max(ah, fs * 2.2) + fs * 0.9
        fade = "\\fad(220,300)"
        ev(5, t, e, f"\\an7\\pos({_f(x)},{_f(y)})\\1c&H00241F1C&\\bord0\\shad6\\4c&H78000000&{fade}"
           f"\\fscx92\\fscy92\\t(0,220,\\fscx100\\fscy100)\\p1", _rrect(cw, ch, fs * 0.9))
        for k, col in enumerate(("&H005F5FFF&", "&H0040C8FF&", "&H0054D66B&")):  # lango mygtukai
            ev(6, t, e, f"\\an7\\pos({_f(x + fs * (0.9 + k * 0.85))},{_f(y + fs * 0.75)})\\1c{col}\\bord0\\shad0"
               f"{fade}\\p1", _circle(fs * 0.26))
        ev(6, t, e, f"\\an5\\pos({_f(W / 2)},{_f(y + head * 0.5)})\\fn{SEMI}\\fs{round(fs * 0.8)}\\1c&H00A8A8A8&"
           f"\\bord0\\shad0{fade}", "DI asistentas")
        # klausimas – dešinėje, akcento spalvos burbule, „įsirašo“
        qw = max(video_editor.text_width(SEMI, fs, ln) for ln in qlines) + fs * 1.4
        qx, qy = x + cw - fs * 0.9 - qw, y + head
        ev(6, t + 0.25, e, f"\\an7\\pos({_f(qx)},{_f(qy)})\\1c{acc}\\bord0\\shad0\\fad(150,300)\\p1",
           _rrect(qw, qh, fs * 0.7))
        reveal(7, t + 0.3, 1.1, qx + fs * 0.7, qy + fs * 0.6, qw, lh, qlines,
               f"\\fn{SEMI}\\fs{fs}\\1c{acc_txt}\\bord0\\shad0")
        ay = qy + qh + fs * 1.3
        ix = x + fs * 0.9
        ev(6, t + 1.45, e, f"\\an7\\pos({_f(ix)},{_f(ay)})\\1c{acc}\\bord0\\shad0\\fad(150,300)\\p1",
           _circle(fs * 0.85))  # DI ženkliukas
        ev(7, t + 1.45, e, f"\\an5\\pos({_f(ix + fs * 0.85)},{_f(ay + fs * 0.85)})\\fn{FONT_NAME}\\fs{round(fs * 0.7)}"
           f"\\1c{acc_txt}\\bord0\\shad0\\fad(150,300)", "DI")
        tx = ix + fs * 2.2
        for k in range(3):  # „galvoja…“ taškeliai
            ev(7, t + 1.5, t + 2.4, f"\\an5\\pos({_f(tx + fs * (0.4 + 0.7 * k))},{_f(ay + fs * 0.85)})\\1c&H00B0B0B0&"
               f"\\bord0\\shad0\\alpha&HB0&\\t({k * 150},{k * 150 + 220},\\alpha&H00&)\\t({k * 150 + 220},"
               f"{k * 150 + 440},\\alpha&HB0&)\\p1", _circle(fs * 0.2))
        reveal(7, t + 2.4, min(2.2, d - 2.9), tx, ay + fs * 0.25, cw - (tx - x) - fs * 0.6, lh, alines,
               f"\\fn{SEMI}\\fs{fs}\\1c&H00F2F2F2&\\bord0\\shad0")
    elif kind == "flow":
        steps = [s.strip() for s in str(item.get("text") or "").split("→") if s.strip()][:4] or ["Įvykis", "DI",
                                                                                                  "Rezultatas"]
        n = len(steps)
        fs = round(ref * 0.046)
        bw, bh = W * 0.74, fs * 2.5
        gapy = fs * 1.5
        x = (W - bw) / 2
        y0 = H * 0.5 - (n * bh + (n - 1) * gapy) / 2 - H * 0.08
        step_t = (d - 1.2) / n
        for i, s in enumerate(steps):
            a = t + i * step_t * 0.55
            y = y0 + i * (bh + gapy)
            last = i == n - 1
            col = acc if last else "&H00FFFFFF&"
            tcol = acc_txt if last else "&H00151515&"
            mv = f"\\move({_f(x - 30)},{_f(y)},{_f(x)},{_f(y)},0,220)"
            ev(6, a, e, f"\\an7{mv}\\1c{col}\\bord0\\shad4\\4c&H64000000&\\fad(150,300)\\p1", _rrect(bw, bh, bh * 0.3))
            ev(7, a, e, f"\\an7\\move({_f(x - 30 + fs * 0.5)},{_f(y + bh / 2 - fs * 0.8)},{_f(x + fs * 0.5)},"
               f"{_f(y + bh / 2 - fs * 0.8)},0,220)\\1c{acc if not last else '&H00FFFFFF&'}\\bord0\\shad0\\fad(150,300)"
               f"\\p1", _circle(fs * 0.8))
            ev(8, a, e, f"\\an5\\move({_f(x - 30 + fs * 1.3)},{_f(y + bh / 2)},{_f(x + fs * 1.3)},{_f(y + bh / 2)},"
               f"0,220)\\fn{FONT_NAME}\\fs{round(fs * 0.8)}\\1c{acc_txt if not last else '&H00151515&'}\\bord0\\shad0"
               f"\\fad(150,300)", str(i + 1))
            ev(8, a, e, f"\\an4\\move({_f(x - 30 + fs * 2.6)},{_f(y + bh / 2)},{_f(x + fs * 2.6)},{_f(y + bh / 2)},"
               f"0,220)\\fn{SEMI}\\fs{fs}\\1c{tcol}\\bord0\\shad0\\fad(150,300)", _ass_escape(s))
            if not last:  # rodyklė žemyn ir per ją bėgantis šviesos taškas
                ax, ay = W / 2, y + bh
                ev(5, a + 0.2, e, f"\\an7\\pos({_f(ax - fs * 0.12)},{_f(ay)})\\1c&H00FFFFFF&\\alpha&H40&\\bord0\\shad0"
                   f"\\fad(150,300)\\p1", _rrect(fs * 0.24, gapy, fs * 0.1))
                ev(5, a + 0.2, e, f"\\an7\\pos({_f(ax)},{_f(ay + gapy)})\\1c&H00FFFFFF&\\alpha&H40&\\bord0\\shad0"
                   f"\\fad(150,300)\\p1", f"m 0 0 l {_f(-fs * 0.4)} {_f(-fs * 0.45)} l {_f(fs * 0.4)} {_f(-fs * 0.45)}")
                for rep in range(3):
                    b0 = a + 0.5 + rep * 0.9
                    if b0 + 0.5 < e:
                        ev(9, b0, b0 + 0.5, f"\\an5\\move({_f(ax)},{_f(ay)},{_f(ax)},{_f(ay + gapy)})\\1c{acc}\\bord2"
                           f"\\3c&H00FFFFFF&\\blur2\\shad0\\p1", _circle(fs * 0.22))
    elif kind == "saving":  # skaitiklis su užrašu (tas pats fxpack skaitiklis – vienas piešimas)
        out += fxpack.ass_events(dict(item, kind="counter", title=item.get("title") or "sutaupyta"), W, H, accent_rgb)
    elif kind == "beforeafter":
        fs = round(ref * 0.05)
        pw, ph = W * 0.42, fs * 6.4
        y = H * 0.16
        for i, (label, val, col, slow) in enumerate((("Rankomis", item.get("title") or "", "&H00808080&", True),
                                                     ("Su DI", item.get("value") or "", acc, False))):
            x = W * 0.06 + i * (W * 0.46)
            a = t + (0 if slow else 0.6)
            mv = f"\\move({_f(x)},{_f(y + 40)},{_f(x)},{_f(y)},0,250)"
            ev(6, a, e, f"\\an7{mv}\\1c&H00221C18&\\alpha&H18&\\bord0\\shad4\\4c&H64000000&\\fad(150,300)\\p1",
               _rrect(pw, ph, fs * 0.7))
            ev(7, a, e, f"\\an8\\move({_f(x + pw / 2)},{_f(y + 40 + fs * 0.7)},{_f(x + pw / 2)},{_f(y + fs * 0.7)},0,250)"
               f"\\fn{FONT_NAME}\\fs{round(fs * 0.9)}\\1c{'&H00D0D0D0&' if slow else acc}\\bord0\\shad0\\fad(150,300)",
               _ass_escape(label.upper()))
            if val:
                ev(7, a + 0.2, e, f"\\an8\\pos({_f(x + pw / 2)},{_f(y + fs * 2.2)})\\fn{FONT_NAME}\\fs{round(fs * 1.25)}"
                   f"\\1c&H00FFFFFF&\\bord0\\shad0\\fad(150,300)", _ass_escape(_short(val, 12)))
            bx, by, bwid, bhh = x + fs * 0.7, y + ph - fs * 1.8, pw - fs * 1.4, fs * 0.55
            ev(7, a, e, f"\\an7\\pos({_f(bx)},{_f(by)})\\1c&H00505050&\\bord0\\shad0\\fad(150,300)\\p1",
               _rrect(bwid, bhh, bhh / 2))
            fill_ms = _f((d - 0.6) * 1000) if slow else "450"
            ev(8, a, e, f"\\an7\\pos({_f(bx)},{_f(by)})\\1c{col}\\bord0\\shad0\\clip({_f(bx)},{_f(by)},{_f(bx)},"
               f"{_f(by + bhh)})\\t(0,{fill_ms},\\clip({_f(bx)},{_f(by)},{_f(bx + bwid)},{_f(by + bhh)}))"
               f"\\fad(150,300)\\p1", _rrect(bwid, bhh, bhh / 2))
            if not slow:  # varnelė, kai juosta užsipildo
                ev(9, a + 0.5, e, f"\\an5\\pos({_f(x + pw / 2)},{_f(by - fs * 0.9)})\\fn{FONT_NAME}\\fs{round(fs * 1.1)}"
                   f"\\1c{acc}\\bord0\\shad0\\fscx20\\fscy20\\t(0,200,\\fscx100\\fscy100)\\fad(0,300)\\fn{MONO}", "✓")
        ev(8, t + 0.4, e, f"\\an5\\pos({_f(W / 2)},{_f(y + ph / 2)})\\fn{FONT_NAME}\\fs{round(fs * 0.8)}\\1c&H00FFFFFF&"
           f"\\bord3\\3c&H00101010&\\shad0\\fad(150,300)", "VS")
    elif kind == PROMPT_KIND:
        fs = round(ref * 0.042)
        cw = W * 0.88
        x, y = (W - cw) / 2, H * 0.14
        lines = _wrap(str(item.get("text") or ""), MONO, fs, cw - fs * 2)
        if len(lines) > 6:
            lines = lines[:6]
            lines[-1] = _short(lines[-1], max(4, len(lines[-1]) - 1)) + ("…" if not lines[-1].endswith("…") else "")
        lh = fs * 1.4
        ch = fs * 3.2 + len(lines) * lh + fs * 4.2
        mv = f"\\move({_f(x)},{_f(y + 50)},{_f(x)},{_f(y)},0,280)"
        ev(6, t, e, f"\\an7{mv}\\1c&H00241F1C&\\bord2\\3c{acc}\\shad6\\4c&H78000000&\\fad(200,300)\\p1",
           _rrect(cw, ch, fs * 0.9))
        ev(7, t, e, f"\\an7\\move({_f(x + fs)},{_f(y + 50 + fs)},{_f(x + fs)},{_f(y + fs)},0,280)\\fn{FONT_NAME}"
           f"\\fs{round(fs * 0.95)}\\1c{acc}\\bord0\\shad0\\fad(200,300)", "MANO PROMPTAS")
        reveal(7, t + 0.35, 1.4, x + fs, y + fs * 2.8, cw - fs * 2, lh, lines,
               f"\\fn{MONO}\\fs{fs}\\1c&H00E8E8E8&\\bord0\\shad0")
        word = _ass_escape(str(item.get("value") or "PROMPT").upper())
        cta = f"Parašyk „{word}“ – atsiųsiu"
        pw = video_editor.text_width(FONT_NAME, round(fs * 0.95), cta) + fs * 2
        px, py = W / 2 - pw / 2, y + ch - fs * 3.2
        ev(8, t + 1.6, e, f"\\an7\\pos({_f(px)},{_f(py)})\\1c{acc}\\bord0\\shad0\\fscx80\\fscy80"
           f"\\t(0,220,\\fscx100\\fscy100)\\fad(150,300)\\p1", _rrect(pw, fs * 2.2, fs * 1.1))
        ev(9, t + 1.6, e, f"\\an5\\pos({_f(W / 2)},{_f(py + fs * 1.1)})\\fn{FONT_NAME}\\fs{round(fs * 0.95)}"
           f"\\1c{acc_txt}\\bord0\\shad0\\fad(150,300)", cta)
    return out


def checklist_events(cards, W, H, duration, accent_rgb):
    """Žingsnių sąrašas kampe: kiekvienas žingsnis įslysta savo metu ir lieka iki pabaigos; ankstesni –
    pažymimi varnele, kai prasideda kitas (paskutinis – po 1,5 s). cards – [(t, „1. tekstas“)]."""
    acc = _c(accent_rgb)
    acc_txt = "&H00101010&" if _light(accent_rgb) else "&H00FFFFFF&"
    ref = min(W, H * 0.75)
    fs = round(ref * 0.036)
    lh = fs * 1.9
    x, y = W * 0.05, H * 0.07
    cw = W * 0.6
    items = [(t, re.sub(r"^\s*\d+[.)]?\s*", "", txt).strip()) for t, txt in cards if t < duration - 0.5][:6]
    out = []
    if not items:
        return out
    end = duration
    ass_t = video_editor._ass_time
    t0 = items[0][0]
    bg_h = fs * 0.8 + len(items) * lh
    out.append(f"Dialogue: 5,{ass_t(t0)},{ass_t(end)},A,,0,0,0,,{{\\an7\\pos({_f(x)},{_f(y)})\\1c&H00241F1C&"
               f"\\alpha&H30&\\bord0\\shad3\\4c&H64000000&\\fad(200,300)\\clip({_f(x)},{_f(y)},{_f(x + cw)},"
               f"{_f(y + fs * 0.8 + lh)})"
               + "".join(f"\\t({_f((items[i][0] - t0) * 1000)},{_f((items[i][0] - t0) * 1000 + 250)},"
                         f"\\clip({_f(x)},{_f(y)},{_f(x + cw)},{_f(y + fs * 0.8 + (i + 1) * lh)}))"
                         for i in range(1, len(items)))
               + f"\\p1}}{_rrect(cw, bg_h, fs * 0.6)}")
    for i, (t, txt) in enumerate(items):
        yy = y + fs * 0.4 + i * lh
        done = items[i + 1][0] if i + 1 < len(items) else min(end, t + 1.5)
        label = _short(txt, 28)
        box = fs * 1.1
        bx, by = x + fs * 0.5, yy + (lh - box) / 2
        mv = lambda xx, yv: f"\\move({_f(xx - 25)},{_f(yv)},{_f(xx)},{_f(yv)},0,220)"  # noqa: E731
        out.append(f"Dialogue: 6,{ass_t(t)},{ass_t(end)},A,,0,0,0,,{{\\an7{mv(bx, by)}\\1a&HFF&\\3c&H00FFFFFF&"
                   f"\\bord2\\shad0\\fad(150,300)\\p1}}{_rrect(box, box, box * 0.25)}")
        out.append(f"Dialogue: 7,{ass_t(done)},{ass_t(end)},A,,0,0,0,,{{\\an7\\pos({_f(bx)},{_f(by)})\\1c{acc}\\bord0"
                   f"\\shad0\\fscx30\\fscy30\\t(0,180,\\fscx100\\fscy100)\\p1}}{_rrect(box, box, box * 0.25)}")
        out.append(f"Dialogue: 8,{ass_t(done)},{ass_t(end)},A,,0,0,0,,{{\\an5\\pos({_f(bx + box / 2)},"
                   f"{_f(by + box / 2)})\\fn{MONO}\\fs{round(fs * 0.9)}\\1c{acc_txt}\\bord0\\shad0}}✓")
        out.append(f"Dialogue: 7,{ass_t(t)},{ass_t(end)},A,,0,0,0,,{{\\an4{mv(bx + box + fs * 0.6, yy + lh / 2)}"
                   f"\\fn{SEMI}\\fs{fs}\\1c&H00FFFFFF&\\bord0\\shad0\\fad(150,300)}}{_ass_escape(label)}")
    return out


# ======================= telefono / kompiuterio rėmelis ekrano įrašui =======================
def device_panel(pw, ph, tall_screen, out_path):
    """Pusės ekrano plokštė: tamsus fonas + telefonas (stačias įrašas) arba kompiuteris (gulsčias), ekranas –
    permatomas (po juo dedamas ekrano įrašas). Grąžina (x, y, w, h) – ekrano vieta plokštėje."""
    from PIL import Image, ImageDraw
    img = Image.new("RGBA", (pw, ph), (0, 0, 0, 255))
    d = ImageDraw.Draw(img)
    for yy in range(ph):  # švelnus gradientas
        k = yy / max(1, ph - 1)
        d.line((0, yy, pw, yy), fill=(int(22 + 18 * k), int(24 + 14 * k), int(34 + 20 * k), 255))
    even = lambda v: int(v) // 2 * 2  # noqa: E731
    if tall_screen:
        sh = even(ph * 0.84)
        sw = even(sh * 9 / 16)
        if sw > pw * 0.8:
            sw = even(pw * 0.8)
            sh = even(sw * 16 / 9)
        sx, sy = (pw - sw) // 2, (ph - sh) // 2
        b = max(6, round(sw * 0.04))
        d.rounded_rectangle((sx - b, sy - b, sx + sw + b, sy + sh + b), round(sw * 0.13), fill=(14, 14, 18, 255),
                            outline=(130, 130, 140, 255), width=max(2, b // 4))
        cut = (sx, sy, sx + sw - 1, sy + sh - 1)
        mask_r = round(sw * 0.09)
    else:
        sw = even(pw * 0.84)
        sh = even(sw * 9 / 16)
        if sh > ph * 0.7:
            sh = even(ph * 0.7)
            sw = even(sh * 16 / 9)
        sx, sy = (pw - sw) // 2, even((ph - sh) / 2 - ph * 0.05)
        b = max(6, round(sw * 0.025))
        d.rounded_rectangle((sx - b, sy - b, sx + sw + b, sy + sh + b), b, fill=(14, 14, 18, 255),
                            outline=(130, 130, 140, 255), width=2)
        base_y = sy + sh + b
        d.polygon([(sx - b * 4, base_y + b * 2), (sx + sw + b * 4, base_y + b * 2), (sx + sw + b, base_y),
                   (sx - b, base_y)], fill=(150, 150, 160, 255))
        cut = (sx, sy, sx + sw - 1, sy + sh - 1)
        mask_r = 2
    hole = Image.new("L", (pw, ph), 0)
    ImageDraw.Draw(hole).rounded_rectangle(cut, mask_r, fill=255)
    a = img.getchannel("A").point(lambda v: v)
    a.paste(0, mask=hole)
    img.putalpha(a)
    img.save(out_path)
    return sx, sy, sw, sh
