# p1-serial-to-mqtt-kinheimv0 (Python)

Reads the smart meter's **P1 port** through a cable and publishes the readings over **MQTT** to ECO-Kinheim. Two kinds of cable, one reader:

| | Cable | Port | Extra hardware |
| --- | --- | --- | --- |
| 2 | **P1 USB cable** (FTDI, inverts the signal itself) | `/dev/ttyUSB0` | none |
| 3 | **Serial cable on the Pi's GPIO pins** | `/dev/serial0` | one transistor and three resistors, or a ready-made P1 inverter board |

A P1 **network dongle** (ser2net) also works: port `socket://<host>:<port>`.

The Python counterpart of the [Node-RED adapter](../../../nodered/adapters/p1-serial-to-mqtt-kinheimv0/README.md): same rules, same output, checked against the same fixtures. Technical details: [DOCUMENTATION.md](DOCUMENTATION.md).

## Install

Follow the [quick start](../../README.md#quick-start-on-a-raspberry-pi-zero-w). On the settings page choose **P1 USB cable** or **Serial cable on the Pi's GPIO pins**, fill in the MQTT broker, site ID and meter ID, *Save*. The page lists the serial ports it finds on the Pi.

Stop any other program on the same port first (e.g. a Node-RED flow): only one program can open it.

## 2. P1 USB cable

Plug the cable into the meter's P1 port and the Pi's USB port. With a Pi Zero W you need a micro-USB OTG adapter. Check that it is seen:

```bash
ls -l /dev/ttyUSB0 /dev/serial/by-id/
```

`/dev/serial/by-id/…` is a stable name that does not change when you plug in other USB devices; you can choose it on the settings page.

## 3. Serial cable on the GPIO pins

The P1 data signal is **inverted** and **open collector**, and the Pi's UART cannot invert it, so a small inverter sits in between.

### Wiring

```
P1 port (RJ12)                          Raspberry Pi GPIO header
pin 1  +5V ─────────────┐
pin 2  Data request ────┘  (tie to pin 1: the meter only sends while this is high)
pin 3  Data GND ─────────────────────────────── pin 6  GND
pin 5  Data ──┬── 10 kΩ ── 3.3 V (pin 1)
              └── 4.7 kΩ ── base   NPN (BC547 / 2N3904)
                            emitter ─────────── GND (pin 6)
                            collector ──┬────── pin 10  GPIO15 / RXD
                                        └─ 10 kΩ ── 3.3 V (pin 1)
```

- **Never connect the meter's 5 V (P1 pin 1) to the Pi's GPIO pins.** The data line is only pulled up to the Pi's 3.3 V.
- The transistor turns the inverted P1 signal into the normal UART signal.
- Ready-made "P1 to TTL" or "P1 inverter" boards do the same.
- Check the P1 pin numbers with a multimeter: on a DSMR 5 meter pin 1 carries +5 V relative to pin 6.

### Enable the UART (once)

```bash
sudo raspi-config
#   Interface Options -> Serial Port
#   "login shell over serial?"  -> No
#   "serial port hardware enabled?" -> Yes
```

On a Pi Zero W, `/dev/serial0` is the "mini UART" by default (the good UART is used by Bluetooth). For a more reliable signal, give the good UART to the GPIO pins. Add this line to `/boot/firmware/config.txt`:

```
dtoverlay=disable-bt
```

Then run `sudo systemctl disable hciuart` and reboot. Check with `ls -l /dev/serial0` that it exists.

### On the settings page

Choose **Serial cable on the Pi's GPIO pins**. The serial port can stay empty (`/dev/serial0` is used). Baud rate: 115200 for DSMR 4 and 5, 9600 for DSMR 2.2/3.0.

## Settings

All settings can be made on the settings page; the config file is optional (start from [`config/examples/kinheim.yaml`](../../config/examples/kinheim.yaml)). The config file keys, for those who prefer a file:


| Key | Default | Meaning |
| --- | --- | --- |
| `site.site_id` / `site.meter_id` | — / `mtr01` | Identity in the message |
| `reader.interval_min` | `5` | Minutes between readings, on the meter clock |
| `reader.tolerance_s` | `5` | How far from the boundary a telegram may be |
| `reader.serial.port` | `/dev/ttyUSB0` | Device, or `socket://192.0.2.50:8088` for a network dongle |
| `reader.serial.baudrate` … `stopbits` | `115200`, `8`, `N`, `1` | DSMR 4/5. DSMR 2.2/3.0: `9600`, `7`, `E`, `1` |
| `mqtt.host` / `port` / `tls` | — / `8883` / `true` | Broker |
| `mqtt.username` | — | Or environment variable `MQTT_USERNAME` |
| `mqtt.password_env` | `MQTT_PASSWORD` | Name of the environment variable with the password |
| `mqtt.client_id` | `<adapter>-<site_id>` | Unique per running adapter |
| `writers[].enabled` | `false` | Switch a writer on |
| `writers[].topic` / `prefix`, `qos`, `jitter_min_s`, `jitter_max_s` | as in Node-RED | Writer settings |

## Known limitations

- No buffer: if the broker is unreachable when a reading is due, that reading is logged and skipped. The next reading carries the new meter totals, so no energy is lost, only a point in time.
- Belgian meters: tariff 1 is the peak tariff; mapped as-is, as in the other variants.
