# Inovacijų planas

Patikrinta: 2026-12-14. Balai: **V** vartotojo vertė /30 · **D** diferenciacija /25 · **K** komercinė vertė /20 ·
**Į** įgyvendinamumas /15 · **E** veikimo kainos ekonomija /10. Iš viso /100.

## Įvertintos idėjos

| # | Idėja | V | D | K | Į | E | Iš viso | Sprendimas |
|---|---|---|---|---|---|---|---|---|
| 1 | **Studijos atmintis** (žodynas, taisyklės, mano stilius) | 26 | 22 | 13 | 12 | 10 | **83** | ✅ Įgyvendinta |
| 2 | **Ilgas video → keli Reels** | 28 | 12 | 18 | 11 | 9 | **78** | ✅ Įgyvendinta |
| 3 | **Patikra prieš publikuojant** | 22 | 20 | 11 | 14 | 10 | **77** | ✅ Įgyvendinta |
| 4 | Rezultatų mokymasis (statistika → kitų video nustatymai) | 24 | 20 | 13 | 7 | 7 | 71 | Kitas etapas: reikia daugiau duomenų |
| 5 | LT gramatikos ir skyrybos tikrinimas titruose | 20 | 18 | 11 | 12 | 9 | 70 | Kandidatas – dalis jau padengta žodynu |
| 6 | Kreditų / minučių skaidrumas (istorija, prognozė) | 17 | 13 | 14 | 13 | 10 | 67 | Rekomenduojama (pigu, mažina atsisakymus) |
| 7 | Turinio kalendorius iš idėjų | 18 | 9 | 13 | 12 | 10 | 62 | Vėliau |
| 8 | Kliento peržiūros nuoroda (agentūroms) | 17 | 10 | 14 | 11 | 7 | 59 | Vėliau, jei bus agentūrų |
| 9 | Publikavimas į IG / TikTok / YouTube | 22 | 6 | 14 | 8 | 8 | 58 | Atidėta: reikia Meta / TikTok programų patvirtinimo |
| 10 | Balso klonavimas įgarsinimui | 15 | 9 | 12 | 10 | 5 | 51 | Atidėta: mokama API, etikos rizika |
| 11 | Dubliavimas kitomis kalbomis su lūpų sinchronu | 14 | 5 | 10 | 4 | 2 | 35 | Atmesta: brangu, konkurentai stiprūs |

Rikiuota: 83 (atmintis) > 78 (ilgas video) > 77 (patikra) > 71 > 70 > 67 > 62 > 59 > 58 > 51 > 35.

## Top 3 – detalės

### 1. Studijos atmintis
- **Problema:** #1, #2, #8, #9 ([MARKET_OPPORTUNITIES.md](MARKET_OPPORTUNITIES.md)).
- **Kaip veikia:** pataisius titrą (pvz. „Sigita“ vietoj „Sigitą“, „Gintaras Studio“ vietoj „gintaras studija“),
  studija palygina žodžius ir, tą patį taisymą pamačiusi 2 kartus, įrašo į žodyną. Žodynas: (a) siunčiamas Whisper
  kaip užuomina (iki 600 simb.), (b) pritaikomas atpažintam tekstui (frazės iki 4 žodžių, laikai išlaikomi).
  Taisyklės („nevartok emoji“, „visada trumpiau nei 30 s“) įsimenamos iš režisieriaus pokalbio ir pridedamos prie
  jo sistemos teksto. „Mano stilius“ – nustatymai, kuriais pradedamas kiekvienas naujas projektas.
- **Kodėl ne kopija:** Submagic žodynas – tik Business plane ir rankinis; mes – automatinis mokymasis + agento
  taisyklės + stilius vienoje vietoje. „Mano stilius“ veikia visuose planuose; žodynas pritaikomas ten, kur
  yra kalbos atpažinimas (Premium), taisyklės – AI režisieriui (Premium).
- **Kaina:** 0 papildomų API užklausų.

### 2. Ilgas video → keli Reels
- **Problema:** #3, #4, #22.
- **Kaip veikia:** įkeliate iki 60 min. įrašą. Su AI (Premium, užtenka minučių): transkripcija su žodynu → AI parenka
  3–8 atkarpas su kabliuku, priežastimi ir balu; neteisingi AI atsakymai atmetami ir pakeičiami taisyklėmis.
  Be AI arba trūkstant minučių: atkarpos pagal pauzes (nemokamai). Atkarpos visada prasideda ir baigiasi ties
  sakinio riba, nepersidengia. Pasirinktos atkarpos tampa atskirais projektais su kabliuku – toliau įprastas montažas.
- **Kaina:** ~0,006 $/min. transkripcija + ~0,01 $ AI parinkimas + pakartotinė trumpų klipų transkripcija.

### 3. Patikra prieš publikuojant
- **Problema:** #5, #6, #7, #12.
- **Kaip veikia:** po galutinio video – „Patikrinti video“: matuojamas garsumas (EBU R128), true peak, juoda / tyli
  pradžia, trukmė, rezoliucija, kadrų dažnis, titrų ir kabliuko vieta pagal platformų saugias zonas, ar video
  nepasenęs po pakeitimų. Kiekviena problema turi **tikrą** pataisymą („Pataisyti“ pakeičia nustatymą arba atidaro
  reikiamą įrankį), po kurio video pažymimas pasenusiu ir kuriamas iš naujo.
- **Kaina:** 0 API; ~1,3 s CPU 90 s video.

## Kiti etapai (rekomendacija)

1. **Minučių skaidrumas (#6)** – mėnesio istorija ir „kiek kainuos šis veiksmas“ prieš paleidžiant ilgo video paiešką.
2. **Rezultatų mokymasis (#4)** – statistikos analizės pamokas įrašyti į atmintį kaip taisykles (infrastruktūra jau yra).
3. **Saugių zonų perdanga peržiūroje** – tą pačią `preflight` geometriją rodyti redaktoriuje dar prieš kuriant.
