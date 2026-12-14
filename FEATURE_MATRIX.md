# Konkurencinė funkcijų matrica

Patikrinta: 2026-12-14. Šaltiniai – [COMPETITIVE_AUDIT.md](COMPETITIVE_AUDIT.md) 4 sk.

Žymėjimas: **✓** veikia · **◐** iš dalies · **⇄** reikia integracijos / išorinio rakto · **$** tik brangesniame plane ·
**✗** nėra · **?** nepavyko patvirtinti (Nepatvirtinta).
Stulpelis „Mes“ – po šio PR; „Mes (prieš)“ – šaka `main`.

| Funkcija | Mes (prieš) | Mes | CapCut | OpusClip | Descript | Submagic | Captions | VEED | InVideo | Riverside | Canva | Wisecut |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Lietuviška sąsaja | ✓ | ✓ | ? | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ |
| LT kalbos atpažinimas titrams | ✓ | ✓ | ◐ | ? | ✓ | ✓ | ? | ✓ | ? | ? | ◐ | ✗ |
| Titrų vertimas į LT | ✓ | ✓ | ? | ? | $ | ✓ | ? | $ | ? | ? | ◐ | ✗ |
| Animuoti titrai (stiliai) | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ◐ | ✓ |
| Pauzių kirpimas | ✓ | ✓ | ✓ | ◐ | ✓ | ✓ | ✓ | ✓ | ◐ | ✓ | ◐ | ✓ |
| Garso valymas | ✓ | ✓ | ✓ | ✗ | ✓ | ◐ | ✓ | ✓ | ✗ | ✓ | ✗ | ◐ |
| AI agentas / režisierius žodžiais | ✓ | ✓ | ◐ | ✓ (Agent Opus) | ✓ (Underlord) | ✗ | ◐ | ◐ | ✓ (Agent Two) | ✓ (Co-Creator) | ◐ | ✗ |
| **Atmintis tarp projektų (žodynas)** | ✗ | ✓ | ✗ | ✗ | ◐ (projekte) | $ (Business) | ✗ | ? | ✗ | ✗ | ✗ | ✗ |
| **Atmintis: agento taisyklės / stilius** | ◐ (prekės ženklas) | ✓ | ◐ (prekės ženklas) | ◐ (brand template) | ? | ◐ | ✗ | $ (brand kit) | ✗ | ✗ | $ (brand kit) | ✗ |
| **Ilgas video → keli Reels** | ✗ | ✓ | ✓ | ✓ | ✓ | ✓ | ✗ | ✓ | ◐ | ✓ | ✗ | ◐ |
| Virality / atkarpos balas | ✗ | ◐ (AI balas + priežastis) | ? | ✓ | ✗ | ◐ | ✗ | ◐ | ✗ | ✗ | ✗ | ✗ |
| **Patikra prieš publikuojant** (zonos, LUFS, juoda pradžia) | ✗ | ✓ | ◐ (perdangos) | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ◐ (perdangos) | ✗ |
| Saugių zonų perdanga redaktoriuje | ✗ | ◐ (per patikrą) | ✓ | ✓ | ? | ? | ? | ? | ? | ? | ✓ | ? |
| 3 formatai vienu paspaudimu | ✓ | ✓ | ◐ | ✓ | ◐ | ✗ | ✗ | ✓ | ◐ | ✓ | ✓ | ◐ |
| Viršelis + aprašymas + grotažymės | ✓ | ✓ | ◐ | ✓ | ◐ | ◐ | ◐ | ◐ | ◐ | ◐ | ◐ | ✗ |
| Grafikos efektai / B-roll | ✓ | ✓ | ✓ | ◐ | ◐ | ✓ | ✓ | ✓ | ✓ | ◐ | ✓ | ◐ |
| AI generuoti kadrai | ⇄ (Veo) | ⇄ | ✓ | ✗ | ◐ | ◐ | ✓ | ✓ | ✓ | ✗ | ✓ | ✗ |
| AI avatarai / balsas | ◐ (TTS) | ◐ | ✓ | ✗ | ✓ | ✗ | ✓ | ✓ | ✓ | ✗ | ◐ | ✗ |
| Statistikos analizė (ekrano nuotraukos) | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Trendai (per vidIQ) | ⇄ | ⇄ | ◐ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Publikavimas / planuoklis | ✗ | ✗ | ✓ | ✓ | ◐ | ✓ | ✗ | ◐ | ✗ | ✗ | ✓ | ✗ |
| Komandos darbas / kliento peržiūra | ✗ | ✗ | ✓ | $ | ✓ | $ | ✗ | ✓ | $ | ✓ | ✓ | ✗ |
| Kaina eurais, aiški, be kreditų | ✓ | ✓ | ✗ | ✗ | ◐ | ◐ | ✗ | ◐ | ✗ | ◐ | ✓ | ◐ |

## Bendras balas (palyginimas balais)

**Kaip skaičiuota:** ✓ = 1; ◐, $ ir ⇄ = 0,5; ✗ ir ? = 0. Kiekviena eilutė turi svorį 1–3 pagal tai, kaip dažnai ir
skaudžiai problema kartojasi vartotojų skunduose ([MARKET_OPPORTUNITIES.md](MARKET_OPPORTUNITIES.md)):
**3** – LT atpažinimas, animuoti titrai, pauzių kirpimas, ilgas video → Reels, publikavimas;
**2** – LT sąsaja, vertimas, garso valymas, AI agentas, atminties žodynas, atkarpos balas, patikra, 3 formatai,
grafikos efektai, aiški kaina; **1** – kitos. Suma perskaičiuota į 100.
„Be LT kriterijų“ – tas pats, bet be 4 eilučių, kurios naudingos tik lietuvių rinkai (LT sąsaja, LT atpažinimas,
vertimas į LT, kaina eurais).

| Vieta | Platforma | Bendras balas /100 | Be LT kriterijų /100 | Nepatvirtinta (?) |
|---|---|---|---|---|
| 1 | **Mes** | 84 | 79 | 0 |
| 2 | VEED | 64 | 66 | 2 |
| 3 | Mes (prieš) | 63 | 53 | 0 |
| 4 | CapCut | 60 | 72 | 3 |
| 5 | Descript | 59 | 60 | 2 |
| 6 | Submagic | 58 | 56 | 1 |
| 7 | Canva | 53 | 49 | 0 |
| 8 | OpusClip | 48 | 60 | 2 |
| 9 | Riverside | 43 | 51 | 3 |
| 10 | InVideo | 33 | 41 | 3 |
| 11 | Captions | 31 | 40 | 3 |
| 12 | Wisecut | 27 | 31 | 1 |

**Kaip vertinti šiuos skaičius kritiškai:**
- Funkcijų sąrašą sudarėme mes, todėl jis palankus mūsų stiprybėms (atmintis, patikra, statistikos analizė).
  Neįtraukta, kur konkurentai aiškiai stipresni: šablonų ir garsų bibliotekų dydis, mobilioji programėlė, AI video
  generavimo kokybė, rankinio montažo galimybės (CapCut, Premiere). Todėl pasaulinėje rinkoje **CapCut (72)
  realiai stipresnis**, nei rodo bendras balas.
- „?“ skaičiuojamas kaip 0, todėl konkurentai su daug „?“ (CapCut, Riverside, InVideo, Captions) galimai įvertinti
  per žemai.
- Šis PR mūsų balą pakėlė nuo **63 iki 84** (be LT kriterijų – nuo 53 iki 79). Didžiausią įtaką padarė ilgas video →
  Reels (rinkos standartas) ir atmintis.
- Išvada: lietuvių kūrėjui studija dabar yra pilniausias variantas. Bendroje rinkoje ji konkurencinga, bet ne
  lyderė. Didžiausia likusi spraga yra publikavimas (svoris 3).

## Kaip skaityti

- **Pranašumai (tik mes arba retai):** lietuviška sąsaja + LT titrai kartu (tik Canva turi LT sąsają, bet silpną
  montažą), statistikos nuotraukų analizė, patikra prieš publikuojant, atmintis tarp projektų už Premium kainą.
- **Spragos, kurios liko:** publikavimas / planuoklis, komandos darbas, saugių zonų perdanga tiesiai redaktoriuje,
  AI avatarai.
- **Rinkos standartas, kurį pasiekėme:** ilgas video → keli Reels.
- **Pastaba apie „?“:** daug konkurentų kalbų sąrašų ir funkcijų puslapių be datų arba už prisijungimo – žymime
  „Nepatvirtinta“, o ne „nėra“.
