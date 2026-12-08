# p1-serial-to-mqtt-kinheimv0

Reads a smart meter directly through a **P1 USB cable** (e.g. on a Raspberry Pi Zero) and publishes the meter readings over **MQTT** to ECO-Kinheim.

It reuses the same writer as the other adapters (`mqtt-kinheimv0-writer`). New are the reader `p1-telegram-reader` and the shared parser `dsmr-telegram-parser`, which a future network-dongle adapter can reuse.

```
[serial in /dev/ttyUSB0] ──raw P1──► [p1-telegram-reader] ──MeterReading──► [mqtt-kinheimv0-writer] (disabled) ──► MQTT "energy"
[tcp in] (alternative, disabled) ──┘          │                        └──► [mqtt-json-writer] (disabled)
                                              └── output 2: every telegram (diagnostics)
```

> **The writer is disabled on import.** In the original *Serial FTDI in* flow the MQTT output node was disabled, so site `demo0004` was not publishing. The adapter keeps it that way. Enable **ECO-Kinheim (energy)** when you want it live.

Technical details: [DOCUMENTATION.md](DOCUMENTATION.md).

## What changed compared to the original flow

- **5-minute interval** instead of 15, as noted in the original flow ("OMBOUWEN NAAR 5 MIN INTERVALLEN"). Configurable with `INTERVAL_MIN`.
- **CRC check**: damaged telegrams (read errors on the cable) are dropped instead of sent.
- Telegrams that arrive in pieces are put back together.
- A missing meter reading means nothing is sent (the original sent `null`).
- Site ID is a setting on the reader instead of a flow variable set by an inject node.
- The "all data, every telegram" group is replaced by the reader's second output **diagnostics**.

## Requirements

- `node-red-node-serialport` installed (the original flow used version 2.0.3).
- The Node-RED user may read the serial port (on a Raspberry Pi usually: member of the `dialout` group).

## Quick install (new site)

1. Download **[`nodered/dist/p1-serial-to-mqtt-kinheimv0.json`](../../dist/p1-serial-to-mqtt-kinheimv0.json)** (or from the project website). It contains only this adapter, the settings page and the broker connection.
2. Node-RED: menu → *Import* → select the file → *Import* (if nodes already exist: *Replace*) → *Deploy*.
3. Open `http://<node-red>:1880/energy-adapters`, fill in the MQTT broker, site ID and meter ID, and *Save*.
4. Check the serial port (double-click *P1 USB cable*); `node-red-node-serialport` must be installed.

Nothing is sent until the site ID is set. The steps below are for replacing an existing ECO-Kinheim flow.

## Install (replacing an existing ECO-Kinheim flow)

1. **Back up** the current flow: tab *Serial FTDI in* → menu → *Export* → *Download*.
2. Menu → *Import* → `nodered/dist/all-adapters.json` (the ECO-Kinheim site set). Untick **HiveMQ-Kinheim**, its TLS config and the existing **serial port** config node (`/dev/ttyUSB0`) so the existing ones are used. Choose *Replace* for subflows that already exist. On this Pi you only need the tab **p1-serial-to-mqtt-kinheimv0**; you can delete the other adapter tabs after import.
3. **Disable the original tab *Serial FTDI in*** (double-click the tab → switch *Enabled* off). Only one node can open `/dev/ttyUSB0` at a time.
4. *Deploy*. **P1 demo0004** should show a green status with the meter time, updating every 1 to 10 seconds.
5. Enable the debug node **show MeterReading** and wait for the next 5-minute mark. Enable **diagnostics: every telegram** to see all values of every telegram.
6. To go live: double-click **ECO-Kinheim (energy)** → *Enabled* → *Deploy*.

### Network dongle instead of a cable

Disable **P1 USB cable**, enable **P1 network dongle (TCP, alternative)**, set its host and port, and deploy. The reader does not care where the data comes from. Never enable both.

## Settings

> **Settings page.** Broker address and credentials, site ID and meter ID can also be entered on the Node-RED settings page `http://<node-red>:1880/energy-adapters` (see [nodered/README.md](../../README.md#settings-page)). Values on the page take precedence; empty fields fall back to the settings below. This adapter's `ADAPTER_ID` is `p1-demo0004`.

**P1 demo0004** (`p1-telegram-reader`)

| Setting | Default | Meaning |
| --- | --- | --- |
| `INTERVAL_MIN` | `5` | Minutes between readings, aligned to the meter clock (:00, :05, …). Use `15` for the original behaviour |
| `TOLERANCE_S` | `5` | How far from the boundary a telegram may be. Keep at least 5 for DSMR 4 meters (one telegram per 10 s) |
| `SITE_ID` | `demo0004` | Site in the message |
| `METER_ID` | `mtr01` | Meter in the message |

**Serial port** (config node, unchanged): `/dev/ttyUSB0`, 115200 baud, 8N1, split on `!`. These are the settings for DSMR 4 and 5 meters. Old DSMR 2.2 / 3.0 meters use 9600 baud, 7E1.

**ECO-Kinheim (energy)** and **MeterReading (disabled)**: the same writers and settings as in the [YouLess adapter](../youless-http-to-mqtt-kinheimv0/README.md#settings).

## Notes on the original flow

- The group *P1 – alle data, elk telegram* had the **HomeWizard telegram** input enabled, polling `http://192.0.2.2/api/v1/telegram` **every second**, while its comment said the serial input was on. If that tab is still running somewhere, it keeps polling the HomeWizard meter. Disabling the original tab stops it.
- The original contained two serial port config nodes for the same `/dev/ttyUSB0`. The adapter uses only the first.

## Known limitations

- **Belgian meters:** tariff 1 is the day (peak) tariff and tariff 2 the night tariff, the opposite of the Netherlands. The reader maps OBIS codes as-is (`1.8.1` → T1), so on a Belgian meter `imp_low_kwh` would hold the peak reading.
- If the cable is unplugged, nothing is sent and the status keeps showing the last meter time. Check the status to see whether telegrams still arrive.
- No buffer of its own in the writer; see the YouLess adapter.
