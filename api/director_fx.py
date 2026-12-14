"""💬 AI režisieriaus efektų įrankiai: efektai laiko juostoje (3D akcentai, ekranai), grafika ir animacijos.

Atskiras modulis (server.py jau didelis). Čia tik įrankių aprašai AI'ui ir nustatymų pakeitimai – juos įrašo
serveris per įprastą /settings (ten pat tikrinamos vertės), todėl serverio funkcijų čia neimportuojame.
"""
import uuid

import accents
import aitheme
import engine
import fxpack
import officefx
import screenfx

# efektai, kuriuos AI gali įdėti konkrečioje vietoje (ataskaitai „į Excel ir Word“ reikia duomenų – ji tik rankiniu būdu)
FX_KINDS = tuple(k for k in fxpack.TIMELINE_KINDS if k != officefx.KIND)
TEXT_KINDS = ("word3d", "maskword", "card3d")       # šiems reikia žodžio ar trumpo teksto
TARGET_KINDS = ("arrow3d", "ring3d", "card3d")      # rodo į detalę – be x/y vietą randa pati studija
GFX_KINDS = tuple(fxpack.KINDS) + tuple(aitheme.KINDS)
ANIMS = {"stickers": "lipdukai", "marks": "ranka piešti žymėjimai", "cards": "iššokančios kortelės",
         "phone": "nuotraukos skrenda į telefoną", "fx": "efektų mozaika", "intro": "įžanga", "outro": "pabaiga",
         "checklist": "kontrolinis sąrašas", "logos": "logotipai"}
MAX_ITEMS = 12                                      # tiek pat, kiek leidžia engine.settings_with_defaults
NAMES = ("add_effect", "remove_effect", "set_graphics", "set_animations")


def _title(k):
    return (accents.KINDS.get(k) or screenfx.KINDS.get(k) or fxpack.KINDS.get(k) or aitheme.KINDS.get(k) or k)


def options():
    """Katalogas AI'ui: koks efektas ką daro (pavadinimai lietuviškai – jais AI ir atsakys vartotojui)."""
    return {"timeline_effects": {k: _title(k) for k in FX_KINDS},
            "graphics": {k: _title(k) for k in GFX_KINDS}, "animations": ANIMS}


def video_end(proj):
    """Paskutinės peržiūros (ar galutinio video) vaizdo trukmė, s – galutiniu laiku (po pauzių, greičio, trumpinimo).
    None – video dar nekurtas. Tai tik užuomina AI'ui: tikrai patikrinama kuriant video (fxpack.fit_plan)."""
    for key in ("preview", "final"):
        o = ((proj or {}).get("outputs") or {}).get(key) or {}
        end = (o.get("fx") or {}).get("video_end") or o.get("duration")
        if end:
            return float(end)
    return None


def state(settings, proj=None):
    s = settings or {}
    end = video_end(proj)
    return {"video_seconds": round(end, 1) if end else None,
            "time_note": "effect t and subtitle times are seconds of the final (preview) video",
            "timeline_effects": [{k: it.get(k) for k in ("id", "kind", "t", "text") if it.get(k) is not None}
                                 for it in s.get("fx_items") or []],
            "graphics": list(s.get("gfx_kinds") or []), "animations": dict(s.get("anims") or {}),
            "bubbles": bool(s.get("bubbles")), "punch": bool(s.get("punch"))}


def tools():
    st, num = {"type": "string"}, {"type": "number"}
    fn = lambda name, d, req, **p: {"type": "function", "function": {
        "name": name, "description": d, "parameters": {"type": "object", "properties": p, "required": req}}}
    return [
        fn("add_effect", "Add ONE effect on top of the video at a given second (works on the user's own footage "
           "too – the original video is kept). kind – from OPTIONS.timeline_effects. t – second in the video "
           "(use subtitle times to hit the right word; the whole effect must end before PROJECT.fx.video_seconds). "
           "The effect is only PLANNED here – it is rendered when the preview is built, so never tell the user it "
           "is already visible or applied. text – the word/short text for word3d, maskword, card3d. "
           "x, y – optional point 0..1 the arrow/ring/card points at; omit and the studio finds the object itself.",
           ["kind", "t"], kind={"type": "string", "enum": list(FX_KINDS)}, t=num, text=st, x=num, y=num,
           size=num, color={"type": "string", "description": "#RRGGBB"}),
        fn("remove_effect", "Remove timeline effects: by id, or all of one kind (kind), or all (all=true).", [],
           id=st, kind=st, all={"type": "boolean"}),
        fn("set_graphics", "Turn on/off automatic graphics placed by the studio where they fit "
           "(OPTIONS.graphics).", [], add={"type": "array", "items": st}, remove={"type": "array", "items": st}),
        fn("set_animations", "Turn on/off automatic animations (OPTIONS.animations), speech bubbles (bubbles) "
           "and zoom punches on key words (punch).", [], on={"type": "array", "items": st},
           off={"type": "array", "items": st}, bubbles={"type": "boolean"}, punch={"type": "boolean"}),
    ]


def apply(name, a, settings, end=None):
    """Vienas įrankis -> (nustatymų pakeitimas, rezultatas AI'ui). Pakeitimą įrašo serveris.
    end – dabartinė video trukmė (s, galutiniu laiku), jei žinoma: efektas turi tilpti iki pabaigos."""
    s = settings or {}
    if name == "add_effect":
        kind = a.get("kind")
        if kind not in FX_KINDS:
            return None, "error: unknown effect kind – use OPTIONS.timeline_effects"
        items = list(s.get("fx_items") or [])
        if len(items) >= MAX_ITEMS:
            return None, f"error: at most {MAX_ITEMS} effects – remove one first"
        try:
            it = {"id": uuid.uuid4().hex[:8], "kind": kind, "t": max(0.0, float(a.get("t") or 0))}
        except (TypeError, ValueError):
            return None, "error: t must be a number of seconds"
        if kind in TEXT_KINDS and not str(a.get("text") or "").strip():
            return None, "error: this effect needs text (the word to show)"
        it.update({k: a[k] for k in ("text", "x", "y", "size", "color") if a.get(k) not in (None, "")})
        try:
            it = engine.clean_fx_item(it, len(items))
        except (TypeError, ValueError):
            return None, "error: bad effect parameters"
        L = fxpack.item_len(it)
        if end and it["t"] + L > end + 0.05:  # efektui neužteks kadrų – AI turi pasirinkti kitą vietą
            return None, (f"error: the video is only {end:.1f} s long after all edits and this effect lasts "
                          f"{L:.1f} s – choose t <= {max(0.0, end - L):.1f}")
        tip = "; the studio will find the object to point at" if kind in TARGET_KINDS and "x" not in it else ""
        return {"fx_items": items + [it]}, (f"ok, effect id {it['id']} planned at {it['t']} s{tip} – it will be "
                                            "rendered with the next preview (not applied yet)")
    if name == "remove_effect":
        items = list(s.get("fx_items") or [])
        keep = [] if a.get("all") else [it for it in items if it.get("id") != a.get("id")
                                        and (not a.get("kind") or it.get("kind") != a.get("kind"))]
        if len(keep) == len(items):
            return None, "error: no such effect"
        return {"fx_items": keep}, f"ok, removed {len(items) - len(keep)}"
    if name == "set_graphics":
        bad = [k for k in (a.get("add") or []) if k not in GFX_KINDS]
        g = [k for k in s.get("gfx_kinds") or [] if k not in (a.get("remove") or [])]
        g += [k for k in (a.get("add") or []) if k in GFX_KINDS and k not in g]
        return {"gfx_kinds": g}, "ok" + (f"; unknown graphics ignored: {bad}" if bad else "")
    if name == "set_animations":
        an = dict(s.get("anims") or {})
        an.update({k: True for k in a.get("on") or [] if k in ANIMS})
        an.update({k: False for k in a.get("off") or [] if k in ANIMS})
        patch = {"anims": an}
        patch.update({k: bool(a[k]) for k in ("bubbles", "punch") if a.get(k) is not None})
        return patch, "ok"
    return None, None


def describe(name, a):
    """Žmogui suprantamas atlikto veiksmo aprašymas (rodomas po AI režisieriaus atsakymu)."""
    if name == "add_effect":
        word = f" „{a['text']}“" if a.get("text") else ""
        return f"✨ efektas {_title(a.get('kind'))}{word} suplanuotas ties {a.get('t')} s"
    if name == "remove_effect":
        return "✕ efektas pašalintas" if not a.get("all") else "✕ visi efektai pašalinti"
    if name == "set_graphics":
        parts = [("+ " if k in (a.get("add") or []) else "− ") + _title(k)
                 for k in (a.get("add") or []) + (a.get("remove") or [])]
        return "🖼 grafika: " + ", ".join(parts) if parts else ""
    if name == "set_animations":
        parts = [("+ " if k in (a.get("on") or []) else "− ") + ANIMS.get(k, k)
                 for k in (a.get("on") or []) + (a.get("off") or [])]
        parts += [{"bubbles": "debesėliai", "punch": "priartėjimai"}[k] + (" įjungti" if a[k] else " išjungti")
                  for k in ("bubbles", "punch") if a.get(k) is not None]
        return "🎆 animacijos: " + ", ".join(parts) if parts else ""
    return ""


# ---------- ar efektai tikrai pritaikyti: pranešama tik po realaus video sukūrimo ----------
PENDING_NOTE = "Efektai bus pritaikyti kuriant peržiūrą – kai ji bus paruošta, čia parašysiu, kas pavyko."


def pending(actions):
    """Žymė režisieriaus žinutei: joje suplanuoti efektai dar nesukurti (patvirtinama po peržiūros)."""
    return {"fx_pending": True} if "add_effect" in (actions or ()) else {}


def reply_note(reply, actions):
    """AI atsakymas + priminimas, kad efektai dar tik suplanuoti (AI negali teigti, kad jie jau pritaikyti)."""
    return f"{reply}\n\n{PENDING_NOTE}" if pending(actions) else reply


def _fmt(t):
    return f"{float(t):.1f}".replace(".", ",")


def fx_message(fx):
    """Trumpas tekstas vartotojui apie perkeltus, praleistus ir nepavykusius efektus. None – viskas gerai."""
    fx = fx or {}
    lines = []
    for n in fx.get("notes") or []:
        if n.get("status") == "moved":
            lines.append(f"{_title(n['kind'])} ties {_fmt(n['t'])} s perkeltas į {_fmt(n['to'])} s – "
                         f"vaizdas baigiasi {_fmt(n['end'])} s.")
        else:
            lines.append(f"{_title(n['kind'])} ties {_fmt(n['t'])} s nepritaikytas: {n.get('reason', '')}.")
    for f in fx.get("failed") or []:
        lines.append(f"{_title(f['kind'])} ties {_fmt(f['t'])} s nepritaikytas: {f.get('reason', '')}.")
    return "⚠ " + " ".join(lines) if lines else None


def render_note(proj, fx):
    """Po video sukūrimo: jei režisierius buvo suplanavęs efektų – jo pokalbyje parašoma, kas iš tikrųjų pavyko.
    proj – keičiamas projektas (serveris kviečia `with _update(...)` bloke)."""
    hist = proj.get("director") or []
    last = next((m for m in reversed(hist) if m.get("role") == "assistant"), None)
    if not last or not last.get("fx_pending"):
        return
    last["fx_pending"] = False
    if fx is None:  # 3D efektų atkarpų nebuvo (tik grafikos sluoksniai) – jie piešiami kartu su video
        proj["director"] = (hist + [{"role": "assistant", "text": "✅ Peržiūra sukurta – efektai joje."}])[-40:]
        return
    done = int(fx.get("applied") or 0)
    msg = fx_message(fx)
    if msg:
        text = f"Peržiūra sukurta. Pritaikyta efektų: {done}. {msg}"
    elif done:
        text = f"✅ Peržiūra sukurta – efektai pritaikyti ({done})."
    else:
        text = "Peržiūra sukurta, bet 3D efektų joje nėra – patikrinkite jų laiką."
    proj["director"] = (hist + [{"role": "assistant", "text": text}])[-40:]
