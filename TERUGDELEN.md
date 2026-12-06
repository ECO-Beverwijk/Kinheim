<!--
SPDX-License-Identifier: AGPL-3.0-only
SPDX-FileCopyrightText: 2026 Fred de Borst and contributors
-->

# Terugdelen: één gemeenschap, één codebasis

> Verdienen mag. Je rechten houden mag. Wat je maakt, deel je terug.

## Het principe

Iedereen mag geld verdienen aan Kinheim *(werknaam)*: met hardware, installatie, beheer, ondersteuning en doorontwikkeling. Wie iets ontwikkelt, houdt zijn auteursrecht. Maar het resultaat van die ontwikkeling wordt gedeeld met de gemeenschap waar het uit voortkomt.

Zo wordt het werk van de gemeenschap steeds beter, en valt het niet uiteen in losse, gesloten versies. Een bedrijf mag niet met een goedkope, gesloten adapter deelnemers naar zich toe trekken en zo een kloon bouwen waar de coöperatieve gedachte uit is verdwenen.

## Wat terugdelen betekent

Wie zich tot terugdelen verplicht, doet voor elke **bijdrage** het volgende:

1. **Publiceren** van de volledige broncode onder de GNU AGPL-3.0-only;
2. **Aanbieden** aan de hoofdrepository van het project, uiterlijk op het moment dat de software voor het eerst bij een deelnemer in gebruik wordt genomen;
3. **Doorleggen** van deze plicht aan iedereen die de software in opdracht ontwikkelt, levert of aanpast.

Een **bijdrage** is:

- elke **adapter**: software die meetgegevens, stuursignalen of andere gegevens vertaalt van of naar de MQTT-topicstructuur, de API's of de berichtformaten van het project;
- elke wijziging aan of uitbreiding van de software van het project;
- elke component die bedoeld is om binnen het project te werken.

Geen bijdrage is: de interne werking van eigen hardware of een eigen bron, zolang de koppeling met het project via een open adapter loopt. De bron mag gesloten zijn, de adapter niet.

Terugdelen is **niet-exclusief**. Je draagt geen auteursrecht over en je geeft niemand een exclusief recht. Je mag je werk ook zelf blijven gebruiken, verkopen en onderhouden. Het project mag een aangeboden bijdrage weigeren; de plicht tot publiceren onder de AGPL blijft dan wel bestaan.

## Hoe het geborgd is

Geen enkel juridisch middel dekt alles. Daarom werken zes lagen samen.

| Laag | Wie is gebonden | Wat het regelt | Afdwingbaar? |
|---|---|---|---|
| 1. **Licentie** (AGPL-3.0-only) | Iedereen die de code gebruikt, aanpast of verspreidt | Aanpassingen aan de code zelf en ingebouwde adapters blijven open voor gebruikers | Ja, via het auteursrecht. Maar de AGPL verplicht niet tot teruggeven aan het project, en dekt geen losse adapters die alleen via MQTT of een API koppelen |
| 2. **Merklicentie** | Wie een projectnaam of het keurmerk wil voeren | Gebruik van de naam alleen met terugdeelplicht | Ja, als contract en via het merkrecht, zodra de naam bij het BOIP is ingeschreven |
| 3. **Samenwerkingsovereenkomst** (aansluitovereenkomst) | Energiegemeenschappen die aansluiten bij het netwerk | Terugdelen, kettingbeding, boetebeding | Ja, tussen de partijen |
| 4. **Kettingbeding** | Leveranciers en ontwikkelaars van aangesloten gemeenschappen | Dezelfde plicht, schakel voor schakel doorgegeven | Ja, per schakel, met boetebeding. Breekt als een schakel het beding niet doorgeeft; die schakel is dan zelf aansprakelijk |
| 5. **Inkoopvoorwaarden en statuten** | Leveranciers in opdracht van een gemeenschap; leden van een coöperatie | Open publicatie als voorwaarde bij inkoop en lidmaatschap | Ja, tussen de partijen |
| 6. **Erecode** | Iedereen die hem onderschrijft | De geest van het principe | Nee, moreel en publiek |

Wie een projectnaam, het keurmerk of het netwerk niet gebruikt en geen overeenkomst tekent, is alleen gebonden aan laag 1. Dat is de grens van wat het recht toelaat. Daarbuiten rekenen we op eer en op het voorbeeld van anderen.

## Waarom niet alles in de licentie

- Een licentie die verplicht tot teruggeven aan één partij, is volgens de gangbare definities geen open source meer. Het project wil open source blijven.
- De AGPL staat niet toe dat er voorwaarden aan worden toegevoegd buiten artikel 7. Zulke voorwaarden mag iedereen verwijderen (artikelen 7 en 10).
- Onder de AGPL is sublicentie niet nodig en niet toegestaan: iedereen krijgt de licentie rechtstreeks (artikelen 2 en 10). De sublicentie die ECO Beverwijk kan verlenen, gaat daarom over het **merk**, niet over de code.

## Erecode

Wie de erecode onderschrijft, verklaart:

> Wij gebruiken en ontwikkelen software voor dit project in de geest van de gemeenschap. Wat wij maken om met het project samen te werken, delen wij terug onder de AGPL-3.0-only, ook als niemand ons daartoe kan dwingen. Wij verdienen ons geld met ons werk, niet met het afsluiten van wat samen is gebouwd.

Onderschrijven doe je door je naam toe te voegen aan de lijst in de Discussion "Erecode".

## Status

De merklicentie en de samenwerkingsovereenkomst worden opgesteld en gesloten door de rechthebbende uit [`NOTICE.md`](NOTICE.md): nu Fred de Borst, na de overdracht de Coöperatieve vereniging Energiecoöperatie Beverwijk (ECO Beverwijk). Tot die overeenkomsten zijn getekend, geldt alleen de licentie en de erecode. Dit bestand beschrijft het principe en is zelf geen overeenkomst.

---

*TERUGDELEN.md v0.1 · december 2026*
