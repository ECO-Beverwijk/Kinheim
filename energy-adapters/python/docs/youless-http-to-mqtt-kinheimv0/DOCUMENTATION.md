# youless-http-to-mqtt-kinheimv0 (Python) · Documentation

Version 0.2.0 · contract MeterReading v1 · Python 3.10+, standard library for HTTP and the settings page

## Structure

| Part | Module | Knows about |
| --- | --- | --- |
| Polling loop | `readers/http_dongle.py` | one request on start and at every interval boundary; failures send nothing |
| Reader | `readers/youless_http.py` | the YouLess API and its field names |
| Settings, page, runner | `settings.py`, `web.py`, `adapters/runner.py` | as in the [P1 documentation](../p1-serial-to-mqtt-kinheimv0/DOCUMENTATION.md#3-configuration-and-secrets) |
| Writers | `writers/` | shared with the other adapters |

## Field mapping

Identical to the Node-RED reader; see its [documentation](../../../nodered/adapters/youless-http-to-mqtt-kinheimv0/DOCUMENTATION.md). The timestamp is the moment of reading.

## Timing

`poll_readings` reads once right after (re)start and then at :00, :05, … (with `interval_min: 5`). Requests have a 5 s timeout. On a failure, `on_unreachable` is called.

## Testing

`pytest` covers: the fixture `fixtures/devices/youless/e.json` gives exactly `fixtures/meterreading/youless/e.json`; a missing tariff value gives nothing; the settings page on a real local server. An end-to-end run of the program (empty config → page → running → reading) passed against a simulated YouLess.

Not yet done: a test against a real YouLess and broker.
