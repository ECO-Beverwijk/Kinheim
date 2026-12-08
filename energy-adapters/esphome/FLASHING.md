# Flashing and setting up an ESPHome energy adapter

This guide covers both ESPHome adapters. It takes about 20 minutes the first time.

There are three phases:

1. **Prepare** the files in ESPHome (once per installation).
2. **Flash** the module over USB (once per module; later updates go over Wi-Fi).
3. **Set up** Wi-Fi and MQTT on the module's own web page (no secrets in the firmware).

## What you need

- An **ESP32** module. The default is an **ESP32-C3** board (`esp32-c3-devkitm-1`); any ESP32 works if you change `board` in the adapter file. ESP8266 is not supported: it cannot do TLS to HiveMQ Cloud.
- A USB data cable (not a charge-only cable).
- Home Assistant with the **ESPHome Device Builder** add-on, *or* ESPHome on a PC (`pip install esphome`).
- A browser with Web Serial support (Chrome or Edge) for the first flash.

## 1. Prepare the files

### In Home Assistant

1. Install the add-on: *Settings* → *Add-ons* → *Add-on store* → **ESPHome Device Builder** → *Install* → *Start* → *Open web UI*.
2. Download **`energy-adapters-esphome.zip`** from the project website and unzip it into `/config/esphome/` on Home Assistant (with the *File editor*, *Studio Code Server* or *Samba share* add-on). It creates the folder `energy-adapters/`. With access to the repository you can instead copy its `esphome/` folder to `/config/esphome/energy-adapters/`.

   ```
   /config/esphome/
     secrets.yaml                       ← ESPHome's own secrets file (step 3)
     kinheim-p1-demo0004.yaml           ← one small file per module (step 4)
     energy-adapters/                   ← from the zip (or the repository's esphome/ folder)
       adapters/  packages/  examples/
   ```

3. In the Device Builder, click **Secrets** (top right) and add the three lines from `secrets.yaml.example`, with your own long random passwords:

   ```yaml
   web_password: "…"        # login for the module's settings page (user: admin)
   setup_ap_password: "…"   # password of the setup hotspot, at least 8 characters
   ota_password: "…"        # password for over-the-air updates
   ```

   These three only protect the module itself. Wi-Fi and MQTT credentials are **not** in the firmware.

4. **One small file per module**, directly in `/config/esphome/`, so it shows up in the Device Builder. Start from `energy-adapters/examples/`:

   ```yaml
   # /config/esphome/kinheim-p1-demo0004.yaml
   substitutions:
     device_name: kinheim-p1-demo0004     # unique; also the MQTT client ID
     kinheim_root: energy-adapters        # where the repository's esphome/ folder is
   packages:
     adapter: !include energy-adapters/adapters/p1-serial-to-mqtt-kinheimv0.yaml
   ```

   Other substitutions from the adapter file (`board`, `p1_rx_pin`, …) can be overridden here too. Updating the adapters later means replacing the `energy-adapters/` folder; the module files stay.

### On a PC instead

```bash
pip install esphome
cd esphome                                     # this folder of the repository
cp secrets.yaml.example adapters/secrets.yaml  # and fill in your own passwords
esphome config adapters/p1-serial-to-mqtt-kinheimv0.yaml   # check the configuration
```

## 2. Flash the module

### First time: over USB

In the Device Builder, click **Install** on the device and choose one of these:

- **Plug into this computer.** The module is connected to the computer with the browser. Needs Home Assistant over HTTPS (e.g. through Nabu Casa) for Web Serial to work.
- **Plug into the computer running ESPHome Device Builder.** The module is connected to the Home Assistant machine itself.
- **Manual download** → *Factory format*. Then open <https://web.esphome.io> in Chrome or Edge, click *Connect*, choose the module's port and *Install* the downloaded `.bin` file.

On a PC: `esphome run adapters/p1-serial-to-mqtt-kinheimv0.yaml` and choose the USB port.

The first build takes 5 to 15 minutes; later builds are faster.

If the module is not detected: hold the **BOOT** button while plugging in the USB cable, then release it.

### Later updates: over Wi-Fi

Once the module is on your network, **Install** → **Wirelessly** updates it without a cable, protected by `ota_password`.

## 3. Set up the module

### Wi-Fi

1. After flashing, the module has no Wi-Fi network. It opens a hotspot named **Kinheim P1 setup** or **Kinheim HomeWizard setup**.
2. Connect with a phone or laptop, using `setup_ap_password`.
3. A page opens by itself (otherwise browse to `http://192.168.4.1`). Choose your Wi-Fi network, enter its password and save.
4. The module connects to your network. The hotspot closes.

If the Wi-Fi network later becomes unreachable for one minute, the hotspot opens again, so you can choose another network.

### MQTT and identity

1. Browse to the module: `http://<device_name>.local` (e.g. `http://kinheim-p1-demo0004.local`) or its IP address from your router.
2. Log in with user **admin** and `web_password`.
3. Under **1. Settings**, fill in:

   | Field | Example |
   | --- | --- |
   | MQTT broker host | `broker.example.com` |
   | MQTT broker port | `8883` |
   | MQTT username | the broker user for this module |
   | MQTT password | the broker password (write-only: shows `********` once saved) |
   | Site ID | e.g. `demo0004` |
   | Meter ID | e.g. `mtr01` |
   | HomeWizard address | only for the HomeWizard adapter, e.g. `192.0.2.2` |

4. Press **Save and restart**. The module restarts and connects to the broker.
5. Check **3. Status**: *Status* should say "MQTT connected". Check **2. Latest reading** against the meter.
6. Switch on **Publish to ECO-Kinheim (energy)** to go live. Optionally switch on **Publish MeterReading (energy-v1)**.

Settings are stored in the module's flash memory and survive restarts and firmware updates. **Factory reset** (under *3. Status*) erases Wi-Fi and all settings.

## Security notes

- The MQTT password can be entered and replaced on the page, but never read back from it.
- The module publishes nothing to MQTT on its own, and does not listen to MQTT commands. Settings cannot be read or changed through the broker.
- The settings page uses digest authentication over plain HTTP on your local network. Anyone on the same network who knows `web_password` can change the settings. Use a strong password.
