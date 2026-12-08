# youless-http-to-mqtt-kinheimv0 · Documentation

Version 1.0.0 · contract MeterReading v1 · platform Node-RED

Replaces the production flow *P1-YouLess*. The message on `energy` stays the same; the structure follows the [adapter guidelines](../../../docs/adapter-guidelines.md): one reader, one contract, one or more writers.

## 1. Structure

| Part | Type | Knows about | Does not know about |
| --- | --- | --- | --- |
| `youless-http-reader` | subflow | YouLess, endpoint `/e`, fields `p1 p2 n1 n2 pwr gas` | MQTT, ECO-Kinheim, topics |
| `MeterReading` | contract (JSON) | units and field names | source and target |
| `mqtt-kinheimv0-writer` | subflow | production format, topic `energy`, broker | YouLess, P1 |
| `mqtt-json-writer` | subflow | topic layout `energy-v1/...`, broker | YouLess, P1 |
| adapter tab | tab | which reader feeds which writer, per-site settings | logic (lives in the subflows) |

Source code of each step: `nodered/src/`.

| Step | Node | Source file |
| --- | --- | --- |
| Reader 1 | prepare request (+ clock on start/stop) | `shared/reader-schedule-*.js` |
| Reader 2 | GET `/e` | standard http request node |
| Reader 3 | parse to MeterReading | `readers/youless-http-reader.js` |
| Writer 1 | translate to kinheim-v0 | `writers/mqtt-kinheimv0-writer.js` |
| Writer 2–3 | jitter, publish | standard delay and mqtt out nodes |

## 2. How each step works

### Reader · step 1: prepare request

- When the flow starts, the node starts a clock that fires every `INTERVAL_MIN` minutes, aligned to wall-clock time (:00, :05, :10, … for 5 minutes).
- With `READ_ON_START = true`, one reading happens right after deploy.
- A message on the subflow input triggers an extra reading.
- On redeploy the clock is cleared, so two clocks never run at once.
- Output: `msg.url = <DEVICE_URL>/e`.

### Reader · step 2: GET `/e`

Standard http request node; the address comes from `msg.url`. On a network error the node puts the error code in `msg.statusCode`; step 3 handles it.

### Reader · step 3: parse to MeterReading

1. Checks for status 200 and valid JSON.
2. Reads `p1`, `p2`, `n1`, `n2`. If any is missing, negative or not a number, **nothing** is sent.
3. Builds a `MeterReading` (see §3) with timestamp = moment of reading.
4. Splits the net power `pwr` into `powerImportW` and `powerExportW`.
5. Puts gas, if present, in `extra.gasM3`.
6. Warns when a meter reading is lower than the previous one (meter replacement or fault), but still sends.
7. Outputs a new message containing only `payload`, so no HTTP data leaks to the writer.

### Writer kinheim-v0 · step 1: translate

1. Checks the contract: `schemaVersion` ≤ 1, `siteId`, `meterId`, valid `timestamp`, all four tariff fields present.
2. Builds the production format (see §4) with time converted to nanoseconds.
3. Sets `msg.topic`, `msg.qos` and `msg.retain = false`.
4. Picks a random wait between `JITTER_MIN_S` and `JITTER_MAX_S` in `msg.delay`.

### Writer · steps 2 and 3: jitter and publish

A delay node waits `msg.delay` milliseconds; the mqtt out node then publishes through **HiveMQ-Kinheim**, using topic and QoS from the message.

## 3. Contract: MeterReading v1

Example as output by the reader:

```json
{
  "schemaVersion": 1,
  "siteId": "demo0001",
  "meterId": "mtr01",
  "source": "youless-http",
  "timestamp": "2026-12-08T10:35:00.123Z",
  "energyImportKWh": 5801.567,
  "energyExportKWh": 1717,
  "energyImportT1KWh": 3012.456,
  "energyImportT2KWh": 2789.111,
  "energyExportT1KWh": 512.7,
  "energyExportT2KWh": 1204.3,
  "powerImportW": 0,
  "powerExportW": 850,
  "extra": { "gasM3": 1532.12 }
}
```

| YouLess field | Contract field | Processing |
| --- | --- | --- |
| `p1` | `energyImportT1KWh` | rounded to 3 decimals |
| `p2` | `energyImportT2KWh` | rounded to 3 decimals |
| `n1` | `energyExportT1KWh` | rounded to 3 decimals |
| `n2` | `energyExportT2KWh` | rounded to 3 decimals |
| `p1 + p2` | `energyImportKWh` | sum |
| `n1 + n2` | `energyExportKWh` | sum |
| `pwr` (positive) | `powerImportW` | `max(pwr, 0)` |
| `pwr` (negative) | `powerExportW` | `max(-pwr, 0)` |
| `gas` | `extra.gasM3` | rounded to 3 decimals |
| — | `timestamp` | moment of reading, UTC |

T1 = tariff 1 = low/off-peak, T2 = tariff 2 = normal/peak, as in the DSMR standard and the original flow. Full schema: [`contracts/meterreading/v1.schema.json`](../../../contracts/meterreading/v1.schema.json).

## 4. Production format kinheim-v0

Topic `energy`, QoS 2, no retain.

```json
{
  "site_id": "demo0001",
  "meter_id": "mtr01",
  "imp_low_kwh": 3012.456,
  "imp_high_kwh": 2789.111,
  "exp_low_kwh": 512.7,
  "exp_high_kwh": 1204.3,
  "timestamp": "1796726100123000000"
}
```

| Field | From contract | Note |
| --- | --- | --- |
| `site_id` | `siteId` | |
| `meter_id` | `meterId` | |
| `imp_low_kwh` | `energyImportT1KWh` | |
| `imp_high_kwh` | `energyImportT2KWh` | |
| `exp_low_kwh` | `energyExportT1KWh` | |
| `exp_high_kwh` | `energyExportT2KWh` | |
| `timestamp` | `timestamp` | milliseconds × 1,000,000 as a 19-digit string |

Field names, order, rounding and time format match the original flow.

## 5. Differences from the original flow

| Topic | Original *P1-YouLess* | This adapter |
| --- | --- | --- |
| Data flow | four functions write flow variables; a second branch reads them after 5 s | one message from reading to publishing |
| Mixing risk | readings and timestamp can come from different requests if the YouLess responds slowly | impossible |
| Missing value | silently becomes `0` and is sent | nothing is sent, with a warning |
| YouLess unreachable | the previous values are re-sent with a new timestamp | nothing is sent, red status |
| Timestamp | moment the clock fired | moment of reading |
| Settings | spread over nodes (URL, site, meter, topic) | per site on two subflow nodes |
| New site | copy the whole flow and edit code | copy the tab, change three settings |
| New format | edit the flow code | wire an extra writer |
| Status | debug nodes only | green/red status on each subflow node |
| Test group `/a`, `/d`, `/e` | in the tab | removed; inject + debug in the tab |

## 6. Error handling

| Situation | What happens | Status |
| --- | --- | --- |
| YouLess unreachable or not status 200 | nothing sent, warning in the log | red: "YouLess not reachable (…)" |
| Response is not JSON | nothing sent | red: "not valid JSON" |
| Meter reading missing or negative | nothing sent | red: "Invalid meter reading: …" |
| `SITE_ID` or `METER_ID` empty | nothing sent | red |
| Meter reading lower than last time | message still sent, warning | green |
| Contract version higher than the writer knows | writer sends nothing | red: "Unknown schemaVersion" |
| Tariff fields missing (other reader) | kinheim-v0 writer sends nothing | red: "Tariff fields missing" |
| Broker unreachable | mqtt out node reconnects by itself; no buffer of its own | status of the mqtt node |

An error in one reading never stops the clock; the next reading goes ahead.

## 7. Testing

`npm test` runs the unit tests in `nodered/test/` with example responses: valid response, no connection, empty meter reading, decreasing meter reading, unknown schema version, and an exact check of the production format.

Still to do on the real installation:

- compare the messages on `energy` with those of the original flow for ten minutes (run the original temporarily on a test topic);
- check the sign of `pwr` when exporting;
- test restarting the YouLess and the broker.
