<!--
SPDX-License-Identifier: AGPL-3.0-only
SPDX-FileCopyrightText: 2026 Fred de Borst and contributors
-->

# pages - de Kinheim-website

De workflow [`.github/workflows/pages.yml`](../.github/workflows/pages.yml) publiceert bij elke push naar `main` één website op **https://eco-beverwijk.github.io/kinheim/**. Elk onderdeel krijgt daar een eigen pad:

| Pad | Bron |
|---|---|
| `/kinheim/` | [`pages/index.html`](index.html), de startpagina |
| `/kinheim/energy-adapters/` | [`energy-adapters/site/`](../energy-adapters/site/) |

## Een eigen pagina toevoegen

1. Zorg dat je onderdeel zijn site bouwt in een map die je als argument meekrijgt, met alleen relatieve links (dan werkt hij onder elk pad).
2. Voeg in `pages.yml` een stap toe die naar `_site/<jouw-map>/` bouwt of kopieert, en zet `<jouw-map>/**` bij `paths`.
3. Voeg een kaart toe aan `pages/index.html`.

Eenmalig, door een beheerder: *Settings → Pages → Source: GitHub Actions*.
