# Kinheim

**Open-source virtual power plant voor coöperatieve energiegemeenschappen**

Kinheim helpt bewoners om samen hun energie te meten, te delen en slim te sturen. Wat de gemeenschap zelf opwekt, komt eerst ten goede aan de gemeenschap. Het project is begonnen in Beverwijk, samen met ECO Beverwijk.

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

- **Baas in eigen batterij.** Een advies is altijd een advies. De deelnemer kan het op elk moment uitzetten.
- **Nooit slechter af dan alleen.** Meedoen mag een deelnemer nooit geld kosten ten opzichte van niet meedoen.
- **Geen zwarte dozen in de meterkast.** Elke deelnemer kan de software inzien, aanpassen, vervangen en testen.
- **Niemand buitensluiten.** Ook huurders en mensen zonder eigen panelen of batterij kunnen meedoen.

## Repositories

| Repository | Inhoud |
|---|---|
| [`kinheim-p1`](../kinheim-p1) | Firmware en adapters voor het uitlezen van de slimme meter (ESPHome, Raspberry Pi) |
| `contracts` | MQTT-topicboom, API's en berichtformaten *(in opbouw)* |

## Meedoen

Iedereen is welkom: bewoners, vrijwilligers, coöperaties, onderzoekers en bedrijven. Lees eerst [`CONTRIBUTING.md`](CONTRIBUTING.md). Elke commit wordt ondertekend met `git commit -s` (Developer Certificate of Origin). Heb je een vraag of idee, open dan een Discussion. Wil je een concrete taak oppakken, kijk dan naar issues met het label `good first issue`.

## Licentie

Kinheim valt onder de **GNU AGPL-3.0-only**, met aanvullende voorwaarden in [`NOTICE.md`](NOTICE.md). Iedereen mag de software gebruiken, aanpassen en er diensten mee aanbieden, ook commercieel. Wie de software aanpast en verspreidt of als dienst aanbiedt, of adapters ontwikkelt, deelt de broncode onder dezelfde voorwaarden.

De naam "Kinheim" valt onder het merkbeleid in [`TRADEMARKS.md`](TRADEMARKS.md).

Oorspronkelijk ontworpen door Fred de Borst · contact: freddeborst@ecobeverwijk.nl

---
*README v0.1.1 · december 2026*
