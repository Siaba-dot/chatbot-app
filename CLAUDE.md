# Reels montavimo studija – projekto taisyklės

Šios taisyklės galioja kiekvienam pakeitimui (žmogaus ar AI). Dauguma jų **tikrinamos automatiškai**:
`python -m pytest -q` (GitHub Actions paleidžia per kiekvieną PR). Jei testas nepraeina, PR nesujungiamas.

## 0. Dizainas – privaloma perskaityti prieš UI pakeitimus

**Prieš bet kokį naršyklės programos (`web/`) pakeitimą perskaitykite [DESIGN.md](DESIGN.md).** Ten – dizaino žetonai
(spalvos, tarpai, tipografija, animacijos), studijos išdėstymas, bendri komponentai ir jų būsenos. Visos naujos
funkcijos privalo jų laikytis: tik `var(--…)` iš `web/src/ui/tokens.css`, tik `lucide-react` ikonėlės (ne emoji),
bendri komponentai iš `web/src/ui/`, ekrano nuotraukos „prieš / po“ PR aprašyme.

## 1. Architektūra – sluoksniai

Kodas sudėtas sluoksniais. **Sluoksnis gali naudoti tik žemesnius sluoksnius**, niekada aukštesnių.
Tai tikrina `tests/test_architecture.py`.

| Sl. | Paskirtis | Moduliai |
|---|---|---|
| 0 | Pagrindas: ffmpeg įrankiai, tekstai, stilius, geometrija | `video_editor.py`, `scripts.py`, `style.py`, `geom.py` |
| 1 | Efektai ir analizė (vienas efektas = viena vieta) | `animations.py`, `accents.py`, `aim.py`, `fxpack.py`, `automontage.py`, `screenfx.py`, `officefx.py`, `splitbg.py`, `bgswap.py`, `logos.py`, `aitheme.py`, `analyzer.py`, `vidiq.py`, `studio_memory.py`, `longform.py`, `preflight.py`, `viewer_zones.py`, `viewer_scan.py`, `viewer_report.py`, `viewer_ai.py`, `autofix.py`, `context_check.py`, `cost_estimate.py` |
| 2 | Galutinio video sudėjimas (ffmpeg grafas) | `reels_studio.py` |
| 3 | Darbų eiga: paruošimas → montažas → efektai → rezultatas | `engine.py` |
| 4 | Sąsajos: HTTP API ir senoji Streamlit studija | `api/server.py`, `api/*_routes.py`, `api/uploads.py`, `api/job_store.py`, `api/project_history.py`, `api/spend_ledger.py`, `accounts.py`, `clips_ui.py`, `main.py`, `pages/` |
| – | Naršyklės programa (React) – kalba tik per `/api/*` | `web/src/` |

Kryptis: `web → api/server (4) → engine (3) → reels_studio (2) → efektai (1) → pagrindas (0)`.

Taisyklės:
- 0–3 sluoksniuose **nėra** `streamlit`, `fastapi` ir kitų žiniatinklio karkasų. Juos galima paleisti ir testuoti be serverio.
- **Importų ciklų nėra.** Jei dviem moduliams reikia to paties, bendra dalis keliama žemyn (pvz. `style.py`, `geom.py`).
- Naujas modulis įrašomas į `LAYERS` (`tests/test_architecture.py`). Tai sąmoningas sprendimas, kuriam sluoksniui jis priklauso.
- `server.py` arti eilučių ribos – nauji adresai keliami į `api/<sritis>_routes.py` su `register(app, current_user, …)`
  (pvz. `voice_routes`, `split_routes`, `analysis_routes`, `cover_routes`, `vidiq_routes`); serverio funkcijos perduodamos parametrais, ne importu.
- Žinoma techninė skola surašyta `KNOWN_DEBT`. Jos **negalima didinti**, o sutvarkytą reikia išbraukti.
- Atskirai išjungiamos funkcijos – `api/features.py` (`REELS_FEATURES_OFF=atmintis,iskarpos,patikra,ziurovas,korekcija,kainos`). Išjungta funkcija
  grąžina 404, o naršyklė jos nerodo (`/api/me` → `features`). Nauja didelė funkcija įrašoma ten pat.
- **Mokami veiksmai – tik per `spend_ledger.charge(…, key=…)`.** Raktas = tas pats darbas (pvz. įrašo maiša), todėl
  pakartotinis bandymas ar serverio persikrovimas minučių nenurašo dar kartą. Prieš mokamą veiksmą naršyklė rodo
  `cost_estimate.estimate()` prognozę (`/api/projects/{pid}/estimate?op=…`); naudotojui – be vidinės API kainos (`for_user`).
  Projekto riba (`proj.budget`) tikrinama prieš kalbos atpažinimą.
- **Projekto išgelbėjimas:** kiekvienas `_save` kviečia `project_history.autosave` (versijos `<projektas>/history/`),
  prieš rizikingą pakeitimą (žiūrovo taisymas, korekcija, atkūrimas) – `project_history.snapshot(…, reason)`.
  Darbų būsena rašoma `DATA/jobs/<id>.json` (`job_store.track`); po persikrovimo darbai tampa „interrupted“ su
  diagnoze ir „Tęsti“ (`/api/jobs/{id}/resume`). Naujas darbų tipas turi naudoti `_start` / `_job_update`, kad tai veiktų.
- Žiūrovo režimas (`viewer_*.py`, `api/viewer_routes.py`, `web/src/viewer/`): platformų zonos – `viewer_zones.PLATFORMS`
  (normalizuotos 1080×1920, viešų gidų reikšmės). DI žiūrovas – vietinis (`viewer_ai.analyse`); gilesnė analizė – tik
  esamu raktu, Premium analizių kvota, rezultatas kešuojamas. Negalima rodyti išgalvotų peržiūrų, išlaikymo procentų ar
  populiarumo prognozių (`viewer_ai.validate_deep` tai atmeta).
- Studijos atmintis (`studio_memory.py`, `api/memory_routes.py`): kalbos atpažinimas visada gauna vartotojo žodyną
  (`memory_routes.glossary(user)` → `engine.prepare(glossary=…)`), AI režisierius – jo taisykles. Naujas atpažinimo
  kelias turi elgtis taip pat.
- Ilgas video → Reels: `REELS_LONGFORM_MAX_MIN` (numatyta 60). Ne daugiau nei ~65 – Whisper failo riba 25 MB (48 kbps garsas).
- `web/src` neturi verslo logikos (kainų, limitų, teisių). Viską sprendžia serveris, o naršyklė tik rodo.

## 2. Kodo rašymas

- **DRY:** ta pati logika rašoma vienoje vietoje. Vienodos ≥ 6 eilučių funkcijos dviejose vietose = klaida (testas).
  Prieš rašant naują pagalbinę funkciją, patikrinkite, ar jos jau nėra `video_editor.py`, `style.py` ar `geom.py`.
- **Failų dydis:** naujas modulis – iki 800 eilučių. Esamų didelių failų ribos nustatytos `MAX_LINES`.
  Nauja didesnė funkcija keliama į naują modulį, o ne prirašoma prie jau per didelio failo.
- Funkcija daro vieną dalyką. Ilga funkcija (> ~80 eil.) skaidoma.
- Pavadinimai – angliškai, komentarai ir vartotojui rodomi tekstai – **lietuviškai**.
- Vartotojo klaidos – aiškiu lietuvišku tekstu (`HTTPException(400, "…")`). Vidiniai keliai, raktai ir ffmpeg komandos vartotojui nerodomi.
- Konfigūracija – per aplinkos kintamuosius (`REELS_*`), ne įrašyta kode.
- ffmpeg grafuose šaka negali laukti to paties vaizdo ateities kadrų (žr. `fxpack._lead`), kitaip ffmpeg kaupia kadrus atmintyje (OOM).
- 3D efektų kadrai – tik per `frame_io` (`grab` / `reader` / `encoder`): klaida rašoma į žurnalą `reels.fx` (komanda, returncode, stderr, vaizdo trukmė). Efektų laikai tikrinami pagal TIKRĄJĄ vaizdo trukmę (`frame_io.video_end`, ne konteinerio ar įgarsinimo) – `fxpack.fit_plan`; vieno efekto klaida nestabdo montažo (`apply_spins(failed=…)`), o AI režisierius efektą patvirtina tik po peržiūros (`director_fx.render_note`).

## 3. Saugumas – privaloma kiekvienai naujai funkcijai

`tests/test_security.py` **pats surenka visus** `/api/*` adresus, todėl naujas adresas tikrinamas automatiškai:

| Kas tikrinama | Testas | Ką daryti naujai funkcijai |
|---|---|---|
| Neprisijungus – 401 | `test_every_private_route_requires_login` | `user=Depends(current_user)`. Viešas adresas – tik įrašytas į `PUBLIC` su priežastimi. |
| Netikras, pasibaigęs ar išjungtos paskyros žetonas | `test_forged_expired_and_disabled_tokens_rejected` | Nieko – veikia per `current_user`. |
| Svetimas projektas (IDOR) | `test_other_user_cannot_touch_any_project_route` | Projektas tik per `_load(user, pid)` / `_pdir(user, pid)`. |
| Svetimi darbai | `test_other_user_cannot_see_or_cancel_job` | Darbas tikrinamas `j["user"] == user["username"]`. |
| Administratoriaus sritis | `test_admin_routes_forbidden_for_clients` | Adresas `/api/admin/…` + administratoriaus patikra. |
| Kelių atakos (`../`, `%00`) | `test_path_traversal_*`, `test_upload_filename_*` | Failų vardai – tik pagal leistiną šabloną (regex), niekada tiesiai iš vartotojo. |
| Teksto atakos (ffmpeg, ASS, shell, HTML) | `test_evil_text_is_safe_in_render`, `test_login_injection_rejected` | Tekstas į ffmpeg/ASS – tik per `_ass_escape` / `_filter_path`; `subprocess` – tik sąrašu, **niekada** `shell=True`. |
| Apkrova ir limitai | `test_login_bruteforce_is_blocked`, `test_render_queue_limit_per_user`, `test_upload_size_limit`, `test_parallel_requests_stay_correct` | Brangiems veiksmams (AI, video) – limitas vienam vartotojui (429). Įkėlimams – dydžio riba. |
| Atmintis ir užstrigimas | `test_ffmpeg_guard.py` | Naujas ffmpeg efektas – testas su efektu vėlai video (atmintis < riba). |

Be to:
- Kiekviena nauja funkcija turi **bent vieną savo testą**: kas leidžiama savininkui ir kas draudžiama kitam vartotojui.
- Slaptažodžiai – tik `accounts.hash_password`. Raktai (OpenAI, Stripe ir kt.) – tik serveryje, niekada naršyklėje ar žurnale.
- Išorinės paslaugos testuose **visada imituojamos** (`tests/conftest.py → mocks`).
- Vartotojo duomenys (el. paštas ir kt.) į išorines paslaugas nesiunčiami be būtinybės.

## 4. Testai ir tikrinimas prieš PR

1. `python -m pytest -q` – visi testai žali (testų nepraleisti, neišjungti, nesilpninti).
2. `cd web && npm run build` – naršyklės programa susikompiliuoja.
3. Naujai funkcijai: veikimo testas + saugumo testas (3 skyrius). Video funkcijai – greičio ir atminties patikra ilgame (~90 s) video.
4. Rankinė patikra: matomi pakeitimai peržiūrimi naršyklėje. UI pakeitimams – ekrano nuotraukos 5 rezoliucijose (DESIGN.md, 8 sk.).

## 5. Darbo eiga

- Šaka – `claude/…`. Į `main` tik per PR, sujungiama tik savininkei patvirtinus („Sujunk“).
- PR aprašymas – lietuviškai: kas pakeista, kodėl, kaip patikrinta.
- Serverio atnaujinimas (Hetzner): `cd /opt/reels-studija && git pull && bash deploy/install.sh`.
- Serveris turi 4 GB RAM: `REELS_FFMPEG_THREADS=2`, `REELS_MAX_RENDERS=1`. Nauji video procesai turi tilpti į ~1 GB.
