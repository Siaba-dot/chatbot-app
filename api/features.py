"""🎚 Naujų funkcijų jungikliai: kiekvieną galima išjungti atskirai, nekeičiant kodo.

Serveryje (deploy/.env ar aplinkoje):  REELS_FEATURES_OFF=atmintis,iskarpos,patikra,ziurovas,korekcija,kainos
Išjungta funkcija: jos adresai grąžina 404, naršyklė jos nerodo (/api/me → features), o studijos atmintis
nebetaikoma titrams ir AI režisieriui.
"""
import os

from fastapi import HTTPException

FEATURES = {
    "atmintis": "Studijos atmintis (žodynas, taisyklės, stilius)",
    "iskarpos": "Ilgas video → keli Reels",
    "patikra": "Patikra prieš publikuojant",
    "ziurovas": "Žiūrovo režimas ir DI žiūrovas",
    "korekcija": "Automatinė klaidų korekcija",
    "kainos": "Kainos prognozė ir išlaidų istorija",
}


def _off():
    return {x.strip().lower() for x in os.environ.get("REELS_FEATURES_OFF", "").split(",") if x.strip()}


def enabled(name):
    return name in FEATURES and name not in _off()


def require(name):
    if not enabled(name):
        raise HTTPException(404, "Ši funkcija išjungta")


def public():
    return {k: enabled(k) for k in FEATURES}
