# p1-serial-to-mqtt-kinheimv0 (ESPHome) · Documentation

Version 1.0.0 · contract MeterReading v1 · platform ESPHome (ESP32, ESP-IDF)

The ESPHome counterpart of the Node-RED adapter [p1-serial-to-mqtt-kinheimv0](../../../nodered/adapters/p1-serial-to-mqtt-kinheimv0/DOCUMENTATION.md). It follows the [adapter guidelines](../../../docs/adapter-guidelines.md).

## 1. Structure

| Part | File | Knows about | Does not know about |
| --- | --- | --- | --- |
| Base | `packages/common/device.yaml` | Wi-Fi, settings page, MQTT connection, clock | meters, message formats |
| Contract | `packages/common/contract.yaml` | the `mr_*` globals | source and target |
| Reader | `packages/readers/p1-serial-reader.yaml` | UART, DSMR, OBIS codes | MQTT, ECO-Kinheim |
| Parser | `packages/common/kinheim.h` | DSMR telegram text, units | ESPHome, MQTT |
| Writer | `packages/writers/mqtt-kinheimv0-writer.yaml` | production format, topic `energy` | P1 |
| Writer | `packages/writers/mqtt-json-writer.yaml` | MeterReading JSON, `energy-v1/…` | P1 |
| Adapter | `p1-serial-to-mqtt-kinheimv0.yaml` | which packages, per-module substitutions | logic |

The reader and writers are the same files the HomeWizard adapter uses (writers) or could use (base, contract): only the reader differs.

## 2. Reader: from telegram to contract

1. **UART**: 115200 baud, 8N1, inverted RX with pull-up (`p1_rx_pin`).
2. **ESPHome `dsmr` component**: assembles telegrams and checks the **CRC** (`crc_check: true`). Damaged telegrams never reach the next step.
3. **Telegram text sensor** (internal): on every valid telegram the lambda reads the values from the telegram text with `kh::obis()`:

   | OBIS code | Contract global | Processing |
   | --- | --- | --- |
   | `1-0:1.8.1` | `mr_import_t1_kwh` | kWh (Wh converted) |
   | `1-0:1.8.2` | `mr_import_t2_kwh` | kWh |
   | `1-0:2.8.1` | `mr_export_t1_kwh` | kWh |
   | `1-0:2.8.2` | `mr_export_t2_kwh` | kWh |
   | `1-0:1.7.0` | `mr_power_import_w` | kW × 1000 |
   | `1-0:2.7.0` | `mr_power_export_w` | kW × 1000 |
   | `0-n:24.2.1` where `0-n:24.1.0` = 3 | `mr_gas_m3` | m³ |
   | — | `mr_source` | `"p1-telegram"` |
   | — | `mr_updated_ms` | `millis()` of this telegram |

4. If any of the four tariff readings is missing, negative or in an unknown unit, the telegram is skipped and the contract is **not** updated.

Values are parsed as `double` from the telegram text instead of using ESPHome's `dsmr` sensors, which are `float`: a float cannot hold a meter reading like 123456.789 kWh exactly.

## 3. Writers: from contract to MQTT

Every second each writer checks the clock (SNTP, UTC). Right after an interval boundary (:00, :05, …; within 30 s) it:

1. checks that its switch is on;
2. checks that the four tariff readings are valid and the latest reading is at most 60 s old;
3. checks that MQTT is connected;
4. freezes a snapshot of the values and the boundary time;
5. waits a random 1–5 s (jitter), then publishes.

A module that starts halfway an interval waits for the next boundary. Each boundary is published at most once per writer.

**kinheim-v0** (topic `energy`, QoS 2, no retain), identical to the Node-RED writer:

```json
{"site_id":"demo0004","meter_id":"mtr01","imp_low_kwh":3012.456,"imp_high_kwh":2789.111,"exp_low_kwh":512.7,"exp_high_kwh":1204.3,"timestamp":"1765190100000000000"}
```

`timestamp` is the interval boundary in nanoseconds (seconds followed by nine zeros).

**MeterReading** (topic `energy-v1/<site>/<meter>/meterreading`, QoS 1), when switched on:

```json
{"schemaVersion":1,"siteId":"demo0004","meterId":"mtr01","source":"p1-telegram","timestamp":"2025-12-08T10:35:00Z","energyImportKWh":5801.567,"energyExportKWh":1717,"energyImportT1KWh":3012.456,"energyImportT2KWh":2789.111,"energyExportT1KWh":512.7,"energyExportT2KWh":1204.3,"powerImportW":412,"powerExportW":0,"extra":{"gasM3":1532.12}}
```

## 4. Settings and secrets

| What | Where | Stored |
| --- | --- | --- |
| Wi-Fi network and password | setup hotspot (captive portal) | flash, by ESPHome |
| MQTT broker host, port, username | settings page | flash (`restore_value`) |
| MQTT password | settings page, write-only | flash, in a global; the field only shows `********` |
| Site ID, Meter ID | settings page | flash |
| Publish switches | settings page | flash |
| Page login, hotspot password, OTA password | `secrets.yaml` at flash time | firmware |

At boot (`on_boot`, priority −100, after the settings are restored) the saved broker, port, username, password and client ID (= device name) are handed to the MQTT client, which only then connects (`enable_on_boot: false`). The ESP32 MQTT client takes its server settings on its first connection, which is why a settings change needs **Save and restart**.

MQTT has `topic_prefix: null` and `discovery: false`: no entity publishes state or listens for commands over MQTT. The settings, including the password field, are therefore neither visible nor changeable through the broker.

## 5. Comparison with the Node-RED adapter

| Topic | Node-RED | ESPHome |
| --- | --- | --- |
| Hardware | Raspberry Pi + P1 USB cable | ESP32 + RJ12 cable |
| CRC check | in `dsmr-telegram-parser.js` | ESPHome `dsmr` component |
| Snapshot moment | meter clock, telegram within ±5 s of the boundary | module clock (SNTP), latest telegram (≤ 1 s old on DSMR 5) |
| `timestamp` | boundary | boundary |
| Per-phase values | yes | not yet (can be added to the reader and contract) |
| Settings | subflow properties in the editor | web page on the module |
| Diagnostics | second output, every telegram | ESPHome log (USB or `esphome logs`) |

## 6. Testing

- `npm run test:esphome` compiles and runs `esphome/test/kinheim_test.cpp`: OBIS parsing, unit conversion, precision of large readings, gas channel, interval boundaries, nanosecond timestamp.
- `esphome config p1-serial-to-mqtt-kinheimv0.yaml` validates the configuration (passes with ESPHome 2026.11.2).
- Not yet done: a firmware build and a test on a real meter. Check on the first module: readings match the meter display; *Age of latest reading* stays below 10 s; one message per 5 minutes arrives on `energy`; after pulling the cable *Status* reports "latest reading is too old".
