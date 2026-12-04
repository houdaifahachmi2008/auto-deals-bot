# Auto-dealbot 🚗

Deze bot scant dag en nacht (elke ±4 minuten) de nieuwste auto-advertenties in België en stuurt je een **Telegram-bericht** als een auto zo goedkoop is dat je er naar schatting **minstens €1.000 winst** op maakt als je hem doorverkoopt.

**Sites:** 2dehands.be / 2ememain.be (dezelfde advertenties) en AutoScout24.be.
GoCar blokkeert automatische bezoekers en Facebook Marketplace vraagt een login, dus die twee kunnen niet.

## Hoe beslist de bot of iets een deal is?
1. Hij zoekt **vergelijkbare auto's**: zelfde merk en model, bouwjaar ±1 jaar, ±35% km, zelfde brandstof (en zo mogelijk dezelfde versnellingsbak). Hij gebruikt minstens 6 vergelijkbare advertenties van 2dehands en AutoScout24.
2. Hij rekent voorzichtig: hij neemt het **40e percentiel** van die prijzen en verkoopt in de berekening 5% onder die prijs.
3. Daar trekt hij de aankoopprijs en **€400 kosten** af (poetsen, keuring enz.).
4. Hij **slaat advertenties over** met woorden zoals *defect, schade, ongeval, motorprobleem, export, voor onderdelen, zonder keuring, per maand…* (in het Nederlands en het Frans), met uitzondering van zinnen als "geen schade".
5. Prijzen onder 40% van de marktprijs worden genegeerd, want dat is bijna altijd oplichting of een tikfout.

Check een auto altijd zelf (Car-Pass, keuring, onderhoudsboekje) voor je hem koopt. De winst is een schatting.

## Instellingen aanpassen (optioneel)
GitHub → **Settings → Secrets and variables → Actions → Variables → New variable**:

| Naam | Standaard | Betekenis |
|---|---|---|
| `MIN_WINST` | 1000 | minimale winst in € |
| `KOSTEN` | 400 | kosten die je per auto rekent |
| `MAX_PRIJS` | 40000 | duurste auto die je wil kopen |
| `MIN_BOUWJAAR` | 2006 | oudste bouwjaar |
| `MAX_KM` | 250000 | maximum aantal km |

## Draait gratis 24/7
De bot draait via GitHub Actions in deze (publieke) repo, en dat is gratis. Elke run duurt ±5u45 en start daarna meteen de volgende. Om 21u krijg je een dagrapport, zodat je weet dat hij nog draait.
Stoppen: **Actions → auto-dealbot → ··· → Disable workflow**.

## Instellen via Telegram
Stuur naar je bot:
- `/budget 5000` – maximumprijs van de auto
- `/winst 1000` – minimum geschatte winst
- `/instellingen` – huidige instellingen tonen
- `/leden` – wie de meldingen krijgt

Andere mensen kunnen bij de bot op Start drukken: jij krijgt dan een aanvraag en keurt die goed met één tik (`/toevoegen_...`). Uitschrijven kan met `/stop`.

Elke melding toont ook de marktwaarde en 3 vergelijkbare auto's die duurder te koop staan (met link).
