# homeassistant-ws-to-mqtt-kinheimv0

Takes P1 smart meter readings from a **Home Assistant** instance that Node-RED is connected to, and publishes them over **MQTT** to ECO-Kinheim.

The readings arrive in Node-RED through the Home Assistant nodes (`node-red-contrib-home-assistant-websocket`). The adapter adds a new reader and reuses both existing writers.

```
[HA events: state] ──states──► [homeassistant-ws-reader] ──MeterReading──► [mqtt-kinheimv0-writer] (disabled) ──► MQTT "energy"
                                         ▲                            └──► [mqtt-json-writer] (disabled)
                                     clock: one snapshot every 5 min
```

> **Both writers are disabled on import.** This is a new site. Check the readings first (see *Install*), then enable **ECO-Kinheim (energy)**.

Technical details: [DOCUMENTATION.md](DOCUMENTATION.md).

## How it works in short

Home Assistant sends every change of every P1 entity separately, often every few seconds. The reader keeps the **latest value** of each configured entity. Every 5 minutes (at :00, :05, …) it combines them into **one** `MeterReading` snapshot, the same as the other adapters send.

It sends nothing when:

- a required entity is `unavailable`, `unknown` or has never been received;
- an entity has a unit it does not know;
- Home Assistant sent nothing at all for 15 minutes (`MAX_SILENCE_MIN`), so old values are never re-sent as new.

## Requirements

- Node-RED connected to Home Assistant through **node-red-contrib-home-assistant-websocket** (included in the Home Assistant Node-RED add-on), with a working server config node.
- A P1 meter integration in Home Assistant, e.g. *DSMR Smart Meter* (P1 cable) or *HomeWizard Energy*.

## Quick install (new site)

1. Download **[`nodered/dist/homeassistant-ws-to-mqtt-kinheimv0.json`](../../dist/homeassistant-ws-to-mqtt-kinheimv0.json)** (or from the project website). It contains only this adapter, the settings page and the broker connection.
2. Node-RED: menu → *Import* → select the file → *Import* (if nodes already exist: *Replace*) → *Deploy*.
3. Open `http://<node-red>:1880/energy-adapters`, fill in the MQTT broker, site ID and meter ID, and *Save*.
4. Check the entity IDs on the reader node, and wire an *events: state* node into it (see *Install* below, steps 1, 4 and 5).

Nothing is sent until the site ID is set. The steps below are for replacing an existing ECO-Kinheim flow.

## Install (replacing an existing ECO-Kinheim flow)

1. **Find your entity IDs** in Home Assistant: *Developer tools* → *States*, filter on `energy` and `power`. You need four meter readings (import and export, tariff 1 and 2). Power and gas are optional.
2. In Node-RED: menu → *Import* → `nodered/dist/all-adapters.json` (the ECO-Kinheim site set). Untick **HiveMQ-Kinheim** and its TLS config; choose *Replace* for subflows that already exist.
3. Open the tab **homeassistant-ws-to-mqtt-kinheimv0** and double-click **Home Assistant demo0003**. Fill in your entity IDs, `SITE_ID` and `METER_ID`.
4. **Add an events: state node** from the Home Assistant palette and set it up:
   - *Server*: your Home Assistant server;
   - *Entity*: the P1 entities. Use one node per entity, or one node with a filter that matches all of them (e.g. a regex or substring on `electricity_meter`);
   - **Output on connect**: on. Without it the reader only knows a value after it changes, which for the night tariff can take hours.
5. Wire the events: state node(s) into **Home Assistant demo0003**, or into a *link out* node pointing to the link-in node **to homeassistant-ws-reader**.
6. *Deploy*. Wait for the next 5-minute mark or click **snapshot now (test)**. Enable the debug node **show MeterReading** and compare the values with Home Assistant.
7. When the values are right: double-click **ECO-Kinheim (energy)** → *Enabled* → *Deploy*.

Messages for entities that are not configured are ignored, so a broad events: state node does no harm.

## Settings

> **Settings page.** Broker address and credentials, site ID and meter ID can also be entered on the Node-RED settings page `http://<node-red>:1880/energy-adapters` (see [nodered/README.md](../../README.md#settings-page)). Values on the page take precedence; empty fields fall back to the settings below. This adapter's `ADAPTER_ID` is `homeassistant-demo0003`.

**Home Assistant demo0003** (`homeassistant-ws-reader`)

| Setting | Default | Meaning |
| --- | --- | --- |
| `ENTITY_IMPORT_T1` | `sensor.electricity_meter_energy_consumption_tarif_1` | Import, tariff 1 (low). Required |
| `ENTITY_IMPORT_T2` | `sensor.electricity_meter_energy_consumption_tarif_2` | Import, tariff 2 (normal). Required |
| `ENTITY_EXPORT_T1` | `sensor.electricity_meter_energy_production_tarif_1` | Export, tariff 1 (low). Required |
| `ENTITY_EXPORT_T2` | `sensor.electricity_meter_energy_production_tarif_2` | Export, tariff 2 (normal). Required |
| `ENTITY_POWER_NET` | empty | One signed power entity (negative = export). Use this **or** the next two |
| `ENTITY_POWER_IMPORT` | `sensor.electricity_meter_power_consumption` | Power import. Optional |
| `ENTITY_POWER_EXPORT` | `sensor.electricity_meter_power_production` | Power export. Optional |
| `ENTITY_GAS` | `sensor.gas_meter_gas_consumption` | Gas meter reading. Optional |
| `INTERVAL_MIN` | `5` | Minutes between snapshots, aligned to the clock |
| `READ_ON_START` | `false` | Snapshot right after deploy. Off by default: right after a restart not all values have arrived yet |
| `MAX_SILENCE_MIN` | `15` | No snapshot if Home Assistant sent nothing for this long. `0` = off |
| `SITE_ID` | `demo0003` | Site in the message; replace with the real site ID |
| `METER_ID` | `mtr01` | Meter in the message |

The defaults are typical names from the DSMR integration. Your names may differ; always check them in Home Assistant. With the HomeWizard integration the names usually contain `energy_import_tariff_1` etc. and power is one signed entity (use `ENTITY_POWER_NET`).

Supported units: energy `kWh`, `Wh`, `MWh`; power `W`, `kW`; gas `m³`. Values are converted to kWh and W.

**ECO-Kinheim (energy)** and **MeterReading (disabled)**: the same writers and settings as in the [YouLess adapter](../youless-http-to-mqtt-kinheimv0/README.md#settings).

## Known limitations

- The snapshot holds the latest values Home Assistant reported, not a reading taken at exactly that moment. With a P1 meter updating every few seconds the difference is negligible.
- If your entities only report every few minutes and power is not configured, lower activity can trigger `MAX_SILENCE_MIN`. Configure a power entity or raise the setting.
- No buffer of its own in the writer; see the YouLess adapter.
