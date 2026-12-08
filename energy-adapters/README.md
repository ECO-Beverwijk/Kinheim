# energy-adapters

> Part of [Kinheim](../README.md). Licensed under AGPL-3.0-only with the additional terms in [`NOTICE.md`](../NOTICE.md); see [`CONTRIBUTING.md`](../CONTRIBUTING.md) for how to contribute (DCO sign-off, SPDX headers).

**Send your smart meter readings to the ECO-Kinheim energy community.** Small, ready-to-use adapters read your meter every 5 minutes and publish the readings over MQTT. Pick what you already have at home: you only download what you need.

```
your meter  →  adapter  →  ECO-Kinheim
```

## Get started

### 1. What do you have at home?

| You have… | Use | Effort |
| --- | --- | --- |
| **Node-RED** running (Raspberry Pi, server, Home Assistant add-on) | a Node-RED file: import, fill in a web page | 5 minutes |
| **Nothing yet**, and want a small, cheap device | an **ESP32 module** (ESPHome), flashed once, set up from your phone | 30 minutes, about €5 |
| A Raspberry Pi (also a Pi Zero W) or server, **no Node-RED** | the **Python** program, with its own settings page | 15 minutes |

### 2. Node-RED: download the file for your meter

| Your meter connection | Download | Docs |
| --- | --- | --- |
| **YouLess** dongle on the P1 port | [youless-http-to-mqtt-kinheimv0.json](nodered/dist/youless-http-to-mqtt-kinheimv0.json) | [README](nodered/adapters/youless-http-to-mqtt-kinheimv0/README.md) |
| **HomeWizard** Wi-Fi P1 meter | [homewizard-http-to-mqtt-kinheimv0.json](nodered/dist/homewizard-http-to-mqtt-kinheimv0.json) | [README](nodered/adapters/homewizard-http-to-mqtt-kinheimv0/README.md) |
| **P1 USB cable** (or P1 network dongle) | [p1-serial-to-mqtt-kinheimv0.json](nodered/dist/p1-serial-to-mqtt-kinheimv0.json) | [README](nodered/adapters/p1-serial-to-mqtt-kinheimv0/README.md) |
| Meter already in **Home Assistant** | [homeassistant-ws-to-mqtt-kinheimv0.json](nodered/dist/homeassistant-ws-to-mqtt-kinheimv0.json) | [README](nodered/adapters/homeassistant-ws-to-mqtt-kinheimv0/README.md) |

Open the file and click *Download raw file*. Then in Node-RED: menu → **Import** → select the file → **Deploy**, open `http://<node-red>:1880/energy-adapters`, fill in the broker, site ID and meter ID, **Save**. Nothing is sent until the site ID is set.

Need a combination, or your site ID filled in beforehand? The **[composer](nodered/dist/composer.html)** builds one file from what you tick (open it on the project website, or download it and open it in a browser).

### 3. ESP32 module

| Setup | Docs |
| --- | --- |
| Module plugged into the **P1 port** | [README](esphome/docs/p1-serial-to-mqtt-kinheimv0/README.md) |
| Module that reads an existing **HomeWizard** over Wi-Fi | [README](esphome/docs/homewizard-http-to-mqtt-kinheimv0/README.md) |

Flash once from Home Assistant's ESPHome Device Builder: [FLASHING.md](esphome/FLASHING.md). Wi-Fi, broker and passwords are entered on the module itself, never in the firmware.

### 4. Python

Install once, then choose the meter connection on its settings page `http://<pi>:8080`: an **HTTP dongle** (HomeWizard, found automatically, or YouLess), a **P1 USB cable**, or a **serial cable on the Pi's GPIO pins**. [Quick start](python/README.md#quick-start-on-a-raspberry-pi-zero-w).

## Project website

**https://eco-beverwijk.github.io/kinheim/energy-adapters/**: a one-page explainer with one-click downloads and the composer. It is built from `site/` by the Kinheim Pages workflow (`.github/workflows/pages.yml` in the repository root) on every push to `main`. Build it locally with `python3 nodered/build.py && pip install markdown build && python3 site/build.py`.

## How it works

Every adapter has a **reader** that knows your meter and a **writer** that knows where the readings go. They talk through one shared format, the [`MeterReading`](contracts/meterreading/v1.schema.json), so every adapter sends exactly the same [production message](targets/kinheim-v0/README.md), whether it runs in Node-RED, on an ESP32 or in Python.

```mermaid
flowchart LR
    D[Meter<br/>P1 cable, YouLess, HomeWizard,<br/>Home Assistant] --> R[Reader]
    R -- MeterReading --> W1[mqtt-kinheimv0-writer]
    R -- MeterReading --> W2[mqtt-json-writer]
    W1 --> B1[(MQTT: energy)]
    W2 --> B2[(MQTT: energy-v1/...)]
```

| Adapter | Node-RED | ESPHome | Python |
| --- | --- | --- | --- |
| `p1-serial-to-mqtt-kinheimv0` | ✓ | ✓ | ✓ |
| `homewizard-http-to-mqtt-kinheimv0` | ✓ | ✓ | ✓ |
| `youless-http-to-mqtt-kinheimv0` | ✓ | — | ✓ |
| `homeassistant-ws-to-mqtt-kinheimv0` | ✓ | — | — |

## For developers

```
contracts/      MeterReading schema, versioned (meterreading/v1)
targets/        formats owned by others: kinheim-v0
fixtures/       golden test data used by every platform: device data in, expected output
docs/           guidelines, architecture, adding an adapter, security
site/           the project website (GitHub Pages)
nodered/        src/ (one copy of each part), build.py, dist/ (generated downloads), tests, docs
esphome/        adapters/, packages/, examples/, docs/, FLASHING.md
python/         package energy_adapters, config examples, deploy files, tests, docs
(CI lives in the Kinheim root: .github/workflows/energy-adapters.yml)
```

Each reader and writer exists **once** in the source. The Node-RED downloads repeat parts, but they are generated by `nodered/build.py`, and CI fails when they are out of date, so they can never drift apart.

```bash
npm test                 # Node-RED unit tests + shared fixtures (Node.js 18+)
npm run build            # rebuild nodered/dist/ after changing nodered/
npm run test:esphome     # ESPHome C++ helpers + shared fixtures (g++)
npm run test:fixtures    # validate fixtures against the schemas (pip install jsonschema)
cd python && pip install -e ".[dev]" && pytest
```

- Rules for building adapters: [docs/adapter-guidelines.md](docs/adapter-guidelines.md)
- Architecture: [docs/architecture.md](docs/architecture.md)
- Adding an adapter, device or platform: [docs/adding-an-adapter.md](docs/adding-an-adapter.md)
- Credentials and personal data: [docs/security.md](docs/security.md)
- Changes: [CHANGELOG.md](CHANGELOG.md)
