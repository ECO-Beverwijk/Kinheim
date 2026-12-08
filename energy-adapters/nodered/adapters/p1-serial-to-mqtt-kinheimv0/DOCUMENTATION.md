# p1-serial-to-mqtt-kinheimv0 · Documentation

Version 1.0.0 · contract MeterReading v1 · platform Node-RED

Replaces the flow *Serial FTDI in*. It follows the [adapter guidelines](../../../docs/adapter-guidelines.md) and reuses both existing writers.

## 1. Structure

| Part | Type | Knows about | Does not know about |
| --- | --- | --- | --- |
| serial in / tcp in | standard nodes in the tab | serial port or host and port | P1, the contract |
| `dsmr-telegram-parser` | shared code | DSMR telegram format, CRC16, meter time | Node-RED, MQTT |
| `p1-telegram-reader` | subflow | OBIS codes, units, interval selection | MQTT, ECO-Kinheim |
| `MeterReading` | contract (JSON) | units and field names | source and target |
| `mqtt-kinheimv0-writer` | subflow, **shared** | production format, topic `energy` | P1 |
| `mqtt-json-writer` | subflow, **shared** | topic layout `energy-v1/...` | P1 |

The serial in node is the **transport**. It stays in the tab, not in the subflow, because it needs a serial port config node that differs per machine. The same reader therefore works with a P1 cable, a network dongle (tcp in) or any other node that delivers raw P1 text.

| Step | Node | Source file |
| --- | --- | --- |
| Reader 1 | assemble, check CRC, parse, snapshot | `parsers/dsmr-telegram-parser.js` + `readers/p1-telegram-reader.js` (combined by `build.py`) |
| Writer | translate, jitter, publish | `writers/mqtt-kinheimv0-writer.js` (shared) |

## 2. How the reader works

The meter **pushes** a telegram every second (DSMR 5) or every 10 seconds (DSMR 4). The reader handles every incoming piece of data like this:

1. **Assemble.** Pieces are added to a buffer. `dsmrExtract` takes out every complete telegram: from `/` to `!` plus the 4 CRC characters. With the serial node splitting on `!`, the CRC arrives with the next piece; the reader waits for it. The buffer is capped at 20,000 characters.
2. **CRC check.** `dsmrCrc16` (CRC-16/ARC) over `/` … `!` must match the 4 hex characters. If not, the telegram is dropped and counted; a warning appears at most once per minute and the count shows in the status. Telegrams without CRC (DSMR 2.2 / 3.0) are accepted.
3. **Parse.** `dsmrParse` splits the telegram into OBIS codes and values.
4. **Diagnostics.** Every valid telegram goes to output 2 with all OBIS values.
5. **Meter time.** `0-0:1.0.0` with `W` (UTC+1) or `S` (UTC+2) is converted to UTC, independent of the Pi's time zone. Meters without a clock use the Pi's clock.
6. **Snapshot moment.** The nearest interval boundary is computed from the meter time. If the telegram is within `TOLERANCE_S` of it and that boundary was not sent yet, the telegram becomes the snapshot.
7. **Meter readings.** The four tariff readings must be present and valid; otherwise nothing is sent and the next telegram in the same window can try again.
8. **MeterReading** is built (see §3) and sent on output 1.

## 3. Field mapping

| OBIS code | Meaning | Contract field | Processing |
| --- | --- | --- | --- |
| `1-0:1.8.1` | import, tariff 1 | `energyImportT1KWh` | kWh, 3 decimals |
| `1-0:1.8.2` | import, tariff 2 | `energyImportT2KWh` | kWh, 3 decimals |
| `1-0:2.8.1` | export, tariff 1 | `energyExportT1KWh` | kWh, 3 decimals |
| `1-0:2.8.2` | export, tariff 2 | `energyExportT2KWh` | kWh, 3 decimals |
| sums | totals | `energyImportKWh`, `energyExportKWh` | T1 + T2 |
| `1-0:1.7.0` | power import | `powerImportW` | kW × 1000 |
| `1-0:2.7.0` | power export | `powerExportW` | kW × 1000 |
| `1-0:32.7.0`, `52.7.0`, `72.7.0` | voltage L1–L3 | `phases.Lx.voltageV` | as is |
| `1-0:31.7.0`, `51.7.0`, `71.7.0` | current L1–L3 | `phases.Lx.currentA` | as is (DSMR reports whole amperes) |
| `1-0:21.7.0` − `22.7.0` (L1), `41/42` (L2), `61/62` (L3) | power per phase | `phases.Lx.powerW` | (import − export) × 1000, signed |
| `0-n:24.2.1` where `0-n:24.1.0` = 3 | gas meter reading | `extra.gasM3` | m³, 3 decimals |
| `0-0:1.0.0` | meter time | `extra.meterTime` | ISO 8601 UTC |
| interval boundary | — | `timestamp` | ISO 8601 UTC |

The `timestamp` is the interval boundary (e.g. 10:35:00), as in the original flow. The actual meter time of the telegram used (e.g. 10:34:58) is in `extra.meterTime`.

Not passed on (only in diagnostics): equipment ID, DSMR version, active tariff, power failure counts and log, voltage sags and swells, text messages. The equipment ID is the meter's serial number and is deliberately not published.

Example output:

```json
{
  "schemaVersion": 1,
  "siteId": "demo0004",
  "meterId": "mtr01",
  "source": "p1-telegram",
  "timestamp": "2025-12-08T10:35:00.000Z",
  "energyImportKWh": 5801.567,
  "energyExportKWh": 1717,
  "energyImportT1KWh": 3012.456,
  "energyImportT2KWh": 2789.111,
  "energyExportT1KWh": 512.7,
  "energyExportT2KWh": 1204.3,
  "powerImportW": 412,
  "powerExportW": 0,
  "phases": { "L1": { "voltageV": 231.4, "currentA": 1, "powerW": 412 } },
  "extra": { "meterTime": "2025-12-08T10:34:58.000Z", "gasM3": 1532.12 }
}
```

The production message on `energy` has the same format as the other adapters, with `site_id` = `demo0004`. See the [YouLess documentation, §4](../youless-http-to-mqtt-kinheimv0/DOCUMENTATION.md#4-production-format-kinheim-v0).

## 4. Differences from the original flow

| Topic | Original *Serial FTDI in* | This adapter |
| --- | --- | --- |
| Interval | 15 minutes (comment: convert to 5) | 5 minutes, configurable |
| Snapshot moment | telegram within ±5 s of the quarter, by meter time | same rule, per interval boundary |
| Damaged telegram | not detected, values could be wrong | CRC check, dropped |
| Telegram in pieces | assumed to arrive whole | reassembled |
| Missing meter reading | sent as `null` | nothing sent, warning |
| Site ID | flow variable set by an inject + change node | reader setting |
| Writer | own code in "function 1" | shared `mqtt-kinheimv0-writer` |
| All-data group | separate parser, three inputs (HomeWizard HTTP polling every second was on) | reader output 2, diagnostics |
| MQTT output | disabled | disabled (unchanged) |

## 5. Error handling

| Situation | What happens | Status |
| --- | --- | --- |
| No data on the serial port | nothing sent | last meter time stays visible |
| CRC error | telegram dropped, counted, warning max once per minute | green, with "CRC errors: n" |
| Tariff reading missing or invalid | nothing sent for that telegram; next one may succeed | green |
| Settings incomplete | nothing processed | red: "check settings" |
| Meter reading lower than last time | still sent, warning | green |

Writer errors: see the [YouLess documentation, §6](../youless-http-to-mqtt-kinheimv0/DOCUMENTATION.md#6-error-handling).

## 6. Testing

`npm test` covers the parser (CRC check value, summer and winter time, a telegram split with the CRC in the next piece, an old telegram without CRC) and the reader (a telegram on the boundary, telegrams between boundaries, one snapshot per boundary within the window, a damaged telegram, and the result through the shared kinheim-v0 writer). Test telegrams are generated with a correct CRC.

Still to do on the real installation:

- watch the diagnostics output for a minute and check that no CRC errors appear;
- compare one MeterReading with the meter's display;
- unplug and replug the cable and check that readings resume.
