# Fixtures

Golden test data shared by **every platform**. Node-RED, ESPHome and Python tests all read these files, so the same device data gives the same result everywhere. If one platform drifts, its tests fail.

```
fixtures/
  devices/<device>/<name>.*        raw data as the device sends it
  meterreading/<device>/<name>.json  the MeterReading a reader must produce from it
  kinheim-v0/<device>/<name>.json    the production message the kinheim-v0 writer must publish
```

| Device fixture | What it is |
| --- | --- |
| `devices/dsmr/dsmr5.txt` | DSMR 5 telegram with a valid CRC, meter time 2025-12-08 11:35:00 (winter time), gas on M-Bus channel 1 |
| `devices/dsmr/dsmr5-bad-crc.txt` | the same telegram with one changed digit, so the CRC fails; must be dropped |
| `devices/dsmr/dsmr22-no-crc.txt` | old DSMR 2.2-style telegram: no CRC, no meter time |
| `devices/youless/e.json` | YouLess response on `/e` |
| `devices/homewizard/api-v1-data.json` | HomeWizard local API v1 response on `/api/v1/data` |
| `devices/homeassistant/events-state.json` | Home Assistant "events: state" messages plus the entity settings that go with them |

All values are made up; field names and formats follow the real devices.

## Conventions

- Readers are run with **site ID `demo0001`**, **meter ID `mtr01`**, interval 5 minutes, tolerance 5 seconds.
- In `meterreading/`, `timestamp` is left out when the reader uses the time of reading (HTTP readers, Home Assistant, DSMR without meter clock). Tests compare everything except `timestamp` in that case.
- `kinheim-v0/` holds `{ topic, qos, retain, payload }`. Where the MeterReading has no fixed timestamp, the writer is fed `2025-12-08T10:35:00.000Z` (= `1765190100000000000` ns).
- Numbers are compared exactly: meter readings have 3 decimals and must not lose precision.

## Adding a fixture

1. Record real data from the device (remove serial numbers and other personal data, or replace them).
2. Put it in `devices/<device>/`.
3. Write the expected `meterreading/` and `kinheim-v0/` files **by hand** from the device data, and check them against the meter.
4. Run `python3 scripts/validate_fixtures.py` and the tests of every platform that has a reader for this device.
