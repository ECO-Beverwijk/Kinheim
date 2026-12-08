# p1-serial-to-mqtt-kinheimv0 (ESPHome)

An ESP32 module plugged into the **P1 port** of the smart meter reads the meter directly and publishes the readings over **MQTT** to ECO-Kinheim. It replaces a Raspberry Pi with a P1 cable and Node-RED.

```
smart meter P1 port ──RJ12──► ESP32 [p1-serial-reader] ──contract──► [mqtt-kinheimv0-writer] ──► MQTT "energy"
                                                                └──► [mqtt-json-writer] (off) ──► MQTT "energy-v1/…"
```

Same message on `energy` as the Node-RED adapters, every 5 minutes (:00, :05, …). Technical details: [DOCUMENTATION.md](DOCUMENTATION.md).

## Hardware

- **ESP32-C3** board (default, e.g. ESP32-C3 SuperMini or DevKitM-1), or another ESP32.
- **RJ12 cable** (6P6C) to the P1 port.
- Optional: a 1 kΩ to 10 kΩ resistor and a 470–1000 µF capacitor (see below).

Ready-made ESP32 P1 boards also work; set `p1_rx_pin` to the pin they use.

### Wiring

The P1 port (RJ12, pin numbers as in the DSMR P1 standard). Diagrams differ in which side they count from, so check with a multimeter: on a DSMR 5 meter, pin 1 carries +5 V relative to pin 6.

| P1 pin | Signal | Connect to ESP32 |
| --- | --- | --- |
| 1 | +5 V (power, DSMR 5 only, max 250 mA) | 5V / VIN (optional, see *Power*) |
| 2 | Data request | P1 pin 1 (+5 V). The meter only sends while this is high |
| 3 | Data GND | GND |
| 4 | not connected | — |
| 5 | Data (open collector, inverted) | `GPIO7`, plus optionally a 1–10 kΩ resistor from GPIO7 to 3.3 V |
| 6 | Power GND | GND |

The data signal is inverted; the firmware handles that (`inverted: true`). Because the data line is open collector, the ESP's own pull-up to 3.3 V keeps the voltage safe; an external resistor makes the signal more reliable on long cables.

### Power

- **DSMR 5 meters** supply 5 V on pin 1, but at most 250 mA. An ESP32 can briefly draw more when Wi-Fi starts. Add a 470–1000 µF capacitor between 5V and GND, or power the module over USB.
- **DSMR 4 and older meters** supply little or no power: power the module over USB.

## Install

Follow **[FLASHING.md](../../FLASHING.md)** with the adapter `adapters/p1-serial-to-mqtt-kinheimv0.yaml`. In short:

1. Copy `examples/kinheim-p1-demo0004.yaml` per module, set `device_name`, and if needed `board` and `p1_rx_pin`.
2. Flash over USB from the ESPHome Device Builder in Home Assistant.
3. Connect to the hotspot **Kinheim P1 setup** and choose the Wi-Fi network.
4. Open `http://kinheim-p1-demo0004.local`, log in, enter the MQTT settings, Site ID and Meter ID, press **Save and restart**.
5. Plug in the P1 cable. Under **2. Latest reading** the meter readings appear and *Age of latest reading* stays below 10 seconds.
6. Switch on **Publish to ECO-Kinheim (energy)**.

## Settings

**On the module's page** (stored in the module, no reflashing needed):

| Setting | Meaning |
| --- | --- |
| MQTT broker host / port | e.g. `broker.example.com`, `8883` |
| MQTT username / password | password is write-only |
| Site ID / Meter ID | identity in the message, e.g. `demo0004` / `mtr01` |
| Publish to ECO-Kinheim (energy) | off by default; switch on to go live |
| Publish MeterReading (energy-v1) | off by default |

**In the module file** (needs reflashing):

| Substitution | Default | Meaning |
| --- | --- | --- |
| `device_name` | `kinheim-p1` | Unique per module; also the MQTT client ID |
| `board` | `esp32-c3-devkitm-1` | ESP32 board type |
| `p1_rx_pin` | `GPIO7` | Pin connected to P1 data (pin 5) |
| `interval_minutes` | `5` | Minutes between messages, aligned to the clock |

## Status on the page

| Status | Meaning |
| --- | --- |
| Not configured | MQTT settings missing; fill them in and press *Save and restart* |
| MQTT connected / OK | running; *Last published* shows the last message time |
| Not sent: no complete reading yet | no valid telegram received; check the cable and pin 2 (request) |
| Not sent: latest reading is too old | telegrams stopped for over 60 s; check the cable |
| Not sent: MQTT not connected | broker unreachable or wrong credentials |

## Known limitations

- Old DSMR 2.2 / 3.0 meters use 9600 baud, 7E1; change `baud_rate` in `packages/readers/p1-serial-reader.yaml`.
- Belgian meters: tariff 1 is the day (peak) tariff, the opposite of the Netherlands. The adapter maps `1.8.1` to `imp_low_kwh` as in the Node-RED adapter.
- Encrypted P1 ports (e.g. Luxembourg) are not supported in this configuration.
