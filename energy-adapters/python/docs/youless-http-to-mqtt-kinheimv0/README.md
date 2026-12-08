# youless-http-to-mqtt-kinheimv0 (Python)

Reads a **YouLess LS120** on the meter's P1 port over the local network and publishes the readings over **MQTT** to ECO-Kinheim. No cable to the meter: the Pi only needs network access to the YouLess.

```
YouLess ◄── HTTP every 5 min ── Pi [youless-http-reader] ──MeterReading──► [mqtt-kinheimv0-writer] ──► MQTT "energy"
```

Same field mapping and output as the [Node-RED adapter](../../../nodered/adapters/youless-http-to-mqtt-kinheimv0/README.md), checked against the same fixtures. Technical details: [DOCUMENTATION.md](DOCUMENTATION.md).

## Before you start

- Find the YouLess's IP address in your router, and give it a fixed address there (DHCP reservation).
- Check it in a browser: `http://<address>/e` shows a line of JSON with `p1`, `p2`, `n1`, `n2`.

## Address

Fill in the address on the settings page (e.g. `192.0.2.11`, or `192.0.2.11:8080` for another port). A YouLess cannot be found automatically.

## Install

Follow the [quick start](../../README.md#quick-start-on-a-raspberry-pi-zero-w). On the settings page choose **YouLess**, fill in the address, the MQTT broker, site ID and meter ID, and *Save*. Within 5 minutes *Status* shows the first reading.

## Settings

Everything can be set on the settings page. Config file keys, if you prefer a file ([example](../../config/examples/youless-http-to-mqtt-kinheimv0.yaml)):

| Key | Default | Meaning |
| --- | --- | --- |
| `adapter` | — | `youless-http-to-mqtt-kinheimv0` |
| `reader.http.address` | — | YouLess address |
| `reader.interval_min` | `5` | Minutes between readings, aligned to the clock |
| `site.site_id` / `site.meter_id` | — / `mtr01` | Identity in the message |
| `mqtt.*`, `writers[]` | | As in the [P1 adapter](../p1-serial-to-mqtt-kinheimv0/README.md) |

## Status on the page

| Status | Meaning |
| --- | --- |
| waiting for settings: … | fill in what is listed |
| running · YouLess at … | running; *last reading* shows the latest values |
| last error: YouLess not reachable | the request failed; nothing was sent for that interval. Wrong or changed address? |

## Known limitations

- One reading per interval; if the dongle is unreachable at that moment, that interval is skipped (the next reading carries the new meter totals, so no energy is lost).
- No buffer when the broker is unreachable, as in the other Python adapter.
