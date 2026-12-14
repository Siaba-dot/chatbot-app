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

## Kaip skaityti

- **Pranašumai (tik mes arba retai):** lietuviška sąsaja + LT titrai kartu (tik Canva turi LT sąsają, bet silpną
  montažą), statistikos nuotraukų analizė, patikra prieš publikuojant, atmintis tarp projektų už Premium kainą.
- **Spragos, kurios liko:** publikavimas / planuoklis, komandos darbas, saugių zonų perdanga tiesiai redaktoriuje,
  AI avatarai.
- **Rinkos standartas, kurį pasiekėme:** ilgas video → keli Reels.
- **Pastaba apie „?“:** daug konkurentų kalbų sąrašų ir funkcijų puslapių be datų arba už prisijungimo – žymime
  „Nepatvirtinta“, o ne „nėra“.
