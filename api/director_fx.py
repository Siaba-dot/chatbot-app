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


def state(settings):
    s = settings or {}
    return {"timeline_effects": [{k: it.get(k) for k in ("id", "kind", "t", "text") if it.get(k) is not None}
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
           "(use subtitle times to hit the right word). text – the word/short text for word3d, maskword, card3d. "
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


def apply(name, a, settings):
    """Vienas įrankis -> (nustatymų pakeitimas, rezultatas AI'ui). Pakeitimą įrašo serveris."""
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
        tip = "; the studio will find the object to point at" if kind in TARGET_KINDS and "x" not in it else ""
        return {"fx_items": items + [it]}, f"ok, effect id {it['id']} at {it['t']} s{tip}"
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
        return f"✨ efektas {_title(a.get('kind'))}{word} ties {a.get('t')} s"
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
