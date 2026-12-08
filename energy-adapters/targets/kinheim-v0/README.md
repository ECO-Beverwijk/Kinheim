# kinheim-v0 · ECO-Kinheim production message

The message the ECO-Kinheim platform receives today. All `mqtt-kinheimv0-writer` implementations must produce it **exactly**: field names, field order, rounding and timestamp format. Schema: [`schema.json`](schema.json).

| Item | Value |
| --- | --- |
| Transport | MQTT over TLS, broker HiveMQ Cloud, port 8883 |
| Topic | `energy` |
| QoS | 2 |
| Retain | no |
| Interval | one message per meter per 5 minutes, at :00, :05, … (originally 15 minutes) |

```json
{
  "site_id": "demo0001",
  "meter_id": "mtr01",
  "imp_low_kwh": 3012.456,
  "imp_high_kwh": 2789.111,
  "exp_low_kwh": 512.7,
  "exp_high_kwh": 1204.3,
  "timestamp": "1765190100000000000"
}
```

| Field | Meaning | From MeterReading |
| --- | --- | --- |
| `site_id` | site | `siteId` |
| `meter_id` | meter within the site | `meterId` |
| `imp_low_kwh` | import, tariff 1 (low/off-peak), kWh, 3 decimals | `energyImportT1KWh` |
| `imp_high_kwh` | import, tariff 2 (normal/peak), kWh, 3 decimals | `energyImportT2KWh` |
| `exp_low_kwh` | export, tariff 1, kWh, 3 decimals | `energyExportT1KWh` |
| `exp_high_kwh` | export, tariff 2, kWh, 3 decimals | `energyExportT2KWh` |
| `timestamp` | moment of the reading, nanoseconds since 1970 UTC, **string** of 19 digits | `timestamp`, converted |

Open questions for the platform owner:

- Is the field order significant to the consumer, or only kept for safety?
- Are 5-minute messages accepted everywhere, now that the original serial flow sent every 15 minutes?
