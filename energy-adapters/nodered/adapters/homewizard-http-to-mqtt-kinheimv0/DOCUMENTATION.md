# homewizard-http-to-mqtt-kinheimv0 · Documentation

Version 1.0.0 · contract MeterReading v1 · platform Node-RED

Replaces the flow *P1-HomeWizard*. The structure follows the [adapter guidelines](../../../docs/adapter-guidelines.md). This is the first adapter that reuses an existing writer: only `homewizard-http-reader` is new.

## 1. Structure

| Part | Type | Knows about | Does not know about |
| --- | --- | --- | --- |
| `homewizard-http-reader` | subflow | HomeWizard local API v1, endpoint `/api/v1/data`, its field names | MQTT, ECO-Kinheim, topics |
| `MeterReading` | contract (JSON) | units and field names | source and target |
| `mqtt-kinheimv0-writer` | subflow, **shared** with the YouLess adapter | production format, topic `energy`, broker | HomeWizard, P1 |
| `mqtt-json-writer` | subflow, **shared** | topic layout `energy-v1/...`, broker | HomeWizard, P1 |
| adapter tab | tab | which reader feeds which writer, per-site settings | logic |

| Step | Node | Source file |
| --- | --- | --- |
| Reader 1 | prepare request (+ clock on start/stop) | `shared/reader-schedule-*.js` (shared with the YouLess reader) |
| Reader 2 | GET `/api/v1/data` | standard http request node |
| Reader 3 | parse to MeterReading | `readers/homewizard-http-reader.js` |
| Writer | translate, jitter, publish | `writers/mqtt-kinheimv0-writer.js` (shared) |

The scheduling code is shared by both readers; `build.py` fills in the reader name and endpoint.

## 2. Reader · step 3: parse to MeterReading

1. Checks for status 200 and a JSON object. On a network error the warning names the URL and asks whether the IP address changed.
2. Reads the four tariff fields `total_power_import_t1_kwh`, `…_t2_kwh`, `total_power_export_t1_kwh`, `…_t2_kwh`. If any is missing, negative or not a number, **nothing** is sent.
3. Totals: uses the meter's own `total_power_import_kwh` / `total_power_export_kwh` if present (these include tariffs 3 and 4 on meters that have them), otherwise T1 + T2.
4. Splits `active_power_w` into `powerImportW` and `powerExportW`.
5. Adds per-phase voltage, current and power for each phase the meter reports.
6. Puts gas (`total_gas_m3`) and Wi-Fi strength (`wifi_strength`) in `extra`. Wi-Fi strength helps diagnose dropouts.
7. Warns when a meter reading is lower than the previous one, but still sends.
8. Outputs a new message containing only `payload`.

Steps 1 and 2 and the writer work exactly as in the [YouLess documentation](../youless-http-to-mqtt-kinheimv0/DOCUMENTATION.md#2-how-each-step-works).

## 3. Field mapping

| HomeWizard field | Contract field | Processing |
| --- | --- | --- |
| `total_power_import_t1_kwh` | `energyImportT1KWh` | rounded to 3 decimals |
| `total_power_import_t2_kwh` | `energyImportT2KWh` | rounded to 3 decimals |
| `total_power_export_t1_kwh` | `energyExportT1KWh` | rounded to 3 decimals |
| `total_power_export_t2_kwh` | `energyExportT2KWh` | rounded to 3 decimals |
| `total_power_import_kwh` (or T1 + T2) | `energyImportKWh` | rounded to 3 decimals |
| `total_power_export_kwh` (or T1 + T2) | `energyExportKWh` | rounded to 3 decimals |
| `active_power_w` (positive) | `powerImportW` | `max(value, 0)` |
| `active_power_w` (negative) | `powerExportW` | `max(-value, 0)` |
| `active_voltage_l1_v` … `l3_v` | `phases.L1.voltageV` … | as is |
| `active_current_l1_a` … `l3_a` | `phases.L1.currentA` … | as is |
| `active_power_l1_w` … `l3_w` | `phases.L1.powerW` … | as is, signed |
| `total_gas_m3` | `extra.gasM3` | rounded to 3 decimals |
| `wifi_strength` | `extra.wifiStrengthPct` | as is |
| — | `timestamp` | moment of reading, UTC |

Example output:

```json
{
  "schemaVersion": 1,
  "siteId": "demo0002",
  "meterId": "mtr01",
  "source": "homewizard-http",
  "timestamp": "2026-12-08T10:35:00.123Z",
  "energyImportKWh": 5801.567,
  "energyExportKWh": 1717,
  "energyImportT1KWh": 3012.456,
  "energyImportT2KWh": 2789.111,
  "energyExportT1KWh": 512.7,
  "energyExportT2KWh": 1204.3,
  "powerImportW": 412,
  "powerExportW": 0,
  "phases": { "L1": { "voltageV": 231.4, "currentA": 1.8, "powerW": 412 } },
  "extra": { "gasM3": 1532.12, "wifiStrengthPct": 76 }
}
```

The production message on `energy` has the same format as the YouLess adapter, with `site_id` = `demo0002`. See the [YouLess documentation, §4](../youless-http-to-mqtt-kinheimv0/DOCUMENTATION.md#4-production-format-kinheim-v0).

## 4. Differences from the original flow

| Topic | Original *P1-HomeWizard* | This adapter |
| --- | --- | --- |
| Data flow | four functions + change nodes write flow variables; a second branch reads them after 5 s | one message from reading to publishing |
| Missing value | silently becomes `0` and is sent | nothing is sent, with a warning |
| Meter unreachable (e.g. new IP) | previous values re-sent with a new timestamp | nothing is sent; red status "IP changed?" |
| Extra data | only four tariff readings used | also power, per-phase values, gas, Wi-Fi strength in the contract |
| Writer | own copy of the "compose JSON" code (identical to the YouLess flow) | shared `mqtt-kinheimv0-writer` |
| MQTT output | disabled | disabled (unchanged) |
| Test group `/api`, `/api/v1/data`, `/api/v1/telegram` | in the tab | removed; inject + debug in the tab |

## 5. Error handling

| Situation | What happens | Status |
| --- | --- | --- |
| Meter unreachable or not status 200 | nothing sent, warning with URL | red: "HomeWizard not reachable at … - IP changed?" |
| Response is not a JSON object | nothing sent | red |
| Tariff field missing or negative | nothing sent | red: "Invalid meter reading: …" |
| `SITE_ID` or `METER_ID` empty | nothing sent | red |
| Meter reading lower than last time | message still sent, warning | green |

Writer errors: see the [YouLess documentation, §6](../youless-http-to-mqtt-kinheimv0/DOCUMENTATION.md#6-error-handling).

## 6. Testing

`npm test` covers: valid response with phases and extras, totals from T1 + T2 when the meter has no total, a missing tariff field, an unreachable meter, and the exact production format for site `demo0002`.

Still to do on the real installation:

- with the writer still disabled, enable **show MeterReading** and compare the values with the HomeWizard Energy app;
- reboot the meter and check that it keeps its IP address;
- only then enable the writer.
