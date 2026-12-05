# Kinheim

**Open-source virtual power plant voor coöperatieve energiegemeenschappen**

Kinheim helpt bewoners om samen hun energie te meten, te delen en slim te sturen. Wat de gemeenschap zelf opwekt, komt eerst ten goede aan de gemeenschap. Het project is begonnen in Beverwijk, samen met ECO Beverwijk.

## Wat het doet

Kinheim is gebouwd als een ketting van kleine, losse microservices:

1. **Meten**: een P1-adapter leest de slimme meter uit en vertuurt de data via MQTT naar de centrale server.
2. **Valideren**: Node-RED-flows controleren en bewerken de metingen voor opslag in de database.
3. **Opslaan**: InfluxDB bewaart de tijdreeksen.
4. **Analyseren**: de gemeenschap rekent kwartiergelijktijdigheid uit en zoekt naar kansen om te optimaliseren.
5. **Terugkoppelen**: adviezen gaan via MQTT terug naar deelnemers en hun batterijen.

Elke schakel staat in een eigen repository met eigen documentatie. Alle services gebruiken dezelfde MQTT-topicstructuur en dezelfde API's. Die afspraken worden apart en zorgvuldig beheerd.

## Meedoen

Iedereen is welkom: bewoners, vrijwilligers, coöperaties, onderzoekers en bedrijven. Wil je een concrete taak oppakken, kijk dan naar issues met het label `good first issue`.

## Licentie

Kinheim valt onder de **GNU AGPL-3.0-only**, met aanvullende voorwaarden in [`NOTICE`](NOTICE). Iedereen mag de software gebruiken, aanpassen en er diensten mee aanbieden, ook commercieel. 
Wie de software aanpast en verspreidt of als dienst aanbiedt, of adapters ontwikkelt deelt de broncode onder dezelfde voorwaarden.

Oorspronkelijk ontworpen door Fred de Borst · contact: freddeborst@ecobeverwijk.nl

---
*README v0.1 · december 2026*
