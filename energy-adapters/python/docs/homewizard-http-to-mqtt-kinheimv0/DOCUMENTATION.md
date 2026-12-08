# homewizard-http-to-mqtt-kinheimv0 (Python) · Documentation

Version 0.2.0 · contract MeterReading v1 · Python 3.10+, standard library for HTTP and the settings page

## Structure

| Part | Module | Knows about |
| --- | --- | --- |
| Polling loop | `readers/http_dongle.py` | one request on start and at every interval boundary; failures send nothing |
| Reader | `readers/homewizard_http.py` | the HomeWizard API and its field names |
| Discovery | `discovery.py` | mDNS service `_hwenergy._tcp`, TXT `product_type=HWE-P1` |
| Settings, page, runner | `settings.py`, `web.py`, `adapters/runner.py` | as in the [P1 documentation](../p1-serial-to-mqtt-kinheimv0/DOCUMENTATION.md#3-configuration-and-secrets) |
| Writers | `writers/` | shared with the other adapters |

## Field mapping

Identical to the Node-RED reader; see its [documentation](../../../nodered/adapters/homewizard-http-to-mqtt-kinheimv0/DOCUMENTATION.md). The timestamp is the moment of reading.

## Timing

`poll_readings` reads once right after (re)start and then at :00, :05, … (with `interval_min: 5`). Requests have a 5 s timeout. On a failure, `on_unreachable` is called: if the address was found automatically, the next request searches again, so a new IP address after a router restart is picked up by itself.

## Testing

`pytest` covers: the fixture `fixtures/devices/homewizard/api-v1-data.json` gives exactly `fixtures/meterreading/homewizard/api-v1-data.json`; a missing tariff value gives nothing; polling on start and on boundaries with a fake clock; an unreachable meter; a real local HTTP server; the mDNS TXT record of a P1 meter; the settings page on a real local server. An end-to-end run of the program (empty config → page → running → reading) passed against a simulated HomeWizard.

Not yet done: a test against a real HomeWizard and broker.
