# README - Kinheim *(werknaam)*

**Open-source virtual power plant voor coöperatieve energiegemeenschappen**

Kinheim helpt bewoners om samen hun energie te meten, te delen en slim te sturen. Wat de gemeenschap zelf opwekt, komt eerst ten goede aan de gemeenschap. Het project is begonnen in Beverwijk, samen met de Coöperatieve vereniging Energiecoöperatie Beverwijk (ECO Beverwijk).

> **Over de naam.** "Kinheim" is een voorlopige werknaam. De naam "VPP De Afstemming" wordt serieus overwogen. Een naamswijziging verandert niets aan de licentie of aan rechten die je al hebt. Zie [TRADEMARKS.md](#TRADEMARKS.md).

> Het paneel is van jou, het algoritme ook.

## Wat het doet

Kinheim is gebouwd als een ketting van kleine, losse microservices:

1. **Meten**: een P1-adapter (ESP of Raspberry Pi) leest de slimme meter uit.
2. **Verrijken**: Node-RED-flows bewerken de metingen.
3. **Opslaan**: InfluxDB bewaart de tijdreeksen.
4. **Analyseren**: de gemeenschap rekent kwartiergelijktijdigheid uit en zoekt naar kansen om te optimaliseren.
5. **Terugkoppelen**: adviezen gaan via MQTT terug naar deelnemers en hun batterijen.

Elke schakel staat in een eigen repository met eigen documentatie. Alle services gebruiken dezelfde MQTT-topicstructuur en dezelfde API's. Die afspraken worden apart en zorgvuldig beheerd.

## Uitgangspunten

Dit zijn de ontwerpdoelen van het project. Het zijn geen juridische toezeggingen of garanties (zie [Juridische afbakening](#juridische-afbakening)).

- **Baas in eigen batterij.** Een advies is altijd een advies. De deelnemer kan het op elk moment uitzetten.
- **Nooit slechter af dan alleen.** Meedoen mag een deelnemer nooit geld kosten ten opzichte van niet meedoen.
- **Geen zwarte dozen in de meterkast.** Elke deelnemer kan de software inzien, aanpassen, vervangen en testen.
- **Niemand buitensluiten.** Ook huurders en mensen zonder eigen panelen of batterij kunnen meedoen.

## Repositories

| Repository | Inhoud |
|---|---|
| [`kinheim-p1`](../kinheim-p1) | Firmware en adapters voor het uitlezen van de slimme meter (ESPHome, Raspberry Pi) |
| `contracts` | MQTT-topicboom, API's en berichtformaten *(in opbouw)* |

Bij een naamswijziging kunnen repositories een nieuwe naam krijgen.

## Meedoen

Iedereen is welkom: bewoners, vrijwilligers, coöperaties, onderzoekers en bedrijven. Lees eerst [`CONTRIBUTING.md`](CONTRIBUTING.md). Elke commit wordt ondertekend met `git commit -s` (Developer Certificate of Origin). Daarmee bevestig je dat je je bijdrage mag en wilt delen onder de licentie van dit project, inclusief de voorwaarden in [`NOTICE.md`](NOTICE.md). Je auteursrecht op je bijdrage blijft van jou. Heb je een vraag of idee, open dan een Discussion. Wil je een concrete taak oppakken, kijk dan naar issues met het label `good first issue`.

## Licentie

Copyright (C) 2026 Fred de Borst en bijdragers.

Kinheim valt onder de **GNU Affero General Public License, versie 3 (AGPL-3.0-only)**. De volledige tekst staat in [`LICENSE.md`](LICENSE.md). [`NOTICE.md`](NOTICE.md) bevat de aanvullende voorwaarden (naamsvermelding en namen), wie rechthebbende is en wie beslist over latere versies van de AGPL. Deze samenvatting is niet juridisch bindend; bij verschil gelden `LICENSE` en `NOTICE.md`.

In het kort:

- Iedereen mag de software gebruiken, bestuderen, aanpassen en er diensten mee aanbieden, ook commercieel.
- Wie de software verspreidt, aangepast of niet, stelt de volledige broncode beschikbaar onder dezelfde licentie.
- Wie een aangepaste versie via een netwerk als dienst aanbiedt, biedt de gebruikers van die dienst de volledige broncode van die versie aan.
- Elke kopie en elke afgeleide versie behoudt `NOTICE.md` en de vermelding "Original architecture and initiative: Fred de Borst".

## Rechthebbende

Fred de Borst is rechthebbende. Hij draagt zijn auteursrechten, de rol van proxy voor latere AGPL-versies en de rechten op de projectnaam exclusief over aan de Coöperatieve vereniging Energiecoöperatie Beverwijk (ECO Beverwijk). Die overdracht geldt pas als de akte van overdracht is getekend; tot dan blijft Fred de Borst rechthebbende. De afronding wordt bekendgemaakt in `NOTICE.md`.

De overdracht verandert niets aan wat al is vrijgegeven: licenties onder de AGPL zijn onherroepelijk. Andere bijdragers houden hun eigen auteursrecht.

## Terugdelen

Verdienen mag. Je rechten houden mag. Wat je maakt, deel je terug. Energiegemeenschappen en bedrijven die een projectnaam voeren of aansluiten bij het netwerk, verplichten zich in een merklicentie of samenwerkingsovereenkomst om adapters en andere software voor het project onder de AGPL-3.0-only te publiceren en aan te bieden aan de hoofdrepository. Die plicht leggen ze door aan hun leveranciers. Voor iedereen geldt daarnaast de erecode. Zie [`TERUGDELEN.md`](TERUGDELEN.md).

## Naam en merk

"Kinheim" is een werknaam; "VPP De Afstemming" wordt serieus overwogen. De licentie geeft geen recht om een van deze namen te gebruiken (AGPL-3.0, artikel 7(e)). Hoe je de namen wel mag gebruiken, staat in [`TRADEMARKS.md`](TRADEMARKS.md).

## Juridische afbakening

Deze punten zijn informatie, geen aanvullende licentievoorwaarden.

- **Geen garantie, geen aansprakelijkheid.** De software wordt geleverd "zoals ze is", zonder garantie en zonder aansprakelijkheid, voor zover de wet dat toestaat (artikelen 15 t/m 17 van de licentie). Dat geldt voor de rechthebbende, de vereniging en alle bijdragers.
- **Advies, geen sturing op afstand zonder jouw keuze.** Kinheim geeft adviezen. Of een advies wordt uitgevoerd, bepaalt de deelnemer of de installatie van de deelnemer. Wie Kinheim aan een batterij, omvormer of andere installatie koppelt, doet dat op eigen verantwoordelijkheid en volgens de voorschriften van de fabrikant. Werk aan elektrische installaties laat je doen door een erkende installateur.
- **Privacy.** Meetgegevens uit de slimme meter zijn persoonsgegevens. Wie Kinheim installeert of als dienst draait, bepaalt welke gegevens worden verwerkt en is daarvoor verantwoordelijk onder de AVG.
- **Geen energiebedrijf.** Kinheim is software. Het project is geen energieleverancier, netbeheerder of aggregator. Wie met Kinheim diensten aanbiedt, regelt zelf de vergunningen, contracten en afspraken die daarvoor nodig zijn.

---

Original architecture and initiative: Fred de Borst · contact: freddeborst@ecobeverwijk.nl

*README v0.3 · december 2026*
