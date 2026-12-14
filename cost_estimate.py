"""💶 Išankstinė kainos prognozė: kiek kainuos operacija prieš ją paleidžiant.

Naudotojui rodoma TIK plano vienetais (kalbos atpažinimo minutės, analizės, AI kadrai) – ne vidinė kainodara.
Vidinė API kaina (doleriais) – tik administratoriui (OPERATING_COSTS.md kainos, tikrinta 2026-12-14).
Kai tiksliai nustatyti neįmanoma (pvz. kiek tylos bus iškirpta), pateikiamas intervalas [mažiausia, didžiausia].

Sluoksnis 1: grynas skaičiavimas, be failų ir be žiniatinklio karkaso.
"""
import math

# Vidinės API kainos ($). Šaltinis – OPERATING_COSTS.md (OpenAI modelių puslapiai, tikrinta 2026-12-14).
RATES = {
    "whisper_min": 0.006,                 # $ / min. (whisper-1)
    "llm_in": 0.40 / 1e6,                 # $ / žetonas (gpt-4.1-mini įvestis)
    "llm_out": 1.60 / 1e6,                # $ / žetonas (išvestis)
}
WORDS_PER_MIN = 150                       # vidutinis kalbos tempas (žetonų įvertinimui)
TOKENS_PER_WORD = 2.0                     # su laiko žymomis


def _range(lo, hi, nd=2):
    return [round(lo, nd), round(hi, nd)]


def _llm_usd(minutes, out_tokens=800, extra_in=1500):
    tin = minutes * WORDS_PER_MIN * TOKENS_PER_WORD + extra_in
    return tin * RATES["llm_in"] + out_tokens * RATES["llm_out"]


def estimate(op, duration_s, ctx=None):
    """Operacijos prognozė.
    op: render | longform | viewer_scan | viewer_deep | autofix
    ctx: {"ai": bool (Premium + raktas), "prepared": bool, "subtitles": bool, "minutes_left": float|None,
          "analyses_left": int|None, "silence": bool (bus šalinama tyla), "project_spent": float, "budget": float|None}
    """
    c = dict(ctx or {})
    dmin = max(0.0, float(duration_s or 0) / 60)
    services, minutes, analyses, usd, notes, cheaper = [], [0.0, 0.0], 0, [0.0, 0.0], [], None
    if op in ("render", "autofix"):
        need_asr = c.get("ai") and c.get("subtitles", True) and not c.get("prepared")
        services.append("Video kūrimas serveryje (be papildomo mokesčio)")
        if need_asr:
            lo = dmin * (0.6 if c.get("silence") else 1.0)  # tyla iškerpama prieš atpažinimą – gali būti mažiau
            minutes = _range(lo, dmin)
            usd = _range(lo * RATES["whisper_min"] + _llm_usd(lo, 300, 600), dmin * RATES["whisper_min"]
                         + _llm_usd(dmin, 600, 1200), 4)
            services.insert(0, "Kalbos atpažinimas (titrai)")
            cheaper = "Įrašykite titrų tekstą ranka (Titrai → tekstas) – kalbos atpažinimo minutės nebus naudojamos."
        elif c.get("prepared"):
            notes.append("Kalba jau atpažinta – minutės nebus naudojamos dar kartą.")
        if op == "autofix":
            notes.append("Automatinis taisymas video perkuria iki 2 kartų – tai tik serverio laikas.")
    elif op == "longform":
        if c.get("ai"):
            minutes = _range(dmin, dmin)
            usd = _range(dmin * RATES["whisper_min"] + _llm_usd(dmin, 600),
                         dmin * RATES["whisper_min"] + _llm_usd(dmin, 1500) + 6 * 0.75 * RATES["whisper_min"], 4)
            services += ["Kalbos atpažinimas visam įrašui", "DI atkarpų parinkimas ir konteksto patikra"]
            cheaper = "Pauzių režimas – nemokamas (atkarpos pagal pauzes, be kalbos atpažinimo)."
        else:
            services.append("Atkarpos pagal pauzes (nemokamai)")
    elif op == "viewer_scan":
        services.append("Kadrų analizė serveryje (nemokamai)")
    elif op == "viewer_deep":
        analyses = 1
        usd = _range(_llm_usd(dmin, 400), _llm_usd(dmin, 900), 4)
        services.append("DI žiūrovas – gilesnė analizė")
        cheaper = "Vietinė DI žiūrovo analizė – nemokama (be kalbos modelio)."
    else:
        raise ValueError("Nežinoma operacija")
    out = {"op": op, "duration": round(float(duration_s or 0), 1), "services": services,
           "minutes": [round(math.ceil(minutes[0] * 10) / 10, 1), round(math.ceil(minutes[1] * 10) / 10, 1)],
           "analyses": analyses, "notes": notes, "cheaper": cheaper, "api_usd": usd}
    left = c.get("minutes_left")
    if left is not None:
        out["minutes_left_after"] = [round(max(0.0, left - out["minutes"][1]), 1),
                                     round(max(0.0, left - out["minutes"][0]), 1)]
        out["enough"] = left >= out["minutes"][1]
    if analyses and c.get("analyses_left") is not None:
        out["analyses_left_after"] = max(0, int(c["analyses_left"]) - analyses)
        out["enough"] = out.get("enough", True) and c["analyses_left"] >= analyses
    out["project_spent"] = round(float(c.get("project_spent") or 0), 1)
    budget = c.get("budget")
    if budget is not None:
        spent = float(c.get("project_spent") or 0)
        out["budget"] = {"max": budget, "spent": round(spent, 1), "after": round(spent + out["minutes"][1], 1),
                         "over": spent + out["minutes"][1] > budget + 1e-6}
    out["free"] = out["minutes"][1] == 0 and not analyses
    return out


def for_user(est):
    """Naudotojui – be vidinės API kainos."""
    return {k: v for k, v in est.items() if k != "api_usd"}
