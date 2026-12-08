# ESPHome energy adapters

The same adapters as in Node-RED, running on a small ESP32 module instead of a Raspberry Pi or Node-RED server. They publish the same message on MQTT topic `energy`, so the platform cannot tell them apart.

| Adapter | Reads from | Hardware | Docs |
| --- | --- | --- | --- |
| `p1-serial-to-mqtt-kinheimv0` | P1 port of the smart meter, through a cable | ESP32 + RJ12 cable | [README](docs/p1-serial-to-mqtt-kinheimv0/README.md) |
| `homewizard-http-to-mqtt-kinheimv0` | an existing HomeWizard Wi-Fi P1 meter, over Wi-Fi | ESP32 only | [README](docs/homewizard-http-to-mqtt-kinheimv0/README.md) |

How to flash and set up a module: **[FLASHING.md](FLASHING.md)**.

## Same structure as Node-RED

ESPHome **packages** play the role of Node-RED subflows. Each adapter file only combines packages:

```mermaid
flowchart LR
    subgraph Adapter file
      D[packages/common/device.yaml<br/>Wi-Fi, settings page, MQTT]
      C[packages/common/contract.yaml<br/>MeterReading globals]
      R1[packages/readers/p1-serial-reader.yaml]
      R2[packages/readers/homewizard-http-reader.yaml]
      W1[packages/writers/mqtt-kinheimv0-writer.yaml]
      W2[packages/writers/mqtt-json-writer.yaml]
    end
    R1 -- writes --> C
    R2 -- writes --> C
    C -- read by --> W1 --> B1[(MQTT: energy)]
    C -- read by --> W2 --> B2[(MQTT: energy-v1/...)]
```

| Part | Node-RED | ESPHome |
| --- | --- | --- |
| Contract | `MeterReading` message | global variables `mr_*` in `contract.yaml` (double precision) |
| Reader | subflow | package that only **writes** the `mr_*` globals |
| Writer | subflow | package that only **reads** the `mr_*` globals |
| Shared parser | `dsmr-telegram-parser.js` | `kinheim.h` (C++, tested on a PC) |
| Adapter | tab | adapter YAML file with `packages:` |
| Per-site settings | subflow properties | settings web page on the module |

## Files

```
esphome/
  adapters/
    p1-serial-to-mqtt-kinheimv0.yaml         adapter: P1 cable (packages only)
    homewizard-http-to-mqtt-kinheimv0.yaml   adapter: HomeWizard over Wi-Fi
  packages/
    common/device.yaml                       Wi-Fi, captive portal, settings page, MQTT
    common/contract.yaml                     MeterReading as globals + display sensors
    common/kinheim.h                         DSMR parser and helpers (C++)
    readers/p1-serial-reader.yaml
    readers/homewizard-http-reader.yaml
    writers/mqtt-kinheimv0-writer.yaml
    writers/mqtt-json-writer.yaml
  examples/                                  module files to copy into Home Assistant
  docs/<adapter>/README.md, DOCUMENTATION.md
  test/kinheim_test.cpp                      unit tests for kinheim.h, using ../fixtures
  FLASHING.md                                flashing and setup guide
  secrets.yaml.example                       the three device-protection keys
```

## Secrets

All operational secrets are entered on the module's web page after flashing:

- **Wi-Fi** network and password: through the setup hotspot (captive portal).
- **MQTT** broker, port, username and password, site ID, meter ID, HomeWizard address: on the settings page.

Only three device-protection keys are fixed when flashing, in `secrets.yaml`: the settings-page login, the setup-hotspot password and the OTA password. They protect the page and the firmware, so they cannot themselves be set from the page.

## Testing

```bash
npm run test:esphome      # compiles and runs esphome/test/kinheim_test.cpp with g++
esphome config esphome/adapters/p1-serial-to-mqtt-kinheimv0.yaml   # validates (needs esphome/adapters/secrets.yaml)
```

Both adapter files validate with ESPHome 2026.11.2. A full firmware build needs the ESP-IDF toolchain and is done when flashing (see FLASHING.md).
