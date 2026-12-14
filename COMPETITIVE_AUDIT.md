# Konkurencinis auditas – Reels montavimo studija

Patikrinta: 2026-12-14 (kodas – šaka `main`, b5925bd + PR 185; konkurentai – jų viešos svetainės ir atsiliepimai).
Žymėjimas: **Nepatvirtinta** – teiginio nepavyko patikrinti pirminiame šaltinyje arba šaltinis be datos.

Susiję dokumentai: [FEATURE_MATRIX.md](FEATURE_MATRIX.md) · [MARKET_OPPORTUNITIES.md](MARKET_OPPORTUNITIES.md) ·
[INNOVATION_ROADMAP.md](INNOVATION_ROADMAP.md) · [IMPLEMENTATION_REPORT.md](IMPLEMENTATION_REPORT.md) ·
[TEST_REPORT.md](TEST_REPORT.md) · [OPERATING_COSTS.md](OPERATING_COSTS.md)

---

## 1. Santrauka

Studija yra **lietuviška, vieno žmogaus verslui skirta Reels gamybos linija**: įkeli video → iškerpamos pauzės,
išvalomas garsas, atpažįstama kalba → titrai, kabliukas, efektai, muzika → 3 formatai, viršelis ir aprašymas ZIP.
Funkcijų plotis jau artimas CapCut / Submagic lygiui, o kai kur (lietuviški titrai su vertimu, AI režisierius,
firminiai gintaro efektai, statistikos ekrano nuotraukų skaitymas) – platesnis.

Didžiausios spragos prieš auditą (visos trys dabar uždarytos šioje šakoje):

| Spraga | Kas turi rinkoje | Kodėl svarbu |
|---|---|---|
| Studija **nieko neprisimena** tarp projektų – tie patys vardų ir prekių ženklų taisymai kaskart iš naujo | Submagic – „custom dictionary“ tik Business plane; Descript – žodynas projekte; atminties per projektus nerasta | Lietuviški vardai, gatvės, prekės ženklai – Whisper juos klysta nuolat |
| **Nėra ilgo video → kelių Reels** kelio | OpusClip, Riverside Magic Clips, Descript, VEED, Submagic Magic Clips, CapCut | Tai dažniausias pirkimo motyvas „clipping“ kategorijoje |
| **Nėra patikros prieš publikuojant** (saugios zonos, garsumas, juoda pradžia) | Niekas nedaro automatiškai; yra tik saugių zonų perdangos (CapCut, Canva) | Uždengti titrai ir per tylus garsas – dažna kūrėjų klaida |

---

## 2. Funkcijų registras (esama studija prieš šį PR)

Vertinimas: **Veikia** – yra testai ir naršyklės sąsaja; **Iš dalies** – veikia su apribojimais;
**Automatizacija**: R – rankinis, P – pusiau automatinis, A – automatinis (vienas mygtukas).

| # | Funkcija | Paskirtis | Įgyvendinimas | Būklė | Autom. | Apribojimai | Kaina | Dubliai |
|---|---|---|---|---|---|---|---|---|
| 1 | Pauzių kirpimas (jump-cut) | Sutrumpinti kalbą | `video_editor` silencedetect | Veikia | A | Tik pagal tylą, ne pagal „ėė“ | 0 (CPU) | – |
| 2 | Triukšmo valymas, garsumo suvienodinimas | Švarus garsas | ffmpeg afftdn / loudnorm | Veikia | A | Nėra balso atskyrimo nuo muzikos | 0 | – |
| 3 | Kalbos atpažinimas → titrai, vertimas | Lietuviški titrai | Whisper (`transcribe`) + gpt-4.1-mini vertimas | Veikia | A | Premium, minučių riba (60/mėn.) | ~0,006 $/min | Senoji Streamlit studija dubliuoja UI |
| 4 | 13+ titrų stilių, svarbiausi žodžiai | Patraukli tipografija | ASS (libass), `style.py` | Veikia | A | – | 0 | – |
| 5 | Šablonai (15, 5 kategorijos), filtrai, efektai | Prekės ženklo išvaizda | `reels_studio`, `fxpack`, `accents` | Veikia | P | – | 0 | – |
| 6 | Grafikos efektai (kino juosta, telefonai, skaitiklis…) | Profesionalus vaizdas | `fxpack`, `screenfx`, `officefx` | Veikia | P/A | 4 GB serveryje – vienas renderis vienu metu | 0 | – |
| 7 | Autopilotas | „Padaryk viską“ | `automontage`, AI arba taisyklės | Veikia | A | Rezultatas stilistiškai panašus | 0 / AI centai | – |
| 8 | AI režisierius (pokalbis) | Keisti video žodžiais | gpt-4.1 su įrankiais (tool calls) | Veikia | P | Atmintis tik projekto ribose (10 žinučių) | ~0,01 $ už užklausą | – |
| 9 | AI kabliukai, idėjos „Ką filmuoti?“, scenarijai | Turinio planavimas | gpt-4.1-mini | Veikia | P | – | centai | – |
| 10 | Įgarsinimas (TTS) | Balsas be filmavimo | gpt-4o-mini-tts | Veikia | P | 20 000 simb./mėn. Premium | mokamas pagal simbolius | – |
| 11 | B-roll: Pexels/Pixabay, Veo AI kadrai | Papildomi vaizdai | stock API, Google Veo | Iš dalies | P | Veo – brangus, reikia Gemini rakto | Veo – mokamas | – |
| 12 | Automatinis video iš teksto (`auto_video`) | Video be filmavimo | scenarijus + stock + TTS | Veikia | A | 60/mėn. Premium | centai + TTS | – |
| 13 | Populiaraus video analizė, statistikos nuotraukų skaitymas | Mokytis iš sėkmės | `analyzer.py`, AI vision | Veikia | P | 30/mėn. Premium | ~0,02–0,05 $ | – |
| 14 | vidIQ (trendai, kabliuko balas) | Rinkos signalai | MCP, vartotojo raktas | Veikia | P | Reikia vartotojo vidIQ plano | vartotojo kreditai | – |
| 15 | Fonas viršuje, 3D taikymas į daiktą | Produkto rodymas | `splitbg`, `aim` (OpenCV + AI) | Veikia | P | – | 0 / AI | – |
| 16 | Viršelis, pabaigos kortelė su QR, YouTube end screen | Platinimas | `cover_routes`, `reels_studio` | Veikia | P | – | 0 | – |
| 17 | 3 formatai vienu paspaudimu + ZIP + aprašymas | Kelios platformos | `engine` | Veikia | A | – | 0 / AI aprašymas | – |
| 18 | Prekės ženklo rinkinys, logotipai | Vienoda išvaizda | `.data/brand`, `/api/logos` | Veikia | P | Saugo vizualą, bet ne kalbos taisymus | 0 | Dalinai dubliuoja „Mano stilių“ (žr. 5 sk.) |
| 19 | Paskyros, planai, bandymas, Stripe, slaptažodžio atkūrimas | Komercija | `accounts`, Stripe, Brevo | Veikia | A | – | Stripe mokestis | – |
| 20 | Laiko juosta, apkarpymas, skėlimas, muzikos takelis | Rankinis montažas | React studija | Veikia | R | Tik viena vaizdo juosta | 0 | – |
| 21 | **Publikavimas į platformas** | – | – | **Nėra** | – | – | – | – |
| 22 | **Ilgo video skaidymas į kelis Reels** | – | – | **Nėra** | – | – | – | – |
| 23 | **Patikra prieš publikuojant** | – | – | **Nėra** | – | – | – | – |
| 24 | **Atmintis tarp projektų** (žodynas, taisyklės) | – | – | **Nėra** | – | – | – | – |

Techninė būklė: 368 testai žali (bazinis paleidimas 2026-12-14, 13 min.), sluoksnių ir saugumo testai automatiniai,
`server.py` prie ribos (3380/3400), Streamlit studija (`clips_ui.py`) – žinoma skola (`KNOWN_DEBT`).

## 3. AI agentų įvertinimas

| Agentas | Atmintis | Autonomija | Įrankių valdymas | Personalizacija | Orkestracija |
|---|---|---|---|---|---|
| AI režisierius | Projekto pokalbis (paskutinės 10 žinučių); **nieko tarp projektų** | Vidutinė: pats keičia nustatymus ir paleidžia peržiūrą | Gera: function calling su nustatymų įrankiais, rezultatas atšaukiamas | Nėra (iki šio PR) | Vienas agentas, vienas žingsnis |
| Autopilotas | Nėra | Aukšta: vienas mygtukas → 3 formatai | Deterministinė grandinė, AI tik parinkimams | Prekės ženklo rinkinys | Nuosekli grandinė, ne agentas |
| Analizė / statistika | Paskutinės 10 analizių projekte | Žema | Vision + JSON | Nėra | – |
| Automatinis video | Nėra (išskyrus „jau naudoti stock kadrai“) | Aukšta | Scenarijus → stock → TTS → render | Nėra | Grandinė |

Išvada: įrankių valdymas stiprus, **personalizacija ir ilgalaikė atmintis – silpniausia vieta**. Rinkoje
(Wireflow agentų sąrašas, OpusClip Agent Opus, Descript Underlord, InVideo Agent Two, Riverside Co-Creator)
ilgalaikės vartotojo atminties **taip pat nerasta** – tai tiesioginė diferenciacijos galimybė.

## 4. Konkurentai (šaltiniai, patikrinta 2026-12)

| Konkurentas | Kaina (mėn.) | Kas svarbu mums | Silpnybės | Šaltinis |
|---|---|---|---|---|
| CapCut | Pro ~1 200 kreditų | Pilnas redaktorius, auto titrai, šablonai | 2025-06 ToS licencijos skandalas; AI video kūrėjas be LT | capcut.com/pricing; spaudos pranešimai 2025-06 |
| OpusClip | Free / Starter 15 $ / Pro 29 $ (1 kreditas = 1 min.) | Ilgas → trumpi, virality balas, planuoklis | LT nėra 21 kalbų sąraše (**Nepatvirtinta** – puslapis be datos); skundai dėl konteksto, titrų, sąskaitų; Agent Opus Trustpilot 2,4 | opus.pro/pricing; Trustpilot |
| Descript | Hobbyist 16 $ / Creator 24 $ | Underlord agentas, LT transkripcija | Atmintis nenurodyta; sudėtinga pradedantiems | descript.com/pricing |
| Submagic | 19 / 39 / 69 $ | Titrai 123 kalbomis, žodynas (tik Business) | Skundai dėl sąskaitų | submagic.co/pricing; Trustpilot 4,5 (857) |
| Captions | Max 24,99 $ (500 kreditų) | AI avatarai, titrai | Skundai dėl strigimo, titrų poslinkio | captions.ai/pricing; App Store atsiliepimai |
| VEED | Creator 25 $ / Pro 45 $ | Naršyklėje, klipai, titrai | Kaina | veed.io/pricing |
| InVideo AI | 20 / 60 / 135–150 $ | Agent Two – video iš teksto | Kreditai sunaudojami greitai | invideo.io/pricing |
| HeyGen | Creator 21 £ / Pro 37 £ | Avatarai, 175+ kalbos | Ne montažo įrankis | heygen.com/pricing |
| Wisecut | nuo 10 $ | Auto kirpimas, muzika | Įkėlimo ir kalbų skundai | wisecut.ai; G2 |
| Riverside | Pro 29 $ / Grow 39 $ | Magic Clips, Co-Creator | Orientuotas į podcast'us | riverside.com/pricing |
| Canva | Pro 12 € / Business 17 € | LT sąsaja, turinio planuoklis | Silpnas automatinis montažas | canva.com/pricing |
| Runway | 15 / 35 / 95 $ | Gen-4.5 (12 kreditų/s) | Generavimas, ne montažas | runwayml.com/pricing |
| Premiere Pro | Creative Cloud | Generative Extend, media intelligence | Nėra agento; LT titrai – **Nepatvirtinta** | adobe.com |
| Adobe Express | Premium 9,99 $ (250 kreditų) | Turinio planuoklis | Paprastas montažas | adobe.com/express/pricing |
| Filmora | 4,17–8,33 $ | Pigus, AI kreditai | Desktop | filmora.wondershare.com |

Rinkos faktai: Instagram Reels iki 3 min. nuo 2025-01 (Instagram pranešimas); Meta saugios zonos – viršus 14 %,
apačia 20–35 % (Billo vadovas); TikTok – apačia 270 px, dešinė 100 px (quso.ai); „−14 LUFS socialiniams tinklams“ –
**Nepatvirtinta** (platformos oficialiai neskelbia).

## 5. Pagrindinės išvados

1. **Pranašumai, kurie jau buvo:** lietuvių kalba visur (sąsaja, titrai, vertimas), viskas viename (titrai + efektai +
   3 formatai + viršelis + aprašymas), AI režisierius žodžiais, firminis gintaro stilius, statistikos ekrano nuotraukų
   skaitymas, kaina eurais be kreditų mįslių (numatytosios kainos kode: Pagrindinis 9 €, Premium 19 €; tikra kaina nustatoma administratoriaus nustatymuose).
2. **Rinkos standartai, kurių trūko:** ilgas → trumpi (dabar įgyvendinta), publikavimas / planuoklis (neįgyvendinta,
   žr. roadmap), saugių zonų kontrolė (įgyvendinta kaip patikra).
3. **Neišspręstos rinkos problemos:** AI „pamiršta“ vartotoją; titrų klaidos mažomis kalbomis; neaiškūs kreditai;
   rezultatai publikuojami su techninėmis klaidomis. Pirmos dvi ir ketvirtą sprendžia šis PR.
4. **Laiminga kombinacija:** *atmintis + ilgas video + patikra* – žodynas, išmoktas viename projekte, veikia ir
   ilgo video transkripcijoje, ir kiekviename iš jo sukurtame Reels; patikra užtikrina, kad visi jie išeitų be klaidų.
5. **Dublis:** „Prekės ženklo rinkinys“ (Streamlit, vizualas) ir naujas „Mano stilius“ (React, nustatymai) iš dalies
   sutampa. Senoji Streamlit studija yra skola; naujas stilius saugomas tik React sąsajai.
