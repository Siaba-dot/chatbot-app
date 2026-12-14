"""👁 Žiūrovo režimas: radiniai -> problemos naudotojui (paaiškinimas, laikas, platforma, sprendimas, pataisymas).

Kiekviena problema: {"id", "kind", "level": red|yellow, "platforms": [...], "t0", "t1", "title", "detail",
"suggestion", "box", "fix"}. „fix“ – tikras veiksmas: {"settings": {...}} (nustatymų pakeitimas, po jo video
perkuriamas), {"tool": "..."} (atidaryti įrankį) arba None (tik patarimas – automatiškai pataisyti nesaugu).
"creative": True – keičia naudotojo kūrybinį sprendimą (stilių, apkarpymą), todėl taikoma tik patvirtinus
„Prieš / Po“ lange.

Sluoksnis 1: naudoja viewer_zones, viewer_scan. Be žiniatinklio karkasų.
"""
import math

import viewer_zones as vz
from style import HOOK_POSITIONS
from viewer_scan import fmt_t

TITLE = {p: v["title"] for p, v in vz.PLATFORMS.items()}


def _pl(platforms):
    if set(platforms) >= set(vz.PLATFORM_KEYS) or platforms == ["all"]:
        return "visose platformose"
    return ", ".join(TITLE[p] for p in platforms)


def _issue(id_, kind, level, platforms, t0, t1, title, detail, suggestion, box=None, fix=None, creative=False):
    return {"id": id_, "kind": kind, "level": level, "platforms": list(platforms), "t0": round(t0, 2),
            "t1": round(t1, 2), "title": title, "detail": detail, "suggestion": suggestion, "box": box,
            "fix": fix, "creative": creative}


def _group_platforms(merged):
    """Tas pats radinys keliose platformose tuo pačiu metu -> viena problema su platformų sąrašu."""
    out = {}
    for m in merged:
        key = (m["kind"], m["level"], round(m["t0"]), round(m["t1"]))
        g = out.setdefault(key, dict(m, platforms=[]))
        g["platforms"] += list(vz.PLATFORM_KEYS) if m["platform"] == "all" else [m["platform"]]
    return list(out.values())


def _hook_pos_fix(s):
    for name in sorted(HOOK_POSITIONS, key=lambda n: abs(HOOK_POSITIONS[n] - 0.2)):
        box = vz.hook_box(dict(s, hook_pos=name))
        if all(vz.conflict(box, p)[0] is None for p in vz.PLATFORM_KEYS):
            return name
    return "Žemiau"


def from_frames(merged, s):
    """Kadrų analizės intervalai -> problemos."""
    out = []
    best = vz.best_subs_pos(s=s)
    for k, m in enumerate(sorted(_group_platforms(merged), key=lambda m: m["t0"])):
        when, pl = fmt_t(m["t0"]), _pl(m["platforms"])
        kind, lvl = m["kind"], m["level"]
        sure = "uždengia" if lvl == "red" else "gali uždengti"
        if kind == "subs_ui":
            fix = {"settings": {"subs_pos": best}} if best != s.get("subs_pos") else {"settings": {"subs_size": 85}}
            out.append(_issue(f"f{k}", kind, lvl, m["platforms"], m["t0"], m["t1"], "Titrai po programėlės sąsaja",
                              f"{when} – {m['zone'].lower()} {sure} titrus ({pl}).",
                              "Pakelkite titrus aukščiau." if "subs_pos" in fix["settings"] else "Sumažinkite titrus.",
                              m["box"], fix))
        elif kind == "text_ui":
            out.append(_issue(f"f{k}", kind, lvl, m["platforms"], m["t0"], m["t1"], "Tekstas vaizde po sąsaja",
                              f"{when} – {m['zone'].lower()} {sure} vaizde esantį tekstą ({pl}).",
                              "Tekstą filmuokite ar dėkite arčiau centro.", m["box"]))
        elif kind == "face_ui":
            out.append(_issue(f"f{k}", kind, lvl, m["platforms"], m["t0"], m["t1"], "Veidą dengia sąsaja",
                              f"{when} – {m['zone'].lower()} {sure} veidą ({pl}).",
                              "Filmuokite taip, kad veidas būtų viršutiniame ekrano trečdalyje ar centre.",
                              m["box"], {"settings": {"fit": "blur"}} if s.get("fit", "fill") == "fill" else None,
                              creative=True))
        elif kind == "face_edge":
            out.append(_issue(f"f{k}", kind, "yellow", m["platforms"], m["t0"], m["t1"], "Veidas prie kadro krašto",
                              f"{when} – veidas nukirstas kadro krašto.",
                              "Rodykite visą kadrą su sulietu fonu arba filmuokite toliau.", m["box"],
                              {"settings": {"fit": "blur"}} if s.get("fit", "fill") == "fill" else None,
                              creative=True))
        elif kind == "text_edge":
            out.append(_issue(f"f{k}", kind, "red", m["platforms"], m["t0"], m["t1"], "Tekstas už ekrano ribų",
                              f"{when} – tekstas siekia ekrano kraštą, dalis nesimato.",
                              "Rodykite visą kadrą su sulietu fonu.", m["box"],
                              {"settings": {"fit": "blur"}} if s.get("fit", "fill") == "fill" else None,
                              creative=True))
        elif kind == "text_small":
            out.append(_issue(f"f{k}", kind, "yellow", m["platforms"], m["t0"], m["t1"], "Per smulkus tekstas",
                              f"{when} – tekstas telefone bus sunkiai įskaitomas.",
                              "Padidinkite tekstą ar titrus.", m["box"],
                              {"settings": {"subs_size": 120}} if float(s.get("subs_size") or 100) < 120 else None))
        elif kind == "contrast":
            v = m.get("value")
            out.append(_issue(f"f{k}", kind, lvl, m["platforms"], m["t0"], m["t1"], "Titrai susilieja su fonu",
                              f"{when}–{fmt_t(m['t1'])} – kontrastas {str(v).replace('.', ',')}:1 (reikia ≥ 3:1).",
                              "Titrams naudokite stilių su fono dėžute.", m["box"], {"settings": {"look": "box"}},
                              creative=True))
    return out


def from_settings(s, duration, has_logo=False, words=()):
    """Taisyklės pagal nustatymus (tiksli studijos elementų vieta ir trukmė)."""
    out = []
    hook = str(s.get("hook") or "").strip()
    if hook:
        box = vz.hook_box(s)
        bad = [(p, vz.conflict(box, p)) for p in vz.PLATFORM_KEYS]
        bad = [(p, c) for p, c in bad if c[0]]
        if bad:
            lvl = "red" if any(c[0] == "red" for _, c in bad) else "yellow"
            out.append(_issue("hook_zone", "hook_ui", lvl, [p for p, _ in bad], 0, float(s.get("hook_duration") or 3),
                              "Kabliukas matomas ne visas", f"00:00 – {bad[0][1][1].lower()} dengia kabliuką "
                              f"({_pl([p for p, _ in bad])}).", "Perkelkite kabliuką žemiau.",
                              {k: box[k] for k in ("x", "y", "w", "h")}, {"settings": {"hook_pos": _hook_pos_fix(s)}}))
        need = vz.read_time(hook)
        have = float(s.get("hook_duration") or 3)
        if have + 0.05 < need:
            out.append(_issue("hook_time", "read_time", "yellow", vz.PLATFORM_KEYS, 0, have,
                              "Kabliukas per trumpai", f"00:00 – {len(hook.split())} žodž. rodomi {have:.1f} s, "
                              f"perskaityti reikia ~{need:.1f} s.".replace(".", ","), "Rodykite kabliuką ilgiau.",
                              fix={"settings": {"hook_duration": float(min(6, math.ceil(need)))}}))
        if box["font"] < vz.MIN_TEXT_H:
            out.append(_issue("hook_small", "text_small", "yellow", vz.PLATFORM_KEYS, 0, have, "Kabliukas per smulkus",
                              "Telefone kabliuko tekstas bus sunkiai įskaitomas.", "Padidinkite tekstą.",
                              fix={"settings": {"text_size": 120}}))
    else:
        out.append(_issue("hook_none", "hook_missing", "yellow", vz.PLATFORM_KEYS, 0, min(3, duration),
                          "Nėra pradinio kabliuko", "00:00–00:03 – ekrane nėra teksto, kuris paaiškintų temą.",
                          "Pridėkite trumpą kabliuką pirmoms sekundėms.", fix={"tool": "texts"}))
    cta = str(s.get("cta") or "").strip()
    t_cta = max(0.0, duration - 2.5)
    if cta:
        box = vz.cta_box(s)
        bad = [p for p in vz.PLATFORM_KEYS if vz.conflict(box, p)[0]]
        if bad:
            out.append(_issue("cta_zone", "cta_ui", "yellow", bad, t_cta, duration, "Kvietimą veikti gali uždengti sąsaja",
                              f"{fmt_t(t_cta)} – {_pl(bad)}.", "Sutrumpinkite kvietimą.", box))
        if vz.read_time(cta) > 2.5 + 0.05:
            out.append(_issue("cta_time", "read_time", "yellow", vz.PLATFORM_KEYS, t_cta, duration,
                              "Kvietimas per ilgas", f"{fmt_t(t_cta)} – {len(cta.split())} žodž. per 2,5 s "
                              "neperskaitomi.", "Sutrumpinkite iki 4–5 žodžių.", fix={"tool": "texts"}))
    else:
        out.append(_issue("cta_none", "cta_missing", "yellow", vz.PLATFORM_KEYS, t_cta, duration,
                          "Nėra kvietimo veikti", f"{fmt_t(t_cta)} – pabaigoje nėra CTA.",
                          "Pvz. „Sekite daugiau“ ar „Parašykite komentarą“.", fix={"tool": "texts"}))
    if has_logo:
        box = vz.logo_box()
        bad = [(p, vz.conflict(box, p, 0.15)) for p in vz.PLATFORM_KEYS]
        bad = [(p, c) for p, c in bad if c[0]]
        if bad:
            out.append(_issue("logo_zone", "logo_ui", "red" if any(c[0] == "red" for _, c in bad) else "yellow",
                              [p for p, _ in bad], 0, duration, "Logotipą gali uždengti sąsaja",
                              f"Logotipas viršuje dešinėje – {_pl([p for p, _ in bad])}.",
                              "Logotipą dėkite apačioje kairėje virš aprašymo arba sumažinkite.", box))
    if s.get("subtitles", True) and words:
        out += _subs_rules(s, words)
    return out


def _subs_rules(s, words):
    out = []
    box = vz.subtitle_box(s)
    if box["font"] < vz.MIN_TEXT_H:
        out.append(_issue("subs_small", "text_small", "yellow", vz.PLATFORM_KEYS, words[0][1], words[-1][2],
                          "Titrai per smulkūs", "Telefone titrai bus sunkiai įskaitomi.", "Padidinkite titrus.",
                          {k: box[k] for k in ("x", "y", "w", "h")}, {"settings": {"subs_size": 120}}))
    speed = float(s.get("speed") or 1.0)
    fast = [(a / speed, b / speed) for w, a, b in words if (b - a) / speed < 0.12]
    if len(fast) >= max(4, len(words) // 6):
        a, b = fast[0][0], fast[-1][1]
        out.append(_issue("subs_fast", "read_time", "yellow", vz.PLATFORM_KEYS, a, b, "Titrai keičiasi per greitai",
                          f"{fmt_t(a)} – dalis žodžių rodoma trumpiau nei 0,12 s.",
                          "Sulėtinkite video arba rinkitės stilių, kuris rodo visą frazę.",
                          fix={"settings": {"speed": 1.0}} if speed > 1.05 else None))
    best = vz.best_subs_pos(s=s)
    bad = [p for p in vz.PLATFORM_KEYS if vz.conflict(box, p)[0]]
    if bad and best != s.get("subs_pos"):
        lvl = "red" if any(vz.conflict(box, p)[0] == "red" for p in bad) else "yellow"
        out.append(_issue("subs_zone", "subs_ui", lvl, bad, words[0][1] / speed, words[-1][2] / speed,
                          "Titrai patenka į sąsajos zoną", f"{fmt_t(words[0][1] / speed)} – {_pl(bad)}.",
                          "Pakelkite titrus.", {k: box[k] for k in ("x", "y", "w", "h")},
                          {"settings": {"subs_pos": best}}))
    return out


def build(merged, s, duration, has_logo=False, words=()):
    """Visos problemos: kadrų ir nustatymų. Pasikartojantys (tas pats pataisymas) – viena eilute."""
    items = from_settings(s, duration, has_logo, words) + from_frames(merged, s)
    seen, out = set(), []
    for it in items:
        key = (it["kind"], tuple(sorted(it["platforms"])), str(it["fix"]), round(it["t0"] / 3))
        if key in seen:
            continue
        seen.add(key)
        out.append(it)
    order = {"red": 0, "yellow": 1}
    return sorted(out, key=lambda i: (order[i["level"]], i["t0"]))[:80]


def summary(issues):
    """Platformų santrauka: kiek raudonų / geltonų problemų."""
    out = {}
    for p in vz.PLATFORM_KEYS:
        mine = [i for i in issues if p in i["platforms"]]
        out[p] = {"red": sum(1 for i in mine if i["level"] == "red"),
                  "yellow": sum(1 for i in mine if i["level"] == "yellow")}
    return out


def merge_fixes(issues):
    """„Pataisyti viską“: visų pataisymų nustatymai vienu pakeitimu (vėlesnis tos pačios reikšmės – nugali)."""
    patch, creative = {}, False
    for i in issues:
        if i.get("fix") and i["fix"].get("settings"):
            patch.update(i["fix"]["settings"])
            creative = creative or i.get("creative", False)
    return patch, creative


def per_platform_settings(s):
    """Atskiros versijos: kiekvienai platformai – geriausia titrų ir kabliuko vieta tik pagal jos sąsają."""
    out = {}
    for p in vz.PLATFORM_KEYS:
        patch = {"subs_pos": vz.best_subs_pos([p], s)}
        if str(s.get("hook") or "").strip():
            box = vz.hook_box(s)
            if vz.conflict(box, p)[0]:
                patch["hook_pos"] = next((n for n in HOOK_POSITIONS
                                          if vz.conflict(vz.hook_box(dict(s, hook_pos=n)), p)[0] is None), "Žemiau")
        out[p] = patch
    return out
