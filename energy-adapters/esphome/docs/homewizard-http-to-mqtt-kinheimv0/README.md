# homewizard-http-to-mqtt-kinheimv0 (ESPHome)

An ESP32 module reads an existing **HomeWizard Wi-Fi P1 meter** over Wi-Fi and publishes the readings over **MQTT** to ECO-Kinheim. No wiring: the module only needs power and Wi-Fi. It replaces a Node-RED server polling the HomeWizard.

```
HomeWizard P1 meter ◄──HTTP /api/v1/data── ESP32 [homewizard-http-reader] ──contract──► [mqtt-kinheimv0-writer] ──► MQTT "energy"
                                                                              └──► [mqtt-json-writer] (off) ──► MQTT "energy-v1/…"
```

Same message on `energy` as the Node-RED adapters, every 5 minutes (:00, :05, …). Technical details: [DOCUMENTATION.md](DOCUMENTATION.md).

## Before you start

- **Enable the local API** for this meter in the HomeWizard Energy app. Without it the meter does not answer on `/api/v1/data`.
- **Give the HomeWizard a fixed IP address** with a DHCP reservation in the router. The Node-RED flow for this meter noted that it gets a new address after a reboot.
- The ESP32 and the HomeWizard must be on the same network.

## Hardware

Any **ESP32** board with USB power. The default is an ESP32-C3 (`esp32-c3-devkitm-1`). Place it where Wi-Fi reaches both the router and, through the router, the HomeWizard.

## Install

Follow **[FLASHING.md](../../FLASHING.md)** with the adapter `adapters/homewizard-http-to-mqtt-kinheimv0.yaml`. In short:

1. Copy `examples/kinheim-hw-demo0002.yaml` per module, set `device_name`, and if needed `board`.
2. Flash over USB from the ESPHome Device Builder in Home Assistant.
3. Connect to the hotspot **Kinheim HomeWizard setup** and choose the Wi-Fi network.
4. Open `http://kinheim-hw-demo0002.local`, log in, enter the MQTT settings, Site ID, Meter ID and **HomeWizard address** (e.g. `192.0.2.2`), press **Save and restart**.
5. Under **2. Latest reading** the meter readings appear and *Age of latest reading* stays below 20 seconds. Compare with the HomeWizard Energy app.
6. Switch on **Publish to ECO-Kinheim (energy)**.

## Settings

**On the module's page** (stored in the module, no reflashing needed):

| Setting | Meaning |
| --- | --- |
| MQTT broker host / port | e.g. `broker.example.com`, `8883` |
| MQTT username / password | password is write-only |
| Site ID / Meter ID | identity in the message, e.g. `demo0002` / `mtr01` |
| HomeWizard address | IP address or hostname of the HomeWizard, without `http://` |
| Publish to ECO-Kinheim (energy) | off by default; switch on to go live |
| Publish MeterReading (energy-v1) | off by default |

The HomeWizard address takes effect immediately; MQTT changes need **Save and restart**.

**In the module file** (needs reflashing):

| Substitution | Default | Meaning |
| --- | --- | --- |
| `device_name` | `kinheim-hw` | Unique per module; also the MQTT client ID |
| `board` | `esp32-c3-devkitm-1` | ESP32 board type |
| `interval_minutes` | `5` | Minutes between messages, aligned to the clock |
| `hw_poll_interval` | `10s` | How often the HomeWizard is read |

## Status on the page

| Status | Meaning |
| --- | --- |
| Not configured | MQTT settings missing |
| MQTT connected / OK | running; *Last published* shows the last message time |
| Not sent: no complete reading yet | HomeWizard not answered yet; check address and local API |
| Not sent: latest reading is too old | HomeWizard unreachable for over 60 s; IP changed? |
| Not sent: MQTT not connected | broker unreachable or wrong credentials |

## Known limitations

- Only the local API v1 (plain HTTP). Newer HomeWizard firmware also offers API v2 (HTTPS with a token); that would be a separate reader.
- If the HomeWizard itself is offline, its own readings stop too: there is nothing to publish.
