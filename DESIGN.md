# Reels studijos dizaino sistema

**Privaloma perskaityti prieš bet kokį naršyklės programos (`web/`) pakeitimą.** Visos naujos funkcijos laikosi šių
taisyklių. Jei taisyklė trukdo, ji keičiama čia (su priežastimi), o ne apeinama kode.

Orientyrai: Linear (ramybė, tipografija), Figma (skydeliai), CapCut ir Adobe Premiere Pro (montavimo studijos struktūra).

## 1. Principai

1. **Video – svarbiausias.** Peržiūra užima didžiausią ekrano dalį; visa kita jai tarnauja.
2. **Vienas pagrindinis veiksmas ekrane.** Gintarinis mygtukas (`.btn.primary`) – tik vienas matomoje srityje
   (studijoje – „Eksportuoti“).
3. **Laipsniškas atskleidimas.** Įrankis rodo savo nustatymus tik jį pasirinkus. Retai naudojami veiksmai – meniu.
4. **Ramus paviršius.** Jokių kortelių kortelėse, gradientų, švytėjimo, neoninių spalvų. Zonas skiria fonas ir 1 px linija.
5. **Aiškus grįžtamasis ryšys.** Kiekvienas veiksmas – matoma būsena: „Saugoma… / Išsaugota“, eigos juosta, pranešimas.
6. **Klaidų prevencija.** Negrįžtami veiksmai (ištrinti, pašalinti) – su patvirtinimu; automatinį montažą galima atšaukti.
7. **Lietuviškai.** Visi vartotojui rodomi tekstai – lietuviškai, trumpai, be ilgų paaiškinimų.

## 2. Dizaino žetonai

Vienintelis šaltinis – `web/src/ui/tokens.css`. **Komponentuose – tik `var(--…)`**, jokių atsitiktinių
spalvų, tarpų ar dydžių. Naujos reikšmės reikia – pirmiausia ji įrašoma į žetonus.

### Spalvos (premium dark mode)

| Žetonas | Reikšmė | Paskirtis |
|---|---|---|
| `--bg-canvas` | `#090A0C` | peržiūros darbo zona (tamsiausia – video išsiskiria) |
| `--bg-0` | `#0C0D10` | programos fonas, įvesties laukai |
| `--bg-1` | `#131418` | skydeliai (juosta, įrankiai, nustatymai, laiko juosta) |
| `--bg-2` | `#1A1C21` | mygtukai, kortelės, užvedus pelę |
| `--bg-3` | `#22252B` | pasirinktas / paspaustas |
| `--border` / `--border-strong` | `#24272D` / `#30343B` | linijos tarp zonų |
| `--border-control` | `#60656E` | įvesties laukų ir jungiklių kraštas (≥ 3:1) |
| `--text-1` / `--text-2` / `--text-3` | `#ECEDEF` / `#A6AAB2` / `#8B9099` | pagrindinis / antrinis / užuominos |
| `--accent` | `#E9A23B` | **vienintelė akcentinė spalva – Baltijos gintaras** |
| `--accent-text`, `--accent-soft` | | gintaro tekstas, pasirinkimo fonas |
| `--danger`, `--success` | | klaidos ir pavojingi veiksmai / sėkmė |

Gintaras – projekto prekės ženklas, todėl jis paliktas vienintele akcentine spalva: pagrindinis veiksmas, pasirinkimas,
fokusas, eigos juosta. Kitų spalvų akcentams nenaudoti.

**Kontrastas (WCAG 2.2 AA, patikrinta):** `--text-1` 15.7:1, `--text-2` 7.9:1, `--text-3` ≥ 4.7:1 ant visų paviršių;
tekstas ant gintaro 8.6:1; valdiklių kraštai ≥ 3:1. Naują spalvų porą prieš naudojant patikrinti.

### Tipografija

- Šriftas – **Inter** (Google Fonts, `latin-ext` – visos lietuviškos raidės ąčęėįšųūž). Kitų šriftų nenaudoti.
- Dydžiai: `--fs-xs` 12 · `--fs-sm` 13 · `--fs-md` 14 · `--fs-lg` 16 · `--fs-xl` 20 · `--fs-2xl` 32 px.
- Storiai: 400 (tekstas), 500 (valdikliai, etiketės), 600 (antraštės, pagrindinis mygtukas). 700+ nenaudoti.
- Skydelio sekcijos antraštė – 14 px / 600; skydelio pavadinimas – 14 px / 600; puslapio antraštė – 20 px / 600.
- Įrankių juostos užrašai – 12 px / 500, ikonėlės – 22 px. Mažiau nei 12 px nenaudoti.

### Tarpai, dydžiai, kampai

- **8 px tinklelis**, 4 px žingsnis smulkiems elementams: `--sp-1` 4 · `--sp-2` 8 · `--sp-3` 12 · `--sp-4` 16 ·
  `--sp-5` 24 · `--sp-6` 32 · `--sp-7` 48 · `--sp-8` 64.
- Valdiklių aukščiai: `--h-sm` 28 · `--h-md` 36 · `--h-lg` 44 px. Telefone liečiami taikiniai ≥ 36 px (Fitts).
- Kampai: `--r-sm` 6 (žymos, plytelės) · `--r-md` 8 (mygtukai, laukai, klipai) · `--r-lg` 12 (skydeliai, langai) · `--r-full`.
- Šešėliai – tik iššokantiems sluoksniams: `--shadow-pop` (meniu, pranešimai), `--shadow-modal` (langai).

### Animacijos

- Trukmės: `--dur-fast` 150 ms (hover), `--dur` 200 ms (skydeliai, jungikliai), `--dur-slow` 250 ms (lapo atidarymas).
- Kreivė: `--ease`. Animuojama tik `opacity` ir `transform` (ir spalvos). Dekoratyvių animacijų nėra.
- Paspaudimo atsakas – visiems mygtukams vienodas: `transform: scale(var(--press-scale))` (.97), ikonėlių mygtukams .92.
- Grojant video niekas neanimuojama, išskyrus laiko juostos žymeklį (tik `transform`, per `requestAnimationFrame`,
  be React perpiešimo). Tempiant skydelio kraštą išdėstymo animacija išjungiama (`.is-resizing`).
- `prefers-reduced-motion: reduce` – trukmės tampa 0 (žetonuose ir `base.css`).

## 3. Studijos išdėstymas

```
┌──────────────────────────── projekto juosta (52 px) ────────────────────────────┐
│ ← │ Pavadinimas  ✓ Išsaugota          [eiga]  Peržiūra  [Eksportuoti]  ▤  (S) │
├────┬────────────────────────────────────────────────────┬───────────────────────┤
│ įr │                                                    │  Pasirinkto įrankio   │
│ an │                 Video peržiūra                     │  ar klipo nustatymai  │
│ ki │           (didžiausia, centre)                     │  (360 / 320 px,       │
│ ai │                                                    │   suskleidžiama)      │
│72px├────────────────────────────────────────────────────┤                       │
│    │ Laiko juosta: klipai (plotis – trukmė), tempimas   │                       │
└────┴────────────────────────────────────────────────────┴───────────────────────┘
```

- Visas langas (`100dvh`), puslapis neslenka – slenka tik nustatymų skydelis ir laiko juosta.
- **Peržiūra:** viršuje viena kompaktiška eilutė (36 px): rodiniai (Stilius / Peržiūra / Galutinis) kairėje,
  mastelis („Pritaikyti“ su tikru procentu, 50 / 75 / 100 % – 1 video pikselis = 1 ekrano pikselis) ir darbo režimas
  dešinėje. Video – `object-fit: contain`, proporcijos išlaikomos. Didesnis už zoną – slenkama.
- **Darbo režimas** (mygtukas peržiūroje arba klavišas **F**, išeiti – F / Esc): paslepia abu šoninius skydelius.
- **Tempiami dydžiai:** nustatymų skydelio plotis 280–560 px, laiko juostos aukštis 112–360 px (pelė, rodyklės,
  dukart spustelėjus – numatytasis). Prisimenama naršyklėje (`studio_*` localStorage). CSS apriboja: skydelis ≤ 42 vw,
  laiko juosta ≤ 45 dvh.
- **Įrankiai** (kairė, 80 px) sugrupuoti: Medžiaga, AI kūrimas | Stilius, Titrai, Tekstai, Efektai | Intarpai, Įgarsinimas,
  Muzika, Tempas | AI režisierius. Taškas prie įrankio – jame kažkas įjungta. Pavadinimus galima paslėpti.
  Aktyvus įrankis – `--accent-soft` fonas, gintaro ikonėlė ir 3 px šoninė linija. Patarimas – pavadinimas ir trumpas
  paaiškinimas. 1366 × 768 ekrane visi įrankiai telpa be slinkimo.
- **Laiko juosta:** liniuotė (spustelėjus / tempiant – peršokama), atkūrimo žymeklis su laiku, mastelis (−/+, slankiklis,
  „Pritaikyti visą juostą“), klipo trukmė „3,5 s“. Pasirinktas klipas – 2 px gintaro kontūras. Tempiant rodoma gintaro
  linija ten, kur klipas bus padėtas; klaviatūra: ← → – kitas klipas, Alt + ← → – perkelti.
- **Nustatymai** (dešinė) rodo pasirinktą įrankį, paspaustą klipą („Klipas“) arba „Eksportas“. Tą patį įrankį
  paspaudus dar kartą – skydelis suskleidžiamas.
- **Eksportuoti** visada matomas juostoje. Peržiūra – antrinis veiksmas šalia.
- Retai naudojama (ištrinti projektą, atsijungti, klientai) – avataro meniu.
- **Telefonas ir planšetė (< 1024 px):** juosta → peržiūra → laiko juosta → įrankiai apačioje (slenkama juosta);
  nustatymai atsidaro iš apačios kaip lapas (72 % aukščio) ir užsidaro paspaudus fone ar „×“.
- Patikrinta: 1920×1080, 1536×864, 1366×768, 1024×768, 390×844 – niekas nepersidengia, puslapis neslenka.

Kodas: `web/src/Editor.jsx` (būsena ir serverio veiksmai), `web/src/studio/` (juosta, įrankiai, peržiūra, laiko juosta,
skydeliai, eksportas), `web/src/ui/studio.css`.

### Žiūrovo režimas (`web/src/viewer/`, `ui/viewer.css`)

- Atidaromas juostos mygtuku „Žiūrovo režimas“ (akies ikonėlė; telefone – tik ikonėlė). Visas ekranas virš studijos,
  uždaroma „×“ arba Esc. Antraštėje – „Simuliacija“ žyma (aiškiai skiriasi nuo tikros programėlės).
- Rodiniai: **Peržiūra** (vienas telefonas, platformos – segmentuotas valdiklis; telefone – braukiama į šonus),
  **Palyginimas** (≥ 1024 px: 4 sinchronizuoti telefonai; mažesniame ekrane nerodomas), **Žiūrovo akimis**
  (1 / 3 / 5 s, ciklas, be garso, mažas ekranas, srautas), **DI žiūrovas** (12 kriterijų, laiko žymos).
- Telefono sąsaja (`PlatformUI`) – tik lucide ikonėlės ir neutralūs elementai, be platformų logotipų ir be skaičių
  (jokių išgalvotų „patinka“). Dydžiai – `cqw` nuo ekrano pločio, todėl vienodi bet kokio dydžio telefone.
- Zonų sluoksnis: žalia punktyrinė – saugi zona, gintaras – galimas persidengimas, `--danger` – aptiktas persidengimas
  (ir kadro radiniai, kurie liečia zoną). Laiko juostoje – tos pačios spalvos žymės, paspaudus – peršokama.
- Kiekvienas taisymas – per „Prieš / Po“ langą (tikri kadrai iš serverio), po patvirtinimo – „Atšaukti“.
- Telefono rėmas – `--phone-bezel`. Platformų sąsajai leidžiami `#000` / `#fff` (tekstas ant video).

### Išgelbėjimas, kainos, korekcija (`web/src/rescue/`, `studio/AutoFix.jsx`, `ui/rescue.css`)

- Įrašymo būsena juostoje: „Išsaugota“ / „Saugoma…“ / „Nėra ryšio – saugoma įrenginyje“ (gintaras) / klaida.
- Nutrūkęs darbas – plaukiojanti kortelė po juosta (`--danger` kraštas): kur sustota, kas išsaugota, „Tęsti“.
- Versijų istorija ir projekto išlaidų riba – avataro meniu → „Versijų istorija“.
- Kaina prieš mokamą veiksmą – `CostNote` (minučių intervalas, kiek liks, pigesnis kelias); viršijus – `--danger-soft`.

## 4. Komponentai

Bendri komponentai – `web/src/ui/index.jsx`, stiliai – `web/src/ui/components.css`. Prieš kuriant naują – patikrinti, ar jo nėra.

| Komponentas | Kada |
|---|---|
| `Button` (`variant`: `primary`, `accent`, `ghost`, `danger`; `size`: `small`, `large`; `loading`) | Visi mygtukai su tekstu |
| `IconButton` (privalomas `label` → patarimas ir `aria-label`) | Mygtukas tik su ikonėle |
| `Switch` | Įjungti / išjungti (klaviatūra: Tarpas, Enter) |
| `Chips` | Vienas pasirinkimas iš kelių (≤ ~8) |
| `Segmented` | Režimų perjungimas (pvz. peržiūros vaizdas) |
| `Tile` | Vaizdinis pasirinkimas (šablonai, filtrai, efektai) |
| `Slider` | Skaičius su rodoma reikšme; į serverį – tik atleidus |
| `ErrorAlert`, `Toast`, `EmptyState` | Klaida, trumpas patvirtinimas, tuščia būsena |
| `UserMenu` | Paskyros meniu (`web/src/ui/UserMenu.jsx`) |
| `InfoTip` | Papildomas paaiškinimas informacinėje ikonėlėje (užvedus, fokusavus, paspaudus) – vietoje ilgų užuominų |
| `Collapsible` | Išskleidžiama skydelio sekcija; būsena prisimenama |
| `Dropdown` | Kompaktiškas pasirinkimas meniu (pvz. peržiūros mastelis) |
| `ResizeHandle` | Tempiama skydelio riba (pelė, lietimas, klaviatūra) |
| `usePref` | Studijos išdėstymo nuostata naršyklėje (pločiai, mastelis) |

**Būsenos – privalomos kiekvienam valdikliui:** hover, active, selected (`.on` / `aria-pressed` / `aria-current`),
focus (`:focus-visible` – gintaro žiedas), disabled (45 % permatomumas, `not-allowed`), loading (`Button loading`),
error (`aria-invalid="true"`, `ErrorAlert`).

**Ikonėlės:** tik `lucide-react`. 16 px mygtukuose, 22 px įrankių juostoje. **Emoji vietoje ikonėlių nenaudoti**
(nei mygtukuose, nei antraštėse, nei pranešimuose).

**Patarimai (tooltips):** `data-tip="…"` atributas (CSS, be JS); `data-tip-pos="right"` – įrankių juostai.
Kiekvienas mygtukas tik su ikonėle privalo turėti patarimą.

## 5. Skydelio turinys

- Skydelyje `.card` tampa plokščia sekcija; sekcijas skiria 1 px linija (`studio.css`). Naujame kode naudoti
  `Group` (`studio/Panels.jsx`) – antraštė, trumpa užuomina, turinys.
- `Group` su antrašte – išskleidžiama sekcija (`Collapsible`); `hint` rodomas informacinėje ikonėlėje, ne tekstu.
- Matomas tekstas – tik tai, ko reikia veiksmui. Paaiškinimai – `InfoTip` (prie antraštės ar `Switch info=…`);
  `Switch desc` – tik būsenai ar įspėjimui.
- Formos: etiketė virš lauko (`.field label`), vienas stulpelis.

## 6. CSS taisyklės

- Failai: `ui/tokens.css` → `base.css` → `components.css` → `features.css` → `pages.css` → `studio.css` → `viewer.css` → `rescue.css`
  (įeina per `web/src/styles.css`). Vienas blokas – viena vieta; dubliuoti stilių negalima.
- Tik žetonai (`var(--…)`). Išimtys: `#000` / `#fff` video drobėms ir tekstui ant video.
- `!important` – tik `prefers-reduced-motion` taisyklėje. Kitur nenaudoti.
- Inline `style={{…}}` – tik dinaminėms reikšmėms (plotis pagal trukmę, eigos procentai). Naujiems išdėstymams – klasės.
- Klasės pavadinimai angliškai, komentarai lietuviškai.

## 7. Prieinamumas

- Visi interaktyvūs elementai pasiekiami klaviatūra; fokusas matomas.
- Ikonėlių mygtukai – `aria-label`; dekoratyvios ikonėlės – `aria-hidden`.
- Pranešimai – `role="status"` / `role="alert"`.
- Kontrastas – pagal 2 skyrių.

## 8. Kokybės kontrolė prieš PR

1. `cd web && npm run build` ir `python -m pytest -q` – žali.
2. Ekrano nuotraukos „prieš“ ir „po“ visose 5 rezoliucijose (Playwright), palyginimas PR aprašyme.
3. Patikrinti pagrindines funkcijas naršyklėje: įkėlimas, įrankiai, klipo nustatymai, eilės keitimas, peržiūra,
   eksportas, telefono lapas.
