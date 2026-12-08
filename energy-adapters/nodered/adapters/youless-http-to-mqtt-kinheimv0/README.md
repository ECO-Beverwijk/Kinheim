# youless-http-to-mqtt-kinheimv0

Reads a **YouLess** dongle on the P1 port of a smart meter over HTTP and publishes the meter readings over **MQTT** to ECO-Kinheim.

The message on topic `energy` is **identical** to the one the original *P1-YouLess* flow sent, so consumers notice no change.

```
[youless-http-reader] ──MeterReading──► [mqtt-kinheimv0-writer] ──► MQTT "energy"
                                   └──► [mqtt-json-writer] (disabled) ──► MQTT "energy-v1/demo0001/mtr01/meterreading"
```

Technical details: [DOCUMENTATION.md](DOCUMENTATION.md).

## Quick install (new site)

1. Download **[`nodered/dist/youless-http-to-mqtt-kinheimv0.json`](../../dist/youless-http-to-mqtt-kinheimv0.json)** (or from the project website). It contains only this adapter, the settings page and the broker connection.
2. Node-RED: menu → *Import* → select the file → *Import* (if nodes already exist: *Replace*) → *Deploy*.
3. Open `http://<node-red>:1880/energy-adapters`, fill in the MQTT broker, the YouLess address, site ID and meter ID, and *Save*.

Nothing is sent until the site ID is set. The steps below are for replacing an existing ECO-Kinheim flow.

## Install (replacing an existing ECO-Kinheim flow)

1. **Back up** the current flow: tab *P1-YouLess* → menu → *Export* → *Download*.
2. If you imported the earlier Dutch version of this adapter, delete its tab and its three subflows first (*Info* sidebar → *Subflows*). The English version uses the same node IDs and different setting names.
3. Menu → *Import* → `nodered/dist/all-adapters.json` (the ECO-Kinheim site set). Untick **HiveMQ-Kinheim** and its TLS config so the existing broker node is used.
4. **Disable the original tab *P1-YouLess*** (double-click the tab → switch *Enabled* off). Never run both: readings would arrive twice.
5. *Deploy* and check:
   - **YouLess demo0001** shows a green status with the meter reading and time;
   - **ECO-Kinheim (energy)** shows a green status "to energy";
   - the consumer receives the message as before.

To test without waiting 5 minutes, click the inject node **read now (test)**. Enable the debug node **show MeterReading** to see the contract message.

## Settings

> **Settings page.** Broker address and credentials, the YouLess address, site ID and meter ID can also be entered on the Node-RED settings page `http://<node-red>:1880/energy-adapters` (see [nodered/README.md](../../README.md#settings-page)). Values on the page take precedence; empty fields fall back to the settings below. This adapter's `ADAPTER_ID` is `youless-demo0001`.

Double-click a subflow node in the tab to change its settings for this site.

**YouLess demo0001** (`youless-http-reader`)

| Setting | Default | Meaning |
| --- | --- | --- |
| `DEVICE_URL` | `http://192.0.2.11` | YouLess address, without `/e` |
| `INTERVAL_MIN` | `5` | Minutes between readings, aligned to the clock (:00, :05, …) |
| `READ_ON_START` | `true` | Read once right after deploy |
| `SITE_ID` | `demo0001` | Site in the message |
| `METER_ID` | `mtr01` | Meter in the message |

**ECO-Kinheim (energy)** (`mqtt-kinheimv0-writer`)

| Setting | Default | Meaning |
| --- | --- | --- |
| `MQTT_TOPIC` | `energy` | Topic for the production format |
| `MQTT_QOS` | `2` | As in production |
| `JITTER_MIN_S` / `JITTER_MAX_S` | `1` / `5` | Random wait so not all sites publish at once |

**MeterReading (disabled)** (`mqtt-json-writer`)

| Setting | Default | Meaning |
| --- | --- | --- |
| `TOPIC_PREFIX` | `energy-v1` | Topic becomes `<prefix>/<siteId>/<meterId>/meterreading` |
| `MQTT_QOS` | `1` | As in the guidelines |

## Adding a site

Copy the tab, or only the two subflow nodes, and change `DEVICE_URL`, `SITE_ID` and `METER_ID`. The subflows themselves do not change.

## Migrating to the MeterReading format

1. Enable **MeterReading (disabled)** and deploy. Both formats are now published.
2. Move consumers to `energy-v1/<siteId>/<meterId>/meterreading`.
3. Disable **ECO-Kinheim (energy)**.

## Recommended broker changes (not done automatically)

The export leaves the broker node unchanged so importing never alters the production connection. Double-click **HiveMQ-Kinheim** to improve:

- **Client ID**: left empty in the download, so Node-RED generates one. If you set it yourself: if two Node-RED instances use the same ID, the broker keeps disconnecting them. Use one ID per instance, e.g. `kinheim-demo0001`.
- **Credentials**: fill them in on the broker node's *Security* tab. Node-RED stores them encrypted in `flows_cred.json`; set your own `credentialSecret` in `settings.js`.
- **Status (Birth / Close / Will)**: topic `energy-v1/demo0001/status`, payload `online` / `offline`, retain on. The broker then shows which site is reachable.

## Known limitations

- No buffer of its own: if the broker connection drops, a reading can be lost. The next reading (5 minutes later) carries the new meter reading, so no energy is missing, only an intermediate point.
- That the YouLess `pwr` value is negative when exporting is an assumption; check it at a home with solar panels. The production format does not use `pwr`, so `energy` is not affected.
- The original test group (manual GET on `/a`, `/d`, `/e`) is not included. Use the inject and debug nodes in the tab, or open `http://192.0.2.11/e` in a browser.
