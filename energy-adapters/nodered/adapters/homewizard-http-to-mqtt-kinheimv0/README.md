# homewizard-http-to-mqtt-kinheimv0

Reads a **HomeWizard Wi-Fi P1 meter** over its local API and publishes the meter readings over **MQTT** to ECO-Kinheim.

It reuses the same writer as the YouLess adapter: `mqtt-kinheimv0-writer`. Only the reader is new.

```
[homewizard-http-reader] ──MeterReading──► [mqtt-kinheimv0-writer] (disabled) ──► MQTT "energy"
                                      └──► [mqtt-json-writer] (disabled) ──► MQTT "energy-v1/demo0002/mtr01/meterreading"
```

> **The writer is disabled on import.** In the original *P1-HomeWizard* flow the MQTT output node was disabled, so this site was not publishing. The adapter keeps it that way. Enable **ECO-Kinheim (energy)** when you want site `demo0002` to go live.

Technical details: [DOCUMENTATION.md](DOCUMENTATION.md).

## Before you start

- **Enable the local API** in the HomeWizard Energy app for this meter. Without it the meter does not answer on `/api/v1/data`.
- **Give the meter a fixed IP address.** The original flow had a warning that the meter gets a higher IP address after a reboot. Fix this in the router with a *DHCP reservation* for the meter's MAC address. Then `DEVICE_URL` keeps working. If the address does change, the reader's status turns red with "IP changed?".

## Quick install (new site)

1. Download **[`nodered/dist/homewizard-http-to-mqtt-kinheimv0.json`](../../dist/homewizard-http-to-mqtt-kinheimv0.json)** (or from the project website). It contains only this adapter, the settings page and the broker connection.
2. Node-RED: menu → *Import* → select the file → *Import* (if nodes already exist: *Replace*) → *Deploy*.
3. Open `http://<node-red>:1880/energy-adapters`, fill in the MQTT broker, the HomeWizard address, site ID and meter ID, and *Save*.
4. Make sure the local API is on in the HomeWizard Energy app, and the meter has a fixed IP address.

Nothing is sent until the site ID is set. The steps below are for replacing an existing ECO-Kinheim flow.

## Install (replacing an existing ECO-Kinheim flow)

1. **Back up** the current flow: tab *P1-HomeWizard* → menu → *Export* → *Download*.
2. Menu → *Import* → `nodered/dist/all-adapters.json` (the ECO-Kinheim site set). Untick **HiveMQ-Kinheim** and its TLS config so the existing broker node is used. If the YouLess adapter is already installed, choose *Replace* for the subflows that already exist.
3. **Disable the original tab *P1-HomeWizard*** (double-click the tab → switch *Enabled* off).
4. *Deploy*. **HomeWizard demo0002** should show a green status with the meter reading and time.
5. To go live: double-click **ECO-Kinheim (energy)** → *Enabled* → *Deploy*.

To test without waiting 5 minutes, click **read now (test)** and enable the debug node **show MeterReading**.

## Settings

> **Settings page.** Broker address and credentials, the HomeWizard address, site ID and meter ID can also be entered on the Node-RED settings page `http://<node-red>:1880/energy-adapters` (see [nodered/README.md](../../README.md#settings-page)). Values on the page take precedence; empty fields fall back to the settings below. This adapter's `ADAPTER_ID` is `homewizard-demo0002`.

**HomeWizard demo0002** (`homewizard-http-reader`)

| Setting | Default | Meaning |
| --- | --- | --- |
| `DEVICE_URL` | `http://192.0.2.2` | Meter address, without `/api/v1/data` |
| `INTERVAL_MIN` | `5` | Minutes between readings, aligned to the clock (:00, :05, …) |
| `READ_ON_START` | `true` | Read once right after deploy |
| `SITE_ID` | `demo0002` | Site in the message |
| `METER_ID` | `mtr01` | Meter in the message |

**ECO-Kinheim (energy)** and **MeterReading (disabled)**: the same writers and settings as in the [YouLess adapter](../youless-http-to-mqtt-kinheimv0/README.md#settings).

## Adding a site

Copy the tab, or only the subflow nodes, and change `DEVICE_URL`, `SITE_ID` and `METER_ID`.

## Migrating to the MeterReading format

Same steps as the [YouLess adapter](../youless-http-to-mqtt-kinheimv0/README.md#migrating-to-the-meterreading-format).

## Known limitations

- No buffer of its own: if the broker connection drops, a reading can be lost; the next reading carries the new meter reading.
- Only the local API v1 (`/api/v1/data`) is supported. Newer HomeWizard firmware also offers an API v2 with authentication; that would be a separate reader.
- The original test group (manual GET on `/api`, `/api/v1/data`, `/api/v1/telegram`) is not included. Use the inject and debug nodes in the tab, or open `http://192.0.2.2/api/v1/data` in a browser.
