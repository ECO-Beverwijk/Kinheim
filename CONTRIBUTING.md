<!--
SPDX-License-Identifier: AGPL-3.0-only
SPDX-FileCopyrightText: 2026 Fred de Borst and contributors
-->

# CONTRIBUTING - Bijdragen aan Kinheim *(werknaam)*

Fijn dat je wilt meedoen. Iedereen is welkom: bewoners, vrijwilligers, coöperaties, onderzoekers en bedrijven. Dit bestand legt uit hoe je bijdraagt, onder welke voorwaarden, en hoe je met de naam van het project omgaat.

"Kinheim" is een voorlopige werknaam; de naam "VPP De Afstemming" wordt serieus overwogen. Een naamswijziging verandert niets aan deze afspraken of aan de licentie van je bijdrage.

## Hoe je bijdraagt

- **Vraag of idee?** Open een Discussion.
- **Iets oppakken?** Kijk naar issues met het label `good first issue`, en laat in het issue weten dat je ermee bezig bent.
- **Code of documentatie wijzigen?** Maak een fork, werk in een eigen branch en open een pull request. Beschrijf wat je verandert en waarom.
- **Elke component heeft eigen documentatie.** Werk die bij in dezelfde pull request als je code.
- **De MQTT-topicstructuur, API's en berichtformaten** worden apart beheerd in `contracts`. Stel wijzigingen daarop eerst voor in een Discussion of issue voordat je code schrijft die ervan afhangt.

## Licentie van je bijdrage

Het project valt onder de **GNU AGPL-3.0-only**, met de aanvullende voorwaarden in [`NOTICE.md`](NOTICE.md). De volledige tekst staat in [`LICENSE`](LICENSE).

Door bij te dragen geef je je werk vrij onder dezelfde licentie en dezelfde voorwaarden als de rest van het project. Daarbij horen ook:

- de naamsvermelding "Original architecture and initiative: Fred de Borst" (artikel 7(b));
- de bepaling dat de licentie geen recht geeft op de projectnamen "Kinheim", "De Afstemming" en "VPP De Afstemming" (artikel 7(e));
- de regeling voor latere versies van de AGPL (artikel 14): de rechthebbende uit `NOTICE.md` mag als proxy beslissen of een latere versie van de AGPL ook voor jouw bijdrage mag worden gebruikt.

Draag alleen werk bij dat je zelf hebt gemaakt, of waarvan je zeker weet dat het onder een licentie valt die met de AGPL-3.0 samengaat. Vermeld dan de herkomst en de licentie in je pull request.

## Jouw auteursrecht

- **Je auteursrecht blijft van jou.** Je geeft een licentie onder de AGPL, je draagt je auteursrecht niet over.
- **De overdracht aan ECO Beverwijk gaat niet over jouw werk.** Fred de Borst draagt alleen zijn eigen rechten over aan de Coöperatieve vereniging Energiecoöperatie Beverwijk (ECO Beverwijk); zie `NOTICE.md`.
- **Overdracht van jouw auteursrecht kan alleen met een akte die jij zelf tekent.** De DCO-ondertekening hieronder is dat niet. Vraagt het project je ooit om zo'n overdracht, dan gebeurt dat apart en is meedoen vrijwillig.

## Ondertekenen met de DCO

Elke commit wordt ondertekend volgens het [Developer Certificate of Origin](https://developercertificate.org/) (DCO):

```bash
git commit -s -m "Korte beschrijving van je wijziging"
```

Daarmee komt er een regel `Signed-off-by: Naam <e-mail>` onder je commit. Met die regel verklaar je dat je het recht hebt om de bijdrage te delen, en dat je haar deelt onder de licentie en de voorwaarden van dit project. Gebruik je echte naam of een naam waaronder je bekend bent. Pull requests met commits zonder ondertekening worden niet samengevoegd.

Vergeten? Herstel de laatste commit met `git commit --amend -s`, of meerdere commits met `git rebase --signoff main`.

## Bestandskoppen

Zet bovenaan elk nieuw bronbestand een SPDX-kop, in de commentaarstijl van die taal:

```
SPDX-License-Identifier: AGPL-3.0-only
SPDX-FileCopyrightText: 2026 Fred de Borst and contributors
See NOTICE.md for additional terms.
```

Verwijder of wijzig nooit bestaande copyright-, licentie- of naamsvermeldingen, en laat `NOTICE.md` intact. Pas je een bestaand bestand flink aan, dan mag je jezelf toevoegen, bijvoorbeeld met een extra regel `SPDX-FileCopyrightText: 2026 Jouw Naam`. Na de overdracht passen de beheerders de bestaande koppen aan; doe dat niet zelf.

Toont software een "Over"-scherm of een andere plek met juridische vermeldingen, dan moet daar de naamsvermelding uit `NOTICE.md` en een verwijzing naar de licentie in staan.

## De projectnamen

De code is vrij, de namen niet. De AGPL geeft geen recht om "Kinheim", "De Afstemming" of "VPP De Afstemming" te gebruiken. Wat wel en niet mag, staat in [`TRADEMARKS.md`](TRADEMARKS.md); bij twijfel geldt dat bestand.

Voor bijdragers betekent dit:

- **Bijdragen geeft geen recht op een projectnaam.** Ook niet als je veel hebt bijgedragen of een eigen component onderhoudt.
- **Werk je binnen het project,** dan gebruik je de namen zoals het project dat doet, bijvoorbeeld in repositories als `kinheim-p1`. Een nieuwe repository of component met een projectnaam erin stel je eerst voor in een Discussion. Bij een naamswijziging kunnen repositories een nieuwe naam krijgen.
- **Maak je een eigen fork of afgeleide versie** die je buiten het project verspreidt of als dienst aanbiedt, geef die dan een eigen naam en een eigen logo. Je mag feitelijk vermelden dat je versie gebaseerd is op dit project, zolang niet de indruk ontstaat dat het project of ECO Beverwijk je versie steunt of controleert. De naamsvermelding uit `NOTICE.md` blijft daarbij verplicht.
- **Registreer geen projectnaam zelf,** dus geen merk, handelsnaam, domeinnaam of account op een sociaal platform met een projectnaam erin.
- **Wil je een projectnaam gebruiken** voor een product, dienst, evenement of publicatie, vraag dan eerst toestemming via freddeborst@ecobeverwijk.nl.

## Adapters en eigen componenten

Een adapter of component die alleen via MQTT of de API's met het project praat, is meestal een apart werk; de AGPL alleen verplicht je dan niet om de broncode te delen. Daarom geldt:

- **Alles wat je hier bijdraagt,** is open en valt onder de AGPL-3.0-only.
- **Werk je voor een aangesloten energiegemeenschap of als leverancier met een merklicentie,** dan geldt de terugdeelplicht uit je overeenkomst: publiceren onder de AGPL-3.0-only en aanbieden aan de hoofdrepository.
- **Voor iedereen** geldt de erecode: wat je maakt om met het project samen te werken, deel je terug.

Zie [`TERUGDELEN.md`](TERUGDELEN.md). Zo blijft de belofte "geen zwarte dozen in de meterkast" waar.

## Omgangsvormen

We werken samen als buren. Wees vriendelijk, ga ervan uit dat de ander het goed bedoelt, en houd discussies inhoudelijk. Wie dat niet doet, kan van de samenwerking worden uitgesloten.

---

*CONTRIBUTING.md v0.3 · december 2026*
