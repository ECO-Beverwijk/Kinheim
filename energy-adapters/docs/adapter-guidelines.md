# Adapter guidelines: reader → contract → writer

These rules apply to every adapter in this repository, on every platform: Node-RED, Python, ESPHome, Go or anything else. The platform decides the packaging (subflow, module, component), not the structure.

## 1. Principle

Every adapter combines one **reader** and one or more **writers** that talk through a fixed **contract** (`MeterReading`). A new device needs only a new reader; a new target needs only a new writer. All existing combinations then work straight away.

Three rules come first:

1. **Device knowledge lives only in the reader.** Protocols, registers, OBIS codes and device units appear nowhere else.
2. **Target knowledge lives only in the writer.** Topics, endpoints, authentication and serialisation appear nowhere else.
3. **The contract is fixed.** Readers and writers do not know each other; they only know the contract.

## 2. Architecture

```mermaid
flowchart LR
    S[Device<br/>meter, inverter, battery] --> R
    subgraph R[Reader]
      R1[Fetch: serial, HTTP, Modbus] --> R2[Parse with shared parser] --> R3[Convert to W and kWh] --> R4[Validate against schema]
    end
    R -- MeterReading --> T[Optional transform<br/>throttle, aggregate]
    T --> W
    subgraph W[Writer]
      W1[Serialise: JSON, line protocol] --> W2[Send: MQTT, HTTP, DB]
    end
    W --> D[Target<br/>broker, database, API]
```

An adapter is wiring only: it connects one reader to one or more writers and passes them their settings. Optional transform steps (`throttle`, `aggregate-15min`) sit between reader and writer, and take and return a `MeterReading`.

## 3. The contract: MeterReading

`MeterReading` is the only format between reader and writer. It is plain JSON (or the language equivalent: dict, struct, object) and is defined as JSON Schema in [`contracts/meterreading/v1.schema.json`](../contracts/meterreading/v1.schema.json).

```json
{
  "schemaVersion": 1,
  "siteId": "demo0001",
  "meterId": "mtr01",
  "source": "p1-serial",
  "timestamp": "2026-12-08T10:16:00Z",
  "powerImportW": 450,
  "powerExportW": 0,
  "energyImportKWh": 12345.6,
  "energyExportKWh": 2345.1,
  "energyImportT1KWh": 6000.1,
  "energyImportT2KWh": 6345.5,
  "energyExportT1KWh": 1000.0,
  "energyExportT2KWh": 1345.1,
  "phases": { "L1": { "voltageV": 231.2, "currentA": 1.9, "powerW": 450 } },
  "extra": {}
}
```

| Field | Type | Required | Rule |
| --- | --- | --- | --- |
| `schemaVersion` | integer | yes | Increase on a breaking change; new optional fields do not increase it |
| `siteId` | string | no | Location or grid connection, e.g. `demo0001` |
| `meterId` | string | yes | Stable and unique per physical metering point within a site |
| `source` | string | yes | Name of the reader that produced the message |
| `timestamp` | string | yes | ISO 8601 with time zone; time of measurement, not of sending |
| `energyImportKWh` / `energyExportKWh` | number | yes | Cumulative meter reading, never a delta |
| `energyImport/ExportT1KWh`, `…T2KWh` | number | no | Per tariff: T1 = low/off-peak, T2 = normal/peak (DSMR) |
| `powerImportW` / `powerExportW` | number | no | Always positive; direction is in the field name |
| `phases` | object | no | Per phase, only if the device provides it |
| `extra` | object | no | Device-specific values that do not fit the schema (yet), e.g. `gasM3` |

Other kinds of measurement (gas, heat, battery, charger) get separate, related contracts with the same base fields, e.g. `BatteryState` with `stateOfChargePct` and `powerW`.

Fixed rules:

- **Unit in the field name:** `W`, `KWh`, `V`, `A`, `Pct`. Always base units, never kW next to W.
- **Sign convention:** no negative power for export; use separate import and export fields.
- **Missing means omitted:** a field the device does not know is left out, not set to `0` or `null`.
- **No device names in the contract:** no OBIS codes, Modbus registers or brand names outside `source` and `extra`.
- **Versioning:** readers write the highest version they know; writers accept every version up to their own.

## 4. Naming

Names follow the data flow from left to right and never contain the platform; that is the folder or namespace.

| Part | Pattern | Examples |
| --- | --- | --- |
| Reader | `<device>-<transport>-reader` | `youless-http-reader`, `homewizard-http-reader`, `homeassistant-ws-reader` |
| Reader without its own transport | `<device>-<format>-reader` | `p1-telegram-reader` (fed by a serial in or tcp in node in the adapter tab) |
| Parser (shared) | `<format>-parser` | `dsmr-telegram-parser`, `sunspec-parser` |
| Transform (optional) | `<verb>[-<detail>]` | `throttle-10s`, `aggregate-15min`, `filter-changed` |
| Writer | `<transport>-<format>-writer` | `mqtt-json-writer`, `mqtt-kinheimv0-writer`, `influxdb-line-writer` |
| Adapter | `<device>-<transport>-to-<transport>-<format>` | `youless-http-to-mqtt-kinheimv0`, `p1-serial-to-mqtt-json` |
| Contract | `PascalCase` noun | `MeterReading`, `BatteryState`, `ChargerSession` |

Rules:

- **Transport, not network layer:** `http`, `serial`, `modbustcp`, `modbusrtu`, `mqtt`; not `wifi` or `ethernet`.
- **Device class over brand** where the protocol is standardised (`p1`, `sunspec`); brand only for proprietary protocols (`homewizard`, `youless`, `victron`, `shelly`).
- **Leave out the format when it is the default.** If JSON is your only MQTT format, use `mqtt-writer`.
- **Lowercase with hyphens** for components and files; inside code follow the language convention (Python modules `p1_serial_reader.py`, Go packages `p1serial`).
- **Transport outside the reader:** in Node-RED, when the transport node needs a config node that differs per machine (serial port, Home Assistant server), the transport node stays in the adapter tab and feeds the reader's input. The reader is then named after the data it accepts (`p1-telegram-reader`), and the adapter name still says which transport is used (`p1-serial-to-…`).
- **Folder per platform**, with the same inner layout everywhere (see [architecture.md](architecture.md)):

```
contracts/  targets/  fixtures/  docs/                 shared
nodered/    src/{parsers,readers,writers,shared,settings}  adapters/<name>/  test/
esphome/    adapters/  packages/{common,readers,writers}  docs/<name>/  examples/  test/
python/     src/energy_adapters/{contract,parsers,readers,writers,adapters}  docs/<name>/  tests/
```

## 5. Rules for readers

A reader fetches raw data, parses it and outputs only valid `MeterReading` messages.

1. **Separate fetching and parsing.** Fetching (serial, HTTP, Modbus) is transport-specific; parsing the device format sits in a shared parser. `p1-telegram-reader` uses the shared `dsmr-telegram-parser`, so a P1 cable and a network dongle share all parsing code.
2. **Check integrity where the format allows it.** DSMR 4 and newer telegrams carry a CRC16; drop telegrams that fail it.
3. **Normalise in the reader.** Convert to contract units (kW to W, Wh to kWh), apply scale factors (Modbus), split a signed power into import and export.
4. **Validate before output.** A message that does not meet the schema (CRC error, impossible value, missing required field) does not go through. Log it and skip it.
5. **Timestamp of the measurement.** Use the device time if it provides one, otherwise the moment of reading. Always with a time zone.
6. **Poll or listen, not both.** Polling readers (HTTP, Modbus) have a configurable interval with a sensible default; push sources (serial P1, MQTT, websocket) pass on every message. Exception: when a push source delivers values one by one but the contract needs them together (Home Assistant entities), the reader collects the latest values and emits a snapshot per interval, and sends nothing when the source has gone silent.
7. **No knowledge of the target.** A reader does not know whether the message goes to MQTT, a database or a file.
8. **Recover connections itself.** Reconnect with exponential backoff (e.g. 1 s up to 60 s) without crashing the flow or process.

## 6. Rules for writers

A writer takes a `MeterReading`, serialises it to the target format and sends it. Nothing is parsed any more.

1. **Accept only the contract.** Check `schemaVersion`; log and drop an unknown higher version.
2. **No device knowledge.** A writer never expects a field such as `obis` or a register number. Values in `extra` may be passed on but are not relied on.
3. **Serialising is thin.** For MQTT JSON it is `JSON.stringify` plus publish. Other formats (Influx line protocol, CSV, protobuf) are a direct mapping of the contract fields.
4. **Buffer during outages.** Keep a bounded queue (e.g. the last 1,000 messages) when the target is temporarily unreachable, and send in order when it returns.
5. **Idempotent where possible.** Use `meterId` + `timestamp` as key, so a duplicate send does not create a duplicate measurement.

### MQTT conventions

- **Topic layout:** `<prefix>/<siteId>/<meterId>/<contract>`, e.g. `energy-v1/demo0001/mtr01/meterreading`. The prefix is configurable.
- **Payload:** the `MeterReading` object as JSON, unchanged. The internal contract is then also the external contract.
- **QoS 1** for measurements; **retain** only on a separate status topic (`.../status` with `online`/`offline`), never on measurements.
- **Last Will:** set `offline` on the status topic for an unexpected disconnect.
- **Home Assistant discovery** as a separate writer (`mqtt-hadiscovery-writer`), not built into the standard writer.
- **Existing formats** (such as `energy` for ECO-Kinheim) get their own writer (`mqtt-kinheimv0-writer`), so readers never need to know about them.

## 7. Configuration, error handling and testing

### Configuration

- **Nothing hard-coded.** Port, baud rate, IP address, interval, `siteId`, `meterId`, broker and topic prefix are settings.
- **Each platform its own way:** Node-RED the settings page `/energy-adapters` (site ID, meter ID, device address, broker) with subflow properties as fallback; Python a YAML/TOML file plus environment variables; ESPHome `substitutions` for build settings and a settings web page for site settings and credentials; Python a settings page (`:8080`) with the YAML config file as fallback; Go flags or environment variables.
- **Credentials on devices:** on modules that are handed out (ESPHome), Wi-Fi and broker credentials are entered on the device after flashing and are write-only; the firmware contains no operational secrets.
- **Secrets separate.** Passwords and tokens via environment variables or the platform's credential store, never in a flow export or the repository.
- **Sensible defaults.** A P1 reader on `/dev/ttyUSB0`, 115200 baud, 8N1 should work without extra settings.
- **Fixed IP addresses** for network devices, via a DHCP reservation in the router.

### Error handling and logging

- An error in one message never stops the stream; log and continue.
- Log levels: `error` for connection loss that does not recover, `warn` for invalid messages, `info` for (re)connecting, `debug` for raw data.
- Readers and writers keep counters: messages in, out, invalid, send errors. Optionally publish them as an `AdapterHealth` message.
- Make status visible: in Node-RED with `node.status()` (green/yellow/red), elsewhere via a health endpoint or status topic.

### Testing

- **Readers:** test with recorded raw data (real P1 telegrams, API responses, Modbus dumps) as fixtures; the result must be a valid `MeterReading`.
- **Writers:** feed fixed `MeterReading` examples and check the exact output (topic, payload).
- **Shared fixtures:** device data and expected results live in `fixtures/` and are read by the tests of every platform, so Node-RED, ESPHome and Python stay in line. Expected results are written by hand and checked against a real meter.
- **End-to-end:** one test per adapter with a simulated device (serial loopback, mock HTTP server, Modbus simulator) and a test broker.
- **Node-RED:** keep function-node code in `nodered/src/` and test it with `npm test`; `build.py` puts it into the export.

## 8. Practical combinations

Most value comes from a small set of readers built on several platforms, combined with one or two writers.

### Readers per device

| Device | Reader | Contract | Best platform | Also good in |
| --- | --- | --- | --- | --- |
| Smart meter, YouLess dongle | `youless-http-reader` | MeterReading | Node-RED, Python (done) | Go |
| Smart meter, HomeWizard Wi-Fi P1 meter | `homewizard-http-reader` | MeterReading | Node-RED, ESPHome, Python (all done) | Go |
| Smart meter, via Home Assistant entities | `homeassistant-ws-reader` | MeterReading | Node-RED (done) | Python (HA websocket API) |
| Smart meter, P1 cable (USB, or serial on the Pi's GPIO UART) | `p1-telegram-reader` + serial in; ESPHome `p1-serial-reader`; Python `p1_telegram` + `p1_serial` | MeterReading | Node-RED, ESPHome, Python (all done) | Go |
| Smart meter, P1 via network dongle (serial TCP port) | `p1-telegram-reader` + tcp in; Python `p1_serial` with `socket://` | MeterReading | Node-RED, Python (ready) | Go |
| Inverter with SunSpec Modbus TCP | `sunspec-modbustcp-reader` | MeterReading (export/generation) | Python | Node-RED, Go |
| Home battery or hybrid inverter, Modbus TCP/RTU | `<brand>-modbustcp-reader`, `<brand>-modbusrtu-reader` | BatteryState | Python | Node-RED, ESPHome (RTU) |
| Victron GX (Modbus TCP or own MQTT) | `victron-mqtt-reader` | BatteryState, MeterReading | Node-RED | Python |
| Shelly EM / Pro 3EM (local HTTP or MQTT) | `shelly-http-reader`, `shelly-mqtt-reader` | MeterReading | Node-RED | Python |
| DIN-rail kWh meter (e.g. Eastron SDM) via Modbus RTU | `sdm-modbusrtu-reader` | MeterReading | ESPHome | Python, Node-RED |
| Charge point via OCPP 1.6 | `ocpp-reader` (own OCPP server) | ChargerSession | Python | Go |
| Existing MQTT source in another format | `<source>-mqtt-reader` | MeterReading | Node-RED | Python, Go |

### Writers per target

| Target | Writer | Best platform | Note |
| --- | --- | --- | --- |
| ECO-Kinheim production (`energy`) | `mqtt-kinheimv0-writer` | Node-RED (done) | Existing format, unchanged |
| MQTT, JSON | `mqtt-json-writer` | all (Node-RED done) | Standard writer; internal contract = external payload |
| InfluxDB | `influxdb-line-writer` | Python, Go, Node-RED | History and dashboards |
| HTTP POST to a central VPP service | `http-json-writer` | Python, Go | With buffer and retry |
| Home Assistant | `mqtt-hadiscovery-writer` | Node-RED, Python | Next to the standard MQTT writer |
| File (CSV / JSON lines) | `file-jsonl-writer` | Python, Go | Tests and offline logging |

### Building blocks per platform

| Platform | Transport | Libraries / nodes | Packaging |
| --- | --- | --- | --- |
| Node-RED | serial, HTTP, Modbus, MQTT | `node-red-node-serialport`, `node-red-contrib-modbus`, built-in HTTP and MQTT nodes | Subflow per reader/writer, adapter = tab |
| Python | serial, HTTP, Modbus, MQTT, OCPP | `pyserial`, `pymodbus`, `aiohttp`, `paho-mqtt`, `ocpp` | Module per reader/writer, adapter = config file + `energy-adapter` runner (done: P1 serial) |
| ESPHome | P1, HTTP, Modbus RTU, MQTT | built-in `dsmr`, `http_request`, `modbus_controller` and `mqtt` components | YAML package per reader and writer; contract = `mr_*` globals; adapter = YAML with `packages:` (done: P1 cable, HomeWizard) |
| Go | serial, HTTP, Modbus, MQTT | `go.bug.st/serial`, `simonvetter/modbus`, `eclipse/paho.mqtt.golang` | Package per reader/writer, adapter = one binary |

Library and product names are from general knowledge and have not been re-checked for this document; check version and licence before adopting them.

## 9. Checklist for a new adapter

- [ ] Does the reader already exist on another platform? Use the same name, parsing logic and test fixtures.
- [ ] Can an existing writer be reused?
- [ ] Does the reader send nothing (rather than old or zero values) when the source is unreachable or silent?
- [ ] Name follows the pattern and sits in the right platform folder.
- [ ] Reader output validates against the current `MeterReading` schema.
- [ ] All units converted to contract units; import and export separated.
- [ ] Timestamp with time zone, from the measurement.
- [ ] Writer uses no device-specific fields.
- [ ] All settings configurable, secrets outside the code.
- [ ] Reconnect with backoff, errors logged without crashing.
- [ ] Status and counters visible.
- [ ] Fixtures in `fixtures/` and tests on every platform that read them; an end-to-end test.
- [ ] README and DOCUMENTATION per adapter: device, target, settings, example message.
