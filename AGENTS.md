# „Reels“ studija

Bendrauk lietuviškai. Techninius sprendimus paaiškink paprastai ir nurodyk, ką jie keičia studijos naudotojui.

## Prieš keisdamas kodą

Perskaityk [CLAUDE.md](CLAUDE.md). Jo projekto taisyklės galioja ir „Codex“. Prieš keisdamas `web/` papildomai perskaityk [DESIGN.md](DESIGN.md). Bendrų taisyklių pakeitimus aprašyk pirminiame dokumente, kad instrukcijos neišsiskirtų.

- Peržiūrėk susijusius modulius, jų kvietimus ir testus. Patikrink, ar jau yra tinkama funkcija arba komponentas. Išsaugok kitų autorių nebaigtus pakeitimus.
- Taisydamas klaidą pirmiausia ją atkurk ir pridėk testą, kuris ją aptiktų. Jei atkurti nepavyksta, atskirk patvirtintus faktus nuo prielaidų.
- Keisk tik tai, ko reikia užduočiai. Jei siūlomas sprendimas gali sugadinti kitą funkciją, paaiškink riziką ir pasiūlyk saugesnį būdą.

## Kur atlikti pakeitimus

Naršyklės programa `web/src/` bendrauja per `/api/*`. API perduoda darbą `engine.py`, o galutinį montažą surenka `reels_studio.py`. Efektus laikyk jų moduliuose. Bendrus FFmpeg įrankius rasi `video_editor.py`.

- Išlaikyk vienkryptes priklausomybes. Naujo modulio sluoksnį įrašyk į `LAYERS` faile `tests/test_architecture.py`. Nedidink `KNOWN_DEBT`.
- Keisdamas projektų saugojimą patikrink, ar atsidaro anksčiau sukurti projektai, veikia automatinis išsaugojimas ir atkūrimas. Patikrink, kad kitas naudotojas negalėtų pasiekti projekto.
- Keisdamas mokamą veiksmą patikrink, kad pakartojus tą patį darbą minutės nebūtų nurašytos antrą kartą. Testuose imituok išorines paslaugas. Saugok API raktus ir asmeninius įrašus.

## Kaip patikrinti rezultatą

- Vykdyk susijusius testus, tada projekto šaknyje paleisk `python -m pytest -q`. Naršyklės programą patikrink komanda `cd web && npm run build`. Nesilpnink testų dėl sėkmingo rezultato.
- Keisdamas efektų laiką ar eksportą išbandyk klipą be garso, klipą su ilgesniu garso takeliu ir pagreitintą vaizdą po pauzių iškirpimo. Patikrink efektą ties paskutiniu kadru. Įsitikink, kad rezultatas turi vaizdo kadrų, atkuriamas ir garsas sinchroniškas, kai jo tikimasi. Vien FFmpeg išėjimo kodo 0 nepakanka.
- Vaizdo apdorojimo pakeitimus išbandyk ir su maždaug 90 sekundžių įrašu. Pamatuok trukmę ir atminties sąnaudas pagal serverio ribas, nurodytas CLAUDE.md.
- Sąsajos pakeitimus peržiūrėk naršyklėje visomis penkiomis DESIGN.md nurodytomis raiškomis. Į PR įtrauk vaizdus prieš pakeitimą ir po jo.

## Darbo pabaiga

Pasikeitus struktūrai ar darbo eigai, atnaujink susijusią dokumentaciją. Pakeitimus pateik atskiroje šakoje per PR. Lietuviškai aprašyk, kas pasikeitė, kodėl, ką patikrinai ir ko nepavyko patikrinti. Jei patikra nepavyko, nurodyk konkrečią priežastį.

PR sujunk tik savininkei aiškiai patvirtinus. Diegimui į veikiantį serverį ir negrįžtamiems duomenų pakeitimams reikia atskiro leidimo.
