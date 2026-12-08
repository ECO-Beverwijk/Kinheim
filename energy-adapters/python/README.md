# Python energy adapters

A small program for a Raspberry Pi (also the **Pi Zero W**), a server or a Docker host. It reads your meter and publishes the readings to ECO-Kinheim, with **its own settings page**: install it, start it, open `http://<pi>:8080` and fill in the rest. Same message on topic `energy` as the Node-RED and ESPHome variants.

## Three ways to connect the meter

| | Connection | Adapter | Docs |
| --- | --- | --- | --- |
| 1 | **HTTP dongle** on your network: HomeWizard Wi-Fi P1 meter (found automatically) or YouLess | `homewizard-http-to-mqtt-kinheimv0`, `youless-http-to-mqtt-kinheimv0` | [HomeWizard](docs/homewizard-http-to-mqtt-kinheimv0/README.md) · [YouLess](docs/youless-http-to-mqtt-kinheimv0/README.md) |
| 2 | **P1 USB cable** from the meter to the Pi | `p1-serial-to-mqtt-kinheimv0` on `/dev/ttyUSB0` | [P1 cable](docs/p1-serial-to-mqtt-kinheimv0/README.md) |
| 3 | **Serial cable on the Pi's GPIO pins** (with a small inverter) | `p1-serial-to-mqtt-kinheimv0` on `/dev/serial0` | [P1 cable, GPIO section](docs/p1-serial-to-mqtt-kinheimv0/README.md#3-serial-cable-on-the-gpio-pins) |

You choose the connection on the settings page; nothing has to be decided at install time.

## Quick start on a Raspberry Pi (Zero W)

```bash
# 1. Download and install (Raspberry Pi OS Lite, Bookworm; Python 3 is already there)
sudo apt install -y python3-venv unzip
sudo useradd --system --groups dialout energy
cd /tmp && wget https://eco-beverwijk.github.io/kinheim/energy-adapters/python/energy-adapters-python.zip
unzip -o energy-adapters-python.zip            # creates /tmp/energy-adapters
sudo python3 -m venv /opt/energy-adapters/venv
sudo /opt/energy-adapters/venv/bin/pip install "$(ls /tmp/energy-adapters/energy_adapters-*.whl)[discovery]"

# 2. Minimal config + the settings page's login password
sudo mkdir -p /etc/energy-adapters
sudo cp /tmp/energy-adapters/config/examples/kinheim.yaml /etc/energy-adapters/kinheim.yaml
sudo install -m 600 /dev/null /etc/energy-adapters/kinheim.env
echo 'WEB_PASSWORD=choose-a-long-password' | sudo tee /etc/energy-adapters/kinheim.env > /dev/null

# 3. Run as a service
sudo cp /tmp/energy-adapters/deploy/systemd/energy-adapter@.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now energy-adapter@kinheim
```

4. Open **`http://<pi>:8080`** (user `admin`, the password from step 2) and fill in:
   - the **meter connection** (and the dongle address, or press *Find HomeWizard on the network*);
   - the **MQTT broker**: host, username, **password**;
   - **site ID** and **meter ID**.
5. *Save*. The adapter restarts with the new settings; *Status* at the top shows what it is doing and the last reading.

The zip holds the program (a `.whl` file), the config examples and the systemd and Docker files. You can also install from a clone of Kinheim: `pip install "<clone>/energy-adapters/python[discovery]"`, with the files under `<clone>/energy-adapters/python/`.

The Docker files build from source, so they need a clone of the repository.

On a Pi Zero W the `pip install` takes a few minutes. `[discovery]` adds automatic HomeWizard search (package `zeroconf`); leave it out if you fill in the address yourself.

## The settings page

| Section | Fields |
| --- | --- |
| Status | state, meter connection, last reading, MQTT connection, last error, CRC errors |
| Meter connection | HomeWizard / YouLess / P1 USB cable / GPIO serial cable; dongle address; *Find HomeWizard on the network* |
| MQTT broker | host, port, TLS, username, password (write-only), client ID |
| Metering point | site ID, meter ID |
| Serial port | port (the page lists the ports found on the Pi), baud rate (115200 or 9600 for DSMR 2.2/3.0) |
| Publish to | ECO-Kinheim (`energy`), MeterReading JSON (`energy-v1/…`) |

- **Empty field = use the config file.** The config file's values are shown in grey. Values on the page win.
- **The password is write-only.** It is never sent back to the browser; leave it empty to keep it.
- **Login:** HTTP Basic authentication with user `admin` and `WEB_PASSWORD`. Without `WEB_PASSWORD` the page stays off (and the adapter runs from the config file only).
- **Storage:** `/var/lib/energy-adapters/<instance>/settings.json`, mode 600, readable only by the service user.
- **Nothing is sent** until a meter connection, MQTT host and site ID are known.

The page is plain HTTP on your local network. Use a long `WEB_PASSWORD` and do not expose port 8080 to the internet.

## Layout

```
python/
  pyproject.toml                  package "energy-adapters", command "energy-adapter", extra [discovery]
  src/energy_adapters/
    contract/                     MeterReading
    parsers/dsmr.py               DSMR parser (CRC16, telegrams, OBIS values)
    readers/p1_telegram.py        raw P1 data -> MeterReading per interval
    readers/p1_serial.py          serial port / socket transport, port detection
    readers/http_dongle.py        polling loop for HTTP dongles
    readers/homewizard_http.py    HomeWizard local API v1
    readers/youless_http.py       YouLess /e
    discovery.py                  find HomeWizard P1 meters (mDNS, optional)
    settings.py                   settings from the page: check, store, merge with the config file
    web.py                        the settings page (standard library only)
    writers/                      mqtt_kinheimv0.py, mqtt_json.py
    adapters/runner.py            runs the chosen adapter; restarts it when settings change
  config/examples/                kinheim.yaml (minimal) + one per adapter
  deploy/systemd/  deploy/docker/
  docs/<adapter>/                 README.md, DOCUMENTATION.md
  tests/                          pytest, using the shared fixtures/
```

## Development

```bash
cd python
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest              # readers against ../fixtures, settings, the web page on a real local server
ruff check src tests
```
