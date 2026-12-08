# p1-serial-to-mqtt-kinheimv0 (Python) · Documentation

Version 0.2.0 · contract MeterReading v1 · Python 3.10+

## 1. Structure

| Part | Module | Knows about | Does not know about |
| --- | --- | --- | --- |
| Transport | `readers/p1_serial.py` | serial port (USB `/dev/ttyUSB0`, GPIO `/dev/serial0`) or socket URL, reconnect with backoff, port detection | P1 format, MQTT |
| Parser | `parsers/dsmr.py` | DSMR telegrams, CRC16, OBIS values, meter time | Python adapters, MQTT |
| Reader | `readers/p1_telegram.py` | OBIS codes, units, interval selection | MQTT, ECO-Kinheim |
| Contract | `contract/__init__.py` | `MeterReading` and its JSON form | source and target |
| Writer | `writers/mqtt_kinheimv0.py` | targets/kinheim-v0 | P1 |
| Writer | `writers/mqtt_json.py` | MeterReading JSON on `energy-v1/…` | P1 |
| Settings | `settings.py`, `web.py` | the settings page, storage (mode 600), merging with the config file | device and target formats |
| Runner | `adapters/runner.py` | waits for complete settings, runs the adapter, restarts it when settings change | device and target formats |

## 2. Behaviour

The reader follows exactly the rules of the Node-RED `p1-telegram-reader` (see its [documentation, §2](../../../nodered/adapters/p1-serial-to-mqtt-kinheimv0/DOCUMENTATION.md#2-how-the-reader-works)):

1. Pieces from the port are buffered; complete telegrams are taken out, with the CRC arriving in a later piece if needed.
2. Telegrams with a wrong CRC are dropped and counted.
3. The meter clock decides the snapshot: the first telegram within `tolerance_s` of a boundary, once per boundary. Meters without a clock use the machine clock.
4. A missing tariff reading means no reading for that telegram; the next one in the window can try again.
5. Output fields, rounding and JSON text are identical to Node-RED, down to `1717` instead of `1717.0` and half-up rounding (`Math.round`) instead of Python's half-to-even.

The writers translate and publish. Publishing happens after a random 1–5 s delay on a timer thread, so the serial port keeps being read meanwhile; a blocked reader would overflow the port's buffer and cause CRC errors.

The MQTT client (paho-mqtt 2) connects in the background with TLS and reconnects by itself (1 s up to 60 s). A reading that is due while the client is disconnected is logged as "publish failed" and not retried.

## 3. Configuration and secrets

Settings come from two places, the settings page winning where it has a value:

| Setting | Settings page | Config file |
| --- | --- | --- |
| Meter connection (USB cable / GPIO cable) | ✓ | `adapter` |
| Serial port, baud rate | ✓ | `reader.serial.*` |
| MQTT host, port, TLS, username, client ID | ✓ | `mqtt.*` |
| MQTT password | ✓ (write-only, stored mode 600) | environment variable `MQTT_PASSWORD` |
| Site ID, meter ID | ✓ | `site.*` |
| Writers on/off | ✓ | `writers[].enabled` |
| Interval, tolerance, topics, QoS, jitter | — | `reader.*`, `writers[].*` |
| Settings-page login | — | environment variable `WEB_PASSWORD` |

The USB and GPIO choices only differ in the default port: `/dev/ttyUSB0` or `/dev/serial0`. Choosing 9600 baud also sets 7 data bits and even parity (DSMR 2.2/3.0).

If the meter connection, MQTT host or site ID is missing, the program waits (the page stays available) and *Status* says what is missing. A username without a password is shown as an error on the page instead of connecting without one.

## 4. Testing

```bash
cd python && pytest
```

| Test | Checks |
| --- | --- |
| `test_dsmr.py` | CRC check value, winter/summer time, CRC split over pieces, bad CRC, old telegram without CRC, units |
| `test_p1_reader.py` | `fixtures/devices/dsmr/*` give exactly `fixtures/meterreading/dsmr/*`, also when fed in 7-byte pieces; one reading per boundary |
| `test_writers.py` | every `fixtures/meterreading/*` gives exactly `fixtures/kinheim-v0/*`, including JSON text; version and tariff checks; schema validation |

A smoke test of the runner over `socket://` with the DSMR fixture produced the expected reading and handled an unreachable broker. Not yet done: a run on a real meter and broker.

## 5. Differences from the other variants

| Topic | Node-RED | ESPHome | Python |
| --- | --- | --- | --- |
| Snapshot clock | meter | module (SNTP) | meter |
| Per-phase values | yes | no | yes |
| Diagnostics of every telegram | second output | log | `on_telegram` callback (not used by the runner yet) |
| Network dongle | `tcp in` node | — | `socket://host:port` |
