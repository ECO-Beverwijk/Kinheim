# homeassistant-ws-to-mqtt-kinheimv0 · Documentation

Version 1.0.0 · contract MeterReading v1 · platform Node-RED

A new adapter, no original flow to replace. It follows the [adapter guidelines](../../../docs/adapter-guidelines.md) and reuses both existing writers; only `homeassistant-ws-reader` is new.

## 1. Structure

| Part | Type | Knows about | Does not know about |
| --- | --- | --- | --- |
| Home Assistant nodes | user's own nodes in the tab | server connection, which entities to follow | the contract, MQTT |
| `homeassistant-ws-reader` | subflow | Home Assistant message shapes, entity roles, units, `unavailable` | MQTT, ECO-Kinheim |
| `MeterReading` | contract (JSON) | units and field names | source and target |
| `mqtt-kinheimv0-writer` | subflow, **shared** | production format, topic `energy` | Home Assistant |
| `mqtt-json-writer` | subflow, **shared** | topic layout `energy-v1/...` | Home Assistant |

The Home Assistant nodes are the **transport**, like the http request node in the HTTP readers. They are not part of the subflow because they need the server config node of your installation, which differs per site.

| Step | Node | Source file |
| --- | --- | --- |
| Reader 1 | clock (On Start / On Stop) | `shared/reader-schedule-start.js`, `shared/reader-schedule-stop.js`, `shared/reader-clock-message.js` |
| Reader 2 | collect states, emit MeterReading | `readers/homeassistant-ws-reader.js` |
| Writer | translate, jitter, publish | `writers/mqtt-kinheimv0-writer.js` (shared) |

## 2. Why a snapshot reader

The HTTP readers **pull**: every 5 minutes they ask the device for all values at once. Home Assistant **pushes**: each entity change arrives as its own message, often every few seconds, and unchanged entities send nothing.

The guidelines say a push source passes on every message. Here that would not work: the production format needs all four tariff readings in one message, once per interval. So this reader does both:

1. **Collect:** every state message updates the stored value of its entity.
2. **Emit:** on every clock tick, the stored values become one `MeterReading`.

Downstream, nothing can tell this adapter from the HTTP adapters.

## 3. Reader · step 2 in detail

### A. State message

1. Reads entity ID, state and unit from one of three shapes:

   | Shape | From | Entity ID | State | Unit |
   | --- | --- | --- | --- | --- |
   | events: state | `msg.data.new_state` | `msg.data.entity_id` | `new_state.state` | `new_state.attributes.unit_of_measurement` |
   | current state | `msg.data` | `msg.data.entity_id` | `msg.data.state` | `msg.data.attributes.unit_of_measurement` |
   | plain | `msg` | `msg.topic` | `msg.payload` | `msg.unit` (optional) |

2. Looks up which role the entity has (`importT1`, `importT2`, `exportT1`, `exportT2`, `powerNet`, `powerImport`, `powerExport`, `gas`). Unknown entities are ignored.
3. Converts the value to contract units: energy kWh / Wh / MWh → kWh; power W / kW / MW → W; gas m³. No unit (plain message) = contract unit.
4. Stores the value. A state that is not a number (`unavailable`, `unknown`) or an unknown unit is stored as a **problem**, not as a value, so it can never be sent.
5. Records the time of the message (`lastMessageAt`).

### B. Tick (`msg.tick === true`)

1. **Connection check:** if no message at all arrived for `MAX_SILENCE_MIN` minutes, nothing is sent. Meter readings can stay unchanged for hours, so the age of a single value says nothing; but a P1 meter's power value changes all the time, so total silence means the connection is lost.
2. **Completeness:** all four tariff entities must be configured and have a valid, non-negative value. The warning names each missing entity and why (e.g. `sensor.x (unavailable)`).
3. Builds the `MeterReading`: totals = T1 + T2, per-tariff fields, power (net entity split into import/export, or the separate entities), gas in `extra.gasM3`, timestamp = moment of the snapshot.
4. Warns when a total is lower than in the previous snapshot, but still sends.
5. Outputs a new message containing only `payload`.

## 4. Example

Input (events: state node):

```json
{
  "topic": "sensor.electricity_meter_energy_consumption_tarif_2",
  "payload": "2789.111",
  "data": {
    "entity_id": "sensor.electricity_meter_energy_consumption_tarif_2",
    "new_state": {
      "state": "2789.111",
      "attributes": { "unit_of_measurement": "kWh", "device_class": "energy" }
    }
  }
}
```

Output on the next tick:

```json
{
  "schemaVersion": 1,
  "siteId": "demo0003",
  "meterId": "mtr01",
  "source": "homeassistant-ws",
  "timestamp": "2026-12-08T10:35:00.004Z",
  "energyImportKWh": 5801.567,
  "energyExportKWh": 1717,
  "energyImportT1KWh": 3012.456,
  "energyImportT2KWh": 2789.111,
  "energyExportT1KWh": 512.7,
  "energyExportT2KWh": 1204.3,
  "powerImportW": 412,
  "powerExportW": 0,
  "extra": { "gasM3": 1532.12 }
}
```

The production message on `energy` has the same format as the other adapters, with `site_id` = `demo0003`. See the [YouLess documentation, §4](../youless-http-to-mqtt-kinheimv0/DOCUMENTATION.md#4-production-format-kinheim-v0).

## 5. Error handling

| Situation | What happens | Status |
| --- | --- | --- |
| No state received yet (just started) | nothing sent | red: "No data from Home Assistant yet" |
| Nothing received for `MAX_SILENCE_MIN` | nothing sent | red: "No data from Home Assistant for over … min" |
| Required entity not configured | nothing sent | red: "Entity not configured: …" |
| Entity `unavailable` / `unknown` / never received | nothing sent | red: "Missing: sensor.x (unavailable)" |
| Unknown unit (e.g. `GJ`) | value not stored, nothing sent | red: "Missing: sensor.x (unknown unit "GJ")" |
| Meter reading lower than last snapshot | still sent, warning | green |
| Message for another entity | ignored | unchanged |

Writer errors: see the [YouLess documentation, §6](../youless-http-to-mqtt-kinheimv0/DOCUMENTATION.md#6-error-handling).

## 6. Testing

`npm test` covers: no output without a tick; all three message shapes; Wh → kWh and kW → W; a signed net power entity; an `unavailable` entity; an unknown unit; silence from Home Assistant; ignored entities; and the snapshot through the shared kinheim-v0 writer.

Still to do on the real installation:

- check that the events: state node output matches §3 (enable a debug node with *complete message object*);
- compare a snapshot with the values in Home Assistant;
- restart Home Assistant and check that the reader recovers (with *Output on connect* on).
