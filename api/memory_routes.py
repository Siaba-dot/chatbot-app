"""🧠 Studijos atmintis per API: žodynas (išmokti titrų pataisymai), taisyklės AI režisieriui, „Mano stilius“.

Atmintis – kiekvieno naudotojo atskiras failas REELS_DATA_DIR/memory/<naudotojas>.json (tik savininkui).
Serveris kviečia: learn() – išsaugant pataisytus titrus, glossary() – ruošiant titrus, rules_prompt() – AI
režisieriaus nurodymuose, new_settings() – kuriant projektą. Klaida atmintyje niekada nestabdo pagrindinio darbo.
"""
import os
import re
import traceback

from fastapi import Depends, HTTPException
from pydantic import BaseModel

import accounts
import engine
import studio_memory
from api import features

# Stiliaus nustatymai, kuriuos galima įsiminti (be projekto turinio: kabliuko, teksto, medžiagos)
STYLE_KEYS = ("format", "template", "accent", "color", "effects", "transition", "fit", "look", "subs_pos",
              "subs_size", "hook_pos", "text_size", "handle", "cta", "subtitle_language", "key_words", "punch",
              "music", "music_volume", "ducking", "speed", "progress_bar", "all_formats", "anims")
STYLE_LABELS = {"template": "Šablonas", "look": "Titrų stilius", "accent": "Akcentas", "color": "Spalvos",
                "music": "Muzika", "transition": "Perėjimai", "subs_pos": "Titrų vieta", "handle": "Paskyra",
                "cta": "Kvietimas", "format": "Formatas", "effects": "Efektai"}


def path_for(username):
    return os.path.join(accounts.DATA_DIR, "memory", re.sub(r"[^\w.@-]", "_", username) + ".json")


def _on():
    return features.enabled("atmintis")


def learn(user, original, edited):
    """Titrų pataisymai -> žodynas. Grąžina naujai pradėtų taikyti pataisymų sąrašą."""
    if not _on() or not edited:
        return []
    try:
        with studio_memory.edit(path_for(user["username"])) as mem:
            return [g["wrong"] + " → " + g["right"] for g in studio_memory.learn(mem, original, edited)]
    except Exception:
        traceback.print_exc()
        return []


def glossary(user):
    if not _on():
        return None
    return studio_memory.load(path_for(user["username"]))["glossary"] or None


def rules_prompt(user):
    return studio_memory.rules_prompt(studio_memory.load(path_for(user["username"]))) if _on() else ""


def new_settings(user, settings):
    """Naujo projekto nustatymai su išsaugotu „Mano stiliumi“."""
    if not _on():
        return settings
    style = studio_memory.load(path_for(user["username"]))["style"]
    return studio_memory.with_style(settings, style, STYLE_KEYS) if style else settings


def _view(mem):
    return {"glossary": [dict(g, active=studio_memory.is_active(g)) for g in mem["glossary"]],
            "rules": mem["rules"], "style": mem["style"], "learn_after": studio_memory.LEARN_AFTER,
            "style_labels": STYLE_LABELS}


class TermBody(BaseModel):
    wrong: str
    right: str


class TermEdit(BaseModel):
    on: bool | None = None


class RuleBody(BaseModel):
    text: str
    source: str = "manual"


def register(app, current_user, load, pdir, save, public, max_upload, **_):
    def mem_path(user):
        features.require("atmintis")
        return path_for(user["username"])

    @app.get("/api/memory")
    def memory(user=Depends(current_user)):
        """Ką studija prisimena apie mane (tik savininkui)."""
        return _view(studio_memory.load(mem_path(user)))

    @app.post("/api/memory/terms")
    def memory_add_term(body: TermBody, user=Depends(current_user)):
        with studio_memory.edit(mem_path(user)) as mem:
            try:
                studio_memory.add_term(mem, body.wrong, body.right)
            except ValueError as e:
                raise HTTPException(400, str(e))
        return _view(mem)

    @app.put("/api/memory/terms/{tid}")
    def memory_edit_term(tid: str, body: TermEdit, user=Depends(current_user)):
        with studio_memory.edit(mem_path(user)) as mem:
            g = next((g for g in mem["glossary"] if g.get("id") == tid), None)
            if g is None:
                raise HTTPException(404, "Įrašas nerastas")
            g["on"] = body.on
        return _view(mem)

    @app.delete("/api/memory/terms/{tid}")
    def memory_delete_term(tid: str, user=Depends(current_user)):
        with studio_memory.edit(mem_path(user)) as mem:
            mem["glossary"] = [g for g in mem["glossary"] if g.get("id") != tid]
        return _view(mem)

    @app.post("/api/memory/rules")
    def memory_add_rule(body: RuleBody, user=Depends(current_user)):
        with studio_memory.edit(mem_path(user)) as mem:
            try:
                studio_memory.add_rule(mem, body.text, body.source)
            except ValueError as e:
                raise HTTPException(400, str(e))
        return _view(mem)

    @app.delete("/api/memory/rules/{rid}")
    def memory_delete_rule(rid: str, user=Depends(current_user)):
        with studio_memory.edit(mem_path(user)) as mem:
            mem["rules"] = [r for r in mem["rules"] if r.get("id") != rid]
        return _view(mem)

    @app.put("/api/projects/{pid}/memory/style")
    def memory_save_style(pid: str, user=Depends(current_user)):
        """Šio projekto stilius tampa „Mano stiliumi“ – juo prasidės kiti nauji projektai."""
        settings = engine.settings_with_defaults(load(user, pid)["settings"])
        with studio_memory.edit(mem_path(user)) as mem:
            mem["style"] = studio_memory.pick_style(settings, STYLE_KEYS)
        return _view(mem)

    @app.delete("/api/memory/style")
    def memory_forget_style(user=Depends(current_user)):
        with studio_memory.edit(mem_path(user)) as mem:
            mem["style"] = None
        return _view(mem)
