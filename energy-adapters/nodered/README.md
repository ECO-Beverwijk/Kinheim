# Node-RED energy adapters

## Download

Pick **one file** for the meter connection you have. Each holds only that adapter, the settings page and the broker connection.

| Your meter connection | File | Docs |
| --- | --- | --- |
| YouLess dongle | [`dist/youless-http-to-mqtt-kinheimv0.json`](dist/youless-http-to-mqtt-kinheimv0.json) | [README](adapters/youless-http-to-mqtt-kinheimv0/README.md) |
| HomeWizard Wi-Fi P1 meter | [`dist/homewizard-http-to-mqtt-kinheimv0.json`](dist/homewizard-http-to-mqtt-kinheimv0.json) | [README](adapters/homewizard-http-to-mqtt-kinheimv0/README.md) |
| P1 USB cable (or network dongle) | [`dist/p1-serial-to-mqtt-kinheimv0.json`](dist/p1-serial-to-mqtt-kinheimv0.json) | [README](adapters/p1-serial-to-mqtt-kinheimv0/README.md) |
| Meter entities in Home Assistant | [`dist/homeassistant-ws-to-mqtt-kinheimv0.json`](dist/homeassistant-ws-to-mqtt-kinheimv0.json) | [README](adapters/homeassistant-ws-to-mqtt-kinheimv0/README.md) |

On GitHub, open the file and click *Download raw file*. The project website offers the same files as one-click downloads.

- **Combinations, the MeterReading JSON writer, or values filled in beforehand:** open [`dist/composer.html`](dist/composer.html) (on the website, or download it and open it in a browser). Tick a meter connection and destinations, and download one file.
- **Everything, with the tabs of the current ECO-Kinheim sites:** [`dist/all-adapters.json`](dist/all-adapters.json), in the repository only (not on the website). For maintainers.

### Then

1. Node-RED: menu → *Import* → select the file → *Import*. If Node-RED says some nodes already exist (you imported another adapter before), choose **Replace**.
2. *Deploy*.
3. Open `http://<node-red>:1880/energy-adapters`, fill in the MQTT broker, site ID, meter ID and (YouLess, HomeWizard) the device address, *Save*.

Nothing is sent until a site ID is set. A second meter of the same kind: copy the adapter tab in the editor and give its reader node another `ADAPTER_ID`, rather than importing the file again.

### Why separate files, when the source has each part only once

Every reader and writer exists **once** in `src/`. `build.py` assembles the downloads from those parts, so the bundles repeat parts, but only in generated files: a fix in `src/` reaches every bundle at the next build, and CI fails if `dist/` is out of date. The shared parts (writers, settings page, broker node) have the same node IDs in every bundle, which is why importing a second bundle asks to *Replace* them rather than creating copies.

## Settings page

Every bundle includes a small settings page:

**`http://<node-red>:1880/energy-adapters`**

| Section | Fields |
| --- | --- |
| MQTT broker | host, port, TLS on/off, username, password, client ID |
| per adapter | device address (HTTP readers), site ID, meter ID |

- **Adapters appear by themselves.** Every reader registers itself when it runs, under its `ADAPTER_ID`. A copied adapter tab gets its own section once you give it its own `ADAPTER_ID` (double-click the reader node).
- **Empty means "use the subflow setting".** An empty adapter field falls back to the setting on the reader node, shown in grey as a hint. So the page is optional: everything keeps working with only the editor settings.
- **The password is write-only.** It is never sent back to the browser. Leave the field empty to keep it; tick *Remove the saved password* to delete it.
- **Broker changes apply immediately.** After saving, the broker node reconnects with the new settings (Node-RED's dynamic MQTT control, `msg.action = "connect"`). After a restart the saved broker settings are applied again, 3 seconds after start. An empty host means the broker node's own settings are used.
- Values are checked before anything is saved: host names, ports 1–65535, URLs starting with `http://` or `https://`, IDs of letters, digits, `-` and `_`.

Settings per reader that are **not** on the page (they change rarely and belong to the installation): interval, tolerance, Home Assistant entity IDs, the serial port. Set those on the reader node in the editor.

### Two things to set up once

**1. Protect the page.** Anyone who can open it can change where the readings go. In `settings.js`:

```js
httpNodeAuth: { user: "admin", pass: "<bcrypt hash>" },   // node-red admin hash-pw
```

The Home Assistant Node-RED add-on has its own `http_node` login option for this.

**2. Keep the settings after a restart.** The page stores its values in Node-RED's global context. By default that lives in memory only. In `settings.js`:

```js
contextStorage: {
    default: { module: "localfilesystem" }
},
```

The values are then stored in the `context/` folder of the Node-RED user directory. The broker password is stored there as plain text, readable by anyone who can read that folder, the same as the flow files. Keep the Node-RED user directory private.

### Requirements

- Node-RED 3.0 or newer (dynamic MQTT control exists since 2.2).
- Only core nodes; no extra palette modules for the page.

## Build and test

The function code lives in `src/`, not only in the JSON:

```
dist/                    GENERATED downloads: one file per adapter, all-adapters.json, composer.html
composer/composer.html   template of the composer page (build.py adds the parts)
build.py                 builds dist/ from src/
src/
  shared/settings.js     settings-page values for readers (placed in front of every reader)
  shared/reader-*.js     clock and request preparation
  parsers/               dsmr-telegram-parser.js
  readers/               one file per reader
  writers/               one file per writer
  settings/              the settings page: render, save, apply on start
```

```bash
npm test          # unit tests, including the shared fixtures in ../fixtures
npm run build     # rebuild dist/ after changing src/, composer/ or build.py
```
