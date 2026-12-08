# homewizard-http-to-mqtt-kinheimv0 (Python)

Reads an existing **HomeWizard Wi-Fi P1 meter** over the local network and publishes the readings over **MQTT** to ECO-Kinheim. No cable to the meter: the Pi only needs Wi-Fi.

```
HomeWizard ◄── HTTP every 5 min ── Pi [homewizard-http-reader] ──MeterReading──► [mqtt-kinheimv0-writer] ──► MQTT "energy"
```

Same field mapping and output as the [Node-RED adapter](../../../nodered/adapters/homewizard-http-to-mqtt-kinheimv0/README.md), checked against the same fixtures. Technical details: [DOCUMENTATION.md](DOCUMENTATION.md).

## Before you start

- **Switch on the local API** for the meter in the HomeWizard Energy app (Settings → Meters → your meter → Local API).
- The Pi and the HomeWizard must be on the same network.

## Finding the HomeWizard

- **Automatically:** leave the address empty. The adapter searches the network (mDNS, service `_hwenergy._tcp`) and uses the P1 meter it finds. If the meter later gets a new IP address, it is found again after a failed reading. Needs the `[discovery]` extra (`pip install "energy-adapters[discovery]"`).
- **With the button:** on the settings page press *Find HomeWizard on the network*, then *Use this one and save* next to your meter.
- **By hand:** fill in its IP address (e.g. `192.0.2.2`). Give it a fixed address in the router (DHCP reservation), otherwise it can change after a reboot.

If more than one HomeWizard P1 meter is found, nothing is chosen automatically: pick one on the page.

In Docker, automatic search needs `network_mode: host` (mDNS does not cross Docker's network).

## Install

Follow the [quick start](../../README.md#quick-start-on-a-raspberry-pi-zero-w). On the settings page choose **HomeWizard**, fill in the address (or find it), the MQTT broker, site ID and meter ID, and *Save*. Within 5 minutes *Status* shows the first reading.

## Settings

Everything can be set on the settings page. Config file keys, if you prefer a file ([example](../../config/examples/homewizard-http-to-mqtt-kinheimv0.yaml)):

| Key | Default | Meaning |
| --- | --- | --- |
| `adapter` | — | `homewizard-http-to-mqtt-kinheimv0` |
| `reader.http.address` | — | HomeWizard address; empty = find automatically |
| `reader.interval_min` | `5` | Minutes between readings, aligned to the clock |
| `site.site_id` / `site.meter_id` | — / `mtr01` | Identity in the message |
| `mqtt.*`, `writers[]` | | As in the [P1 adapter](../p1-serial-to-mqtt-kinheimv0/README.md) |

## Status on the page

| Status | Meaning |
| --- | --- |
| waiting for settings: … | fill in what is listed |
| running · HomeWizard at … | running; *last reading* shows the latest values |
| last error: HomeWizard not reachable | the request failed; nothing was sent for that interval. Wrong or changed address? |

## Known limitations

- One reading per interval; if the dongle is unreachable at that moment, that interval is skipped (the next reading carries the new meter totals, so no energy is lost).
- No buffer when the broker is unreachable, as in the other Python adapter.
