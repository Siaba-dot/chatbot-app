# Veikimo kaštai

Patikrinta: 2026-12-14. Kainos – OpenAI modelių puslapiai
([whisper-1](https://developers.openai.com/api/docs/models/whisper-1),
[gpt-4.1-mini](https://developers.openai.com/api/docs/models/gpt-4.1-mini)). Abu modeliai OpenAI puslapiuose
pažymėti **„Deprecated“** – žr. rizikas apačioje. Valiutos kursas apytikslis: 1 $ ≈ 0,95 €.

## Vieneto kainos

| Paslauga | Kaina | Kur naudojama |
|---|---|---|
| Whisper (whisper-1) | 0,006 $ / min. | Titrai iš kalbos, ilgo video transkripcija |
| gpt-4.1-mini | 0,40 $ / 1 M įvesties, 1,60 $ / 1 M išvesties žetonų | Atkarpų parinkimas, vertimas, kabliukai |
| Serverio CPU (Hetzner, 4 GB) | fiksuota mėnesio kaina | ffmpeg: pjovimas, patikra, renderis |

## Naujos funkcijos

| Funkcija | API kaina | CPU / atmintis (išmatuota) | Pastabos |
|---|---|---|---|
| **Studijos atmintis** | **0 $** | žodyno pritaikymas 20 000 žodžių < 1,5 s (testas) | Whisper užuomina siunčiama kartu su ta pačia užklausa – kaina nesikeičia. Taisyklės prideda ~100–300 žetonų prie režisieriaus užklausos (< 0,0005 $) |
| **Patikra prieš publikuojant** | **0 $** | 90 s 1080×1920 video – 1,25 s, ffmpeg ≤ 92 MB | Tik vietinis ffmpeg |
| **Ilgas video → Reels, pauzių režimas** | **0 $** | 3 min. įrašas – paieška 1,0 s | Be AI, veikia ir Pagrindiniame plane |
| **Ilgas video → Reels, AI režimas** | žr. žemiau | 60 s atkarpos pjovimas iš 10 min. 1080p – 25,8 s, ffmpeg ≤ 189 MB (2 gijos) | Pjovimas perkoduoja (tikslus kadras) |

### Ilgo video AI režimo kaina vienam įrašui

| Įrašo ilgis | Transkripcija | AI parinkimas (~įvestis 0,4 žet./žodį laikams + tekstas) | 6 sukurtų Reels pakartotinė transkripcija (~45 s) | Iš viso |
|---|---|---|---|---|
| 10 min. | 0,06 $ | ~0,002 $ | 0,027 $ | **~0,09 $** |
| 30 min. | 0,18 $ | ~0,006 $ | 0,027 $ | **~0,21 $** |
| 60 min. | 0,36 $ | ~0,012 $ | 0,027 $ | **~0,40 $** |

AI parinkimo kaina – įvertinimas (≈ 150 žodžių/min. × ~2 žetonai su laikais), ne išmatuota tikra sąskaita.
Minutės užskaitomos vartotojo plano limitui (`accounts.add_minutes_for`): 60 min. įrašas sunaudoja visą numatytąjį
Premium mėnesio limitą (60 min.). Jei minučių neužtenka – automatiškai naudojamas nemokamas pauzių režimas ir
vartotojui parodoma pastaba.

## Ekonomika vienam Premium vartotojui (mėn.)

Prielaida: 60 min. atpažinimo, iš jų 30 min. – vienas webinaras (~6 Reels), likusios – įprasti Reels;
50 režisieriaus užklausų; 5 analizės.

| Eilutė | Kaina |
|---|---|
| Whisper 60 min. | 0,36 $ |
| AI parinkimas, vertimai, aprašymai, kabliukai | ~0,10 $ |
| Režisierius (gpt-4.1) 50 × ~0,01 $ | ~0,50 $ |
| Analizės 5 × ~0,04 $ | ~0,20 $ |
| **Iš viso API** | **~1,2 $ (~1,1 €)** |
| Serveris (dalis, jei ~30 aktyvių vartotojų) | ~0,3–0,5 € |
| Stripe mokestis nuo 19 € | ~0,5 € |

Bendra kaina ≈ **2 € / mėn.** prie numatytosios 19 € kainos – marža aukšta. Didžiausia rizika – ne API, o
**serverio CPU**: viena vienu metu vykdoma renderio užduotis (`REELS_MAX_RENDERS=1`) riboja, kiek vartotojų
aptarnaujama vienu metu. Ilgo video pjovimas (6 atkarpos × ~25 s) užima vieną darbų eilės vietą ~2–3 min.

## Kainodaros rekomendacija

- **Pagrindinis 9–12 €** – montažas, patikra, mano stilius, ilgas video pauzių režimu (visa tai be API kaštų).
- **Premium 19–24 €** – kalbos atpažinimas su atmintimi, AI atkarpos, režisierius. Pigiau nei OpusClip Pro (29 $) +
  Submagic Pro (39 $), kuriuos ši studija gali pakeisti lietuvių rinkoje; brangiau nei Canva Pro (12 €), bet Canva
  neturi automatinio montažo.
- **Papildomos minutės** – paketas, pvz. 60 min. už 5 € (kaina 0,36 $), jei vartotojai dažnai karpo ilgus įrašus.

## Rizikos

1. **whisper-1 ir gpt-4.1-mini pažymėti „Deprecated“.** Kodas turi atsarginius modelius (gpt-4o-mini), bet
   transkripcijos modelio pakeitimui (pvz. gpt-4o-mini-transcribe) reikės atskiro PR ir patikros, ar grąžinami
   žodžių laikai.
2. **Whisper failo riba 25 MB** – garsas siunčiamas 48 kbps mono, todėl telpa ~70 min. Dėl to
   `REELS_LONGFORM_MAX_MIN` neturėtų būti didesnis nei 65.
3. Jei serveris bus perkrautas – ilgo video pjovimui reikės atskiros eilės arba stipresnio serverio.
