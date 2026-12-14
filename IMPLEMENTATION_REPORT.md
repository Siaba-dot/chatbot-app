# Įgyvendinimo ataskaita

## 2026-12-14 (2): žiūrovo režimas, projekto išgelbėjimas, kainų prognozė, konteksto patikra, automatinė korekcija

Šaka: `claude/ziurovo-rezimas` (nuo `main` f82d51a). Funkcijų jungikliai: `ziurovas`, `korekcija`, `kainos`
(`REELS_FEATURES_OFF`). Ekrano nuotraukos – `docs/dizainas/v4/`.

### Kas buvo prieš
- Patikra prieš publikuojant (`preflight.py`): galutinio video matavimai ir pavieniai „Pataisyti“ mygtukai, be ciklo.
- Saugių zonų nebuvo; platformų sąsajos simuliacijos nebuvo.
- Projektas – vienas `project.json` (užraktas, PR 185). Versijų nebuvo. Darbai – tik atmintyje: serveriui persikrovus,
  eiga dingdavo, naršyklė laukdavo be galo. Nutrūkus ryšiui nustatymai likdavo tik atmintyje.
- Minutės nurašomos `accounts.add_minutes_for` be darbo rakto (pakartojus – iš naujo). Kainos prieš veiksmą nerodytos.
- Ilgas video → Reels: AI ar taisyklės parenka atkarpas, konteksto (nukirsti sakiniai, įvardžiai) netikrino.

### Kas nauja
| Sritis | Failai | Kas |
|---|---|---|
| Žiūrovo režimas | `viewer_zones.py`, `viewer_scan.py`, `viewer_report.py`, `viewer_ai.py`, `api/viewer_routes.py`, `web/src/viewer/*` | 4 platformų zonos; tikra kadrų analizė (2 k./s, 360×640: veidai – OpenCV Haar, teksto vietos – morfologinis gradientas, WCAG kontrastas, judesys); taisyklės pagal nustatymus (kabliukas, CTA, logotipas, titrų dydis, skaitymo laikas); problemos su laiku, platforma, pasiūlymu; „Prieš / Po“ iš tikrų kadrų; „Pataisyti“ / „Pataisyti viską“ su atšaukimu; 4 atskiros platformų versijos (originalas nekeičiamas); keturi sinchronizuoti telefonai; braukimas telefone; „Žiūrovo akimis“ (1/3/5 s, ciklas, be garso, mažas ekranas, srautas su demonstraciniais ir jūsų pačių įrašais); DI žiūrovas – 12 kriterijų su laiko žymomis vietoje, gilesnė analizė – pasirinktinai esamu raktu |
| Išgelbėjimas | `api/project_history.py`, `api/job_store.py`, `api/rescue_routes.py`, `web/src/rescue/Rescue.jsx` | Automatinės versijos (kas 3 min. pasikeitus, iki 20) ir prieš svarbius veiksmus; versijų istorija ir atkūrimas (su atšaukimu); darbų būsena diske, po persikrovimo – „nutrūko“, etapas, kas išsaugota, „Tęsti“; neišsiųsti nustatymai – `localStorage`, išsiunčiami grįžus ryšiui; laukimas nenutrūksta dingus ryšiui |
| Kainos | `cost_estimate.py`, `api/spend_ledger.py`, `web/src/rescue/Costs.jsx` | Prognozė (intervalas, paslaugos, kiek liks, pigesnis kelias) prieš kūrimą, ilgo video paiešką, korekciją, DI analizę; projekto riba; išlaidų puslapis `#/islaidos`; administratoriui – API kaina, serverio ištekliai, preliminarus pelnas; idempotentiškas žurnalas – tas pats darbas neapmokestinamas dukart |
| Konteksto patikra | `context_check.py`, `longform.py`, `api/longform_routes.py`, `Longform.jsx` | 6 patikros (pradžia, nukirsti sakiniai, įvardžiai, tema, išlygos, pabaiga), siūlomos praplėstos ribos („Praplėsti“, tekstas nekeičiamas), paaiškinimas, kodėl atkarpa parinkta; DI pastaba – toje pačioje užklausoje; pakartotinė paieška naudoja išsaugotą transkripciją |
| Korekcija | `autofix.py`, `api/autofix_routes.py`, `studio/AutoFix.jsx` | Ciklas analizė → pataisymas → perkūrimas → analizė (iki 2 kartų, stoja nebegerėjant); saugūs pataisymai automatiškai, kūrybiniai – tik pažymėjus; „Atšaukti pataisymus“ |

`server.py`: 3385 → 3393 eil. (riba 3400) – tik registracija ir kabliukai (`_save` → autosave, `_job_update` → track,
transkripcijos mokestis per žurnalą, projekto riba).

### Ko sąmoningai nedaryta
- Tikras OCR: savo užrašų tekstą žinome tiksliai, kadruose aptinkama tik teksto **vieta** ir dydis.
- Objektų aptikimas neuroniniais tinklais (YOLO ir pan.) – per sunku 4 GB serveriui; naudojami Haar veidai.
- Peržiūrų, išlaikymo ar populiarumo prognozės – nerodomos (DI atsakymai su tokiais skaičiais atmetami).
- Platformų logotipai ir prekių ženklai – simuliacijoje nenaudojami.

---

## 2026-12-14 (1): studijos atmintis, ilgas video, patikra

Šaka: `claude/konkurenciniai-pranasumai` (nuo `main`). Data: 2026-12-14. Atrinkimo pagrindimas –
[INNOVATION_ROADMAP.md](INNOVATION_ROADMAP.md).

## Būklė prieš pakeitimus

- `main`: 368 testai žali (13 min. 10 s), `npm run build` praeina.
- Ekrano nuotraukos „prieš“ – `docs/dizainas/v3/pries_*.jpg` (projektai, eksportas; 5 rezoliucijos).
- `server.py` – 3380 eil. (riba 3400), todėl visi nauji adresai – atskiruose `api/*_routes.py`.

## Kas sukurta

### 1. Studijos atmintis (`atmintis`)

| Sluoksnis | Failas | Kas |
|---|---|---|
| 1 | `studio_memory.py` (270 eil.) | Vartotojo atmintis JSON: žodynas, taisyklės, stilius. Taisymų atpažinimas (`diff_fixes`), mokymasis po 2 kartų, atšaukimo atpažinimas, pritaikymas frazėms iki 4 žodžių su laikais ir skyryba, Whisper užuomina (≤ 600 simb.), taisyklės režisieriui (≤ 20) |
| 0 | `video_editor.transcribe/analyze/analyze_voice` | Naujas parametras `prompt` |
| 3 | `engine.prepare(glossary=…)` | Užuomina į atpažinimą, žodynas pritaikomas po atpažinimo / vertimo |
| 4 | `api/memory_routes.py` (147 eil.) | `GET /api/memory`, žodyno ir taisyklių CRUD, `PUT /api/projects/{pid}/memory/style`, `DELETE /api/memory/style` |
| 4 | `api/server.py` | Titrų išsaugojimas grąžina `learned`; naujas projektas pradedamas „Mano stiliumi“; režisieriaus sistemos tekstas papildomas taisyklėmis |
| web | `Memory.jsx` (`#/atmintis`), `Editor.jsx`, `Panels.jsx`, `Director.jsx`, `UserMenu.jsx` | Puslapis „Studijos atmintis“; pranešimas „Studija įsiminė: …“; „Išsaugoti kaip mano stilių“; režisieriaus žinutės įsiminimo mygtukas |

Saugoma `REELS_DATA_DIR/memory/<naudotojas>.json` su failo užraktu; sugadintas failas – tuščia atmintis, ne klaida.

### 2. Ilgas video → keli Reels (`iskarpos`)

| Sluoksnis | Failas | Kas |
|---|---|---|
| 1 | `longform.py` (222 eil.) | Langų balas (kabliukas, užbaigtas sakinys, ilgis), taisyklių ir AI kandidatai, AI atsakymo patikra (`validate` – atmeta išgalvotus laikus, sutvarko ribas, nepersidengia), pauzių režimas, tikslus pjovimas perkoduojant |
| 4 | `api/longform_routes.py` (161 eil.) | `POST /api/projects/{pid}/longform` (darbas fone), `POST /api/projects/{pid}/longform/create` – kiekviena atkarpa tampa nauju projektu su kabliuku |
| web | `Longform.jsx` (`#/iskarpos`), `Projects.jsx` | Įkėlimas, kiekis ir ilgis, kandidatų sąrašas su peržiūra, „Sukurti Reels (n)“; projektų sąraše – „Iš ilgo video“ ir žyma „Ilgas įrašas“ |

Režimai: **AI** (Premium, užtenka minučių) → jei AI nepavyksta – **taisyklės** iš transkripcijos;
be AI arba trūkstant minučių – **pauzių** režimas (nemokamas) su pastaba vartotojui. Riba – `REELS_LONGFORM_MAX_MIN`
(numatyta 60 min.).

### 3. Patikra prieš publikuojant (`patikra`)

| Sluoksnis | Failas | Kas |
|---|---|---|
| 1 | `preflight.py` (156 eil.) | `measure` (ffprobe + ebur128 + blackdetect + silencedetect), `check` – taisyklės su ribomis `THRESHOLDS`, saugios zonos pagal `style.SUBTITLE_POSITIONS` |
| 4 | `api/preflight_routes.py` (45 eil.) | `POST /api/projects/{pid}/preflight`, vienas matavimas vienu metu vartotojui (429) |
| web | `studio/Preflight.jsx`, `ExportPanel.jsx` | Skiltis eksporto skydelyje: santrauka, problemos su „Pataisyti“ (tikras nustatymo pakeitimas) arba įrankio atidarymu, „Tikrinti dar kartą“ |

### Bendra

- `api/features.py` – kiekviena funkcija išjungiama atskirai: `REELS_FEATURES_OFF=atmintis,iskarpos,patikra`.
  Išjungus – adresai grąžina 404, naršyklė mygtukų nerodo (`/api/me` → `features`).
- `tests/test_architecture.py` – nauji moduliai įrašyti į `LAYERS` (1 ir 4 sluoksniai), `KNOWN_DEBT` nepadidinta.
- Dizainas: tik `var(--…)` žetonai, `lucide-react` ikonėlės, bendri komponentai (`Button`, `IconButton`, `Collapsible`,
  `toast`), viena pagrindinė veiksmo mygtuko vieta ekrane, mobilus išdėstymas ≤ 760 px (`features.css`).

## Ko sąmoningai nedaryta

- **Publikavimas į platformas** – reikia Meta / TikTok programų patvirtinimo ir paskyrų, tai ne kodo sprendimas.
- **Virality balas kaip „prognozė“** – AI balas rodomas tik kaip parinkimo priežastis, pauzių režime nerodomas
  (būtų netikras skaičius).
- **Saugių zonų perdanga redaktoriuje** – palikta kitam etapui; patikra naudoja tą pačią geometriją.
- Mokamos API neįjungtos, gamybinis serveris nekeistas.

## Poveikis esamam kodui

- Pakeista 12 esamų failų (+182 / −33 eil.), `server.py` 3385 eil. (riba 3400).
- `transcribe` parametras `prompt` neprivalomas – seni kvietimai veikia kaip anksčiau.
- Atmintis keičia tik tų vartotojų titrus, kurių žodyne yra aktyvių įrašų; naujas vartotojas mato tą patį kaip anksčiau.
