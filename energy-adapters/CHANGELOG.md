# Changelog

All notable changes, newest first. Versions follow `MAJOR.MINOR.PATCH`; contract versions are separate (`contracts/<name>/v<N>`).

## [Unreleased]

### Added

- Python: settings page `http://<pi>:8080` (standard library only, runs on a Pi Zero W) for the meter connection, MQTT broker and password (write-only), site ID, meter ID, serial port and writers; the adapter waits for complete settings and restarts itself when they change.
- Python: three meter connections, chosen on the page: HTTP dongle (`homewizard-http` with mDNS discovery and re-discovery after an IP change, `youless-http`), P1 USB cable, and serial cable on the Pi's GPIO UART (`/dev/serial0`, wiring in the docs).
- Node-RED downloads per adapter in `nodered/dist/`: each holds only its reader, the ECO-Kinheim writer, the settings page and the broker node, with empty site ID and address to fill in on the settings page. Plus `all-adapters.json` (the ECO-Kinheim site set) and `composer.html` to build a custom file in the browser.
- Project website (`site/index.html`, published by `.github/workflows/pages.yml`) with a top-level explainer, one-click downloads and the composer.
- Repository layout per platform with shared `contracts/`, `targets/`, `fixtures/` and `docs/`.
- Shared fixtures (DSMR 5, DSMR 5 with bad CRC, DSMR 2.2, YouLess, HomeWizard, Home Assistant) with expected `MeterReading` and `kinheim-v0` output, used by the Node-RED, ESPHome and Python tests.
- `targets/kinheim-v0`: description and schema of the ECO-Kinheim production message.
- Node-RED: settings page at `/energy-adapters` for the MQTT broker and, per adapter, device address, site ID and meter ID. Readers register themselves; saved broker settings reconnect the broker.
- ESPHome: `p1-serial-to-mqtt-kinheimv0` and `homewizard-http-to-mqtt-kinheimv0` for ESP32, with Wi-Fi through a captive portal and MQTT settings on the module's web page; example module files for Home Assistant.
- Python: package `energy-adapters` with `p1-serial-to-mqtt-kinheimv0` (USB cable or `socket://` network dongle), systemd unit and Docker files.
- GitHub workflows per platform, issue and PR templates.

### Changed

- `nodered/energy-adapters.json` replaced by `nodered/dist/all-adapters.json`; `build.py` now builds all downloads.
- `contracts/MeterReading.schema.json` moved to `contracts/meterreading/v1.schema.json`.
- Node-RED sources split into `src/parsers`, `readers`, `writers`, `shared`, `settings`.
- ESPHome files split into `adapters/`, `packages/`, `docs/`.

## Node-RED adapters 1.0.0

- `youless-http-to-mqtt-kinheimv0`, `homewizard-http-to-mqtt-kinheimv0`, `homeassistant-ws-to-mqtt-kinheimv0`, `p1-serial-to-mqtt-kinheimv0`, replacing the original flows *P1-YouLess*, *P1-HomeWizard* and *Serial FTDI in*.
