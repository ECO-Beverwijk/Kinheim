# homewizard-http-to-mqtt-kinheimv0 (ESPHome) · Documentation

Version 1.0.0 · contract MeterReading v1 · platform ESPHome (ESP32, ESP-IDF)

The ESPHome counterpart of the Node-RED adapter [homewizard-http-to-mqtt-kinheimv0](../../../nodered/adapters/homewizard-http-to-mqtt-kinheimv0/DOCUMENTATION.md). It shares the base, contract and both writers with the [ESPHome P1 adapter](../p1-serial-to-mqtt-kinheimv0/DOCUMENTATION.md); only the reader is different.

## 1. Structure

| Part | File | Knows about | Does not know about |
| --- | --- | --- | --- |
| Base | `packages/common/device.yaml` | Wi-Fi, settings page, MQTT connection, clock | meters, message formats |
| Contract | `packages/common/contract.yaml` | the `mr_*` globals | source and target |
| Reader | `packages/readers/homewizard-http-reader.yaml` | HomeWizard API v1, its field names | MQTT, ECO-Kinheim |
| Writers | `packages/writers/*.yaml` (shared) | production format / MeterReading | HomeWizard |
| Adapter | `homewizard-http-to-mqtt-kinheimv0.yaml` | which packages, per-module substitutions | logic |

## 2. Reader: from HTTP response to contract

1. Every `hw_poll_interval` (10 s), if a HomeWizard address is set, the module requests `http://<address>/api/v1/data` (timeout 5 s, response up to 2 kB).
2. On status 200 the JSON is parsed with ArduinoJson; numbers are read as `double`:

   | HomeWizard field | Contract global | Processing |
   | --- | --- | --- |
   | `total_power_import_t1_kwh` | `mr_import_t1_kwh` | as is |
   | `total_power_import_t2_kwh` | `mr_import_t2_kwh` | as is |
   | `total_power_export_t1_kwh` | `mr_export_t1_kwh` | as is |
   | `total_power_export_t2_kwh` | `mr_export_t2_kwh` | as is |
   | `active_power_w` (positive) | `mr_power_import_w` | `max(value, 0)` |
   | `active_power_w` (negative) | `mr_power_export_w` | `max(-value, 0)` |
   | `total_gas_m3` | `mr_gas_m3` | as is |
   | — | `mr_source` | `"homewizard-http"` |
   | — | `mr_updated_ms` | `millis()` of this response |

3. If any of the four tariff readings is missing or negative, the response is skipped and the contract is **not** updated.
4. On a connection error a warning is logged. The contract keeps its last values but `mr_updated_ms` stops advancing, so after 60 s the writers stop publishing (see §3). Old readings are never re-sent with a new timestamp.

## 3. Writers

Identical to the P1 adapter: once per interval boundary, only with a complete reading at most 60 s old and a connected MQTT client, after 1–5 s jitter. See the [P1 documentation, §3](../p1-serial-to-mqtt-kinheimv0/DOCUMENTATION.md#3-writers-from-contract-to-mqtt) for the exact messages. With this reader the snapshot values are at most `hw_poll_interval` old.

## 4. Settings and secrets

As in the [P1 documentation, §4](../p1-serial-to-mqtt-kinheimv0/DOCUMENTATION.md#4-settings-and-secrets), plus:

| What | Where | Stored |
| --- | --- | --- |
| HomeWizard address | settings page | flash; used from the next poll, no restart needed |

## 5. Comparison with the Node-RED adapter

| Topic | Node-RED | ESPHome |
| --- | --- | --- |
| Hardware | Node-RED server | ESP32 module |
| Polling | once per interval, at the boundary | every 10 s; snapshot at the boundary |
| Unreachable meter | red status, nothing sent | *Status* "latest reading is too old", nothing sent |
| Per-phase values, Wi-Fi strength | yes | not yet |
| Settings | subflow properties | web page on the module |

## 6. Testing

- `esphome config homewizard-http-to-mqtt-kinheimv0.yaml` validates the configuration (passes with ESPHome 2026.11.2).
- The shared helpers are tested with `npm run test:esphome`.
- Not yet done: a firmware build and a test against a real HomeWizard. Check on the first module: values match the HomeWizard Energy app; after unplugging the HomeWizard, *Status* reports "latest reading is too old" within about a minute and no message is sent.
