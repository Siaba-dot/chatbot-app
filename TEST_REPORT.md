# Testavimo ataskaita

## 2026-12-14 (2): žiūrovo režimas, išgelbėjimas, kainos, konteksto patikra, korekcija

| Paleidimas | Rezultatas | Trukmė |
|---|---|---|
| šaka, tarpinis paleidimas (serveris baigtas, prieš naršyklės dalį) | 458 passed | 23 min. 50 s |
| `claude/ziurovo-rezimas`, visas rinkinys su galutiniu kodu | **459 passed**, 0 nepavykusių, 0 praleistų | 20 min. 29 s |
| `cd web && npm run build` | praeina | ~3,4 s |

Nauji testai (29): `test_viewer.py` (9), `test_rescue.py` (10), `test_autofix.py` (5), `test_context_check.py` (5).
Esamų testų nekeista ir nesusilpninta. `test_security.py` automatiškai surenka ir naujus `/api/*` adresus.

**Tikras video apdorojimas testuose:** sugeneruoti ffmpeg vaizdo įrašai su `drawtext` tekstu (kraštas, sąsajos zona,
šviesus fonas), nupieštu veidu (aptinkamas Haar), juoda pradžia ir tyla pabaigoje (korekcija apkarpo, matuoja iš
naujo: juoda < 0,3 s), 90 s Full HD (analizė < 60 s; matuota 6,9 s, ~130 MB).

**Naršyklė (Playwright, Chrome, tikras API + vite)** – `web/scripts/*_e2e.py`, 0 JS klaidų:
- Žiūrovo režimas 1920×1080, 1536×864, 1366×768, 1024×768, 390×844: peržiūra, palyginimas (≥ 1024), žiūrovo akimis,
  DI žiūrovas, „Prieš / Po“, srautas. Rasti ir pataisyti: telefono rėmas išlįsdavo už 390 px ekrano, „Prieš / Po“
  telefone netilpo, kortelių skirtukai lūždavo į 2 eil., keičiant rodinį dingdavo laikas.
- Serverio persikrovimas vykstant renderiui (kill -9): darbas pažymėtas „nutrūko“ (etapas „Analizė“, kas išsaugota),
  naršyklėje – kortelė, „Tęsti“ → video sukurtas.
- Ryšio dingimas (`context.set_offline`): „Nėra ryšio – saugoma įrenginyje“, pakeitimas `localStorage`; grįžus
  ryšiui – išsiųsta, „Išsaugota“, kopija išvalyta.
- Versijų istorija, išlaidų puslapis, konteksto patikra su „Praplėsti“ (0:09–0:22 → 0:04–0:33), automatinė korekcija
  (10 pastabų → 8, 1 ciklas, vienas kūrybinis pakeitimas paliktas patvirtinti).

**Kas nepatikrinta:**
- Tikras OpenAI (gilesnė DI analizė, DI konteksto pastaba) – tik su imitacija; mokami API nekviesti.
- Veidų aptikimas tikruose įrašuose (testuota su nupieštu veidu); profilio veidai Haar neaptinkami.
- Konteksto patikra tikrame lietuviškame webinare – testuota su paruoštu transkriptu (naršyklės patikroje taip pat).
- Tikros programėlių sąsajos skiriasi pagal įrenginį ir versiją – zonos apytikslės.
- Gamybinis serveris – nediegta.

---


Data: 2026-12-14. Aplinka: Linux konteineris (4 branduoliai), Python 3, ffmpeg, Chrome (Playwright).
Išorinės paslaugos (OpenAI) testuose **imituojamos** – tikros mokamos API nekviestos.

## 1. Bendras rezultatas

| Paleidimas | Rezultatas | Trukmė |
|---|---|---|
| `main` (bazinis, prieš pakeitimus) | **368 passed** | 13 min. 10 s |
| `claude/konkurenciniai-pranasumai` | **407 passed**, 0 nepavykusių, 0 praleistų | 14 min. 13 s |
| `cd web && npm run build` | praeina | ~2,4 s |

+39 testai: 28 nauji funkcijų testai ir 11 automatiškai surinktų saugumo atvejų naujiems adresams
(`test_security.py` surenka visus `/api/*` adresus: 119 → 130). Esamų testų nekeista, nepraleista, nesusilpninta.

## 2. Nauji testai

### Studijos atmintis – `tests/test_studio_memory.py` (12)
| Tipas | Ką tikrina |
|---|---|
| Vienetiniai | Taisymų atpažinimas (vardai, prekės ženklai – taip; perrašytas sakinys, didžioji raidė sakinio pradžioje – ne); mokymasis tik po 2 kartų; pritaikymas su laikais ir skyryba; atšauktas taisymas neišmoko priešingo; rankinis jungiklis ir ribos (200 žodžių, 20 taisyklių); Whisper užuomina ≤ 600 simb. tik iš aktyvių; sugadintas failas – tuščia atmintis |
| Našumas | Žodyno pritaikymas 20 000 žodžių transkripcijai < 1,5 s |
| Integraciniai / API | Savininkas mato ir keičia tik savo atmintį, kitas vartotojas – ne; validacija (400) |
| E2E serverio eiga | Pataisymas viename projekte → kitame projekte atpažinime (imituotas Whisper) žodis jau teisingas, Whisper gavo užuominą |
| Jungiklis | `REELS_FEATURES_OFF=atmintis` → adresai 404, atpažinimas be žodyno |
| Agentas | Įsiminta taisyklė patenka į AI režisieriaus sistemos tekstą |
| Stilius | „Mano stilius“ taikomas naujam projektui, pamiršus – nebetaikomas |

### Ilgas video → Reels – `tests/test_longform.py` (11)
| Tipas | Ką tikrina |
|---|---|
| Vienetiniai | AI atsakymo patikra: išgalvoti laikai atmetami, ribos sutvarkomos, atkarpos nepersidengia; taisyklės renkasi stiprią pradžią ir užbaigtą sakinį |
| Našumas | 1 200 sakinių (≈ 1 val.) atrinkimas < 3 s |
| Klaidos | Blogas AI JSON → taisyklių režimas; aiški pjovimo klaida; per trumpas / per ilgas įrašas, tuščias pasirinkimas, išjungta funkcija |
| **Tikras video** | 120 s video su spalvų kaita: iškirpta atkarpa prasideda tiksliu kadru (10,0 s – jau mėlyna, 24,8 s – žalia), **garso ir vaizdo trukmės skiriasi < 0,1 s** |
| E2E | Pauzių režimas be AI: paieška → 2 nauji projektai su klipais; AI režimas: minutės užskaitomos, kabliukas įrašomas į naują projektą; nepakanka minučių → pauzių režimas su pastaba |

### Patikra prieš publikuojant – `tests/test_preflight.py` (5)
| Tipas | Ką tikrina |
|---|---|
| **Tikri matavimai** | Sugeneruoti failai: geras, per tylus, su juoda pradžia – išmatuoti LUFS, true peak, juoda / tyla atitinka |
| Taisyklės | Randamos tikros problemos, kiekviena turi veikiantį pataisymą (nustatymas arba įrankis) |
| Našumas | 90 s video matavimas < 15 s (išmatuota rankiniu būdu: 1,25 s, ffmpeg ≤ 92 MB) |
| E2E | Galutinis renderis → patikra → „Pataisyti“ → video pažymimas pasenusiu |
| Klaidos ir apkrova | Nėra video – 400; lygiagretus antras matavimas – 429; išjungta funkcija – 404 |

## 3. Regresija

- Visi 368 esami testai žali ir šakoje (renderis visais formatais, efektai, atmintis ilguose video, saugumas, architektūra).
- `test_architecture.py`: nauji moduliai sluoksniuose, importų ciklų nėra, `server.py` 3385/3400, dublių nėra.
- `transcribe(…, prompt=None)` – seni kvietimai nepakeisti.

## 4. Naršyklės patikra (Playwright, Chrome)

- `web/scripts/features_e2e.py` (tikras API + vite): 8/8 patikrų OK, 0 JS klaidų – atminties puslapis
  (pridėti / išjungti / ištrinti), stiliaus išsaugojimas, režisieriaus taisyklė, ilgo video kandidatai ir peržiūra,
  patikros paleidimas ir „Pataisyti“.
- `web/scripts/ui_check.py` (išdėstymo patikra): 0 problemų.
- Ekrano nuotraukos 5 rezoliucijose (1920×1080, 1536×864, 1366×768, 1024×768, 390×844) – `docs/dizainas/v3/`:
  `pries_*` (projektai, eksportas) ir `po_*` (projektai, eksportas su patikra, atmintis, iškarpos, nauja iškarpa).
  Horizontalaus slinkimo nė vienoje nerasta.

## 5. Tikro video eiga (rankinė, vietinis serveris)

| Žingsnis | Rezultatas |
|---|---|
| 3 min. webinaro įkėlimas | 1,5 s |
| Atkarpų paieška (pauzių režimas) | 1,0 s, 4 kandidatai po 33 s |
| 2 Reels projektų sukūrimas (pjovimas + paruošimas) | 13,1 s |
| Galutinis 8 s 1080×1920 renderis | 21,1 s |
| Patikra | 0,56 s → „Galima publikuoti, bet verta pataisyti: 2“ (titrų ir kabliuko zonos) |
| 60 s atkarpos pjovimas iš 10 min. 1080p (2 gijos, kartu vykdant testus) | 25,8 s, ffmpeg ≤ 189 MB |

## 6. Kas **nepatikrinta**

- **Tikras OpenAI** (Whisper su užuomina, AI atkarpų parinkimas) – neįjungta be vartotojos leidimo; tikrinta su
  imitacijomis. Ar Whisper užuomina tikrai pagerina lietuviškų vardų atpažinimą – **Nepatvirtinta**, reikia
  patikrinti gamyboje su tikrais įrašais.
- 60 min. įrašas pilnu dydžiu (įkėlimas ~450 MB riba, transkripcija) – tikrinta iki 10 min.; ilgesnis – skaičiavimu.
- Tikri platformų (Instagram / TikTok) saugių zonų matmenys keičiasi; ribos `preflight.THRESHOLDS` paimtos iš
  viešų vadovų (žr. COMPETITIVE_AUDIT.md).
- Gamybinis serveris (Hetzner, 4 GB) – nediegta.
