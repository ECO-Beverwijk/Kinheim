# Security

## Principles

1. **No credentials in the repository or in build output.** Not in flows, firmware, config files or logs.
2. **Credentials are write-only** wherever a user enters them: a settings page never shows a saved password.
3. **Devices publish only on purpose.** Only writers publish to MQTT; settings are never exposed through the broker, and devices do not accept commands over MQTT.
4. **TLS to the broker** (port 8883) by default.

## Per platform

### Node-RED

| What | Where | Protection |
| --- | --- | --- |
| Broker credentials (editor) | broker node → `flows_cred.json` | encrypted with `credentialSecret` from `settings.js` |
| Broker credentials (settings page) | global context | plain text in `context/` when a file store is enabled; keep the Node-RED user directory private |
| Settings page | `/energy-adapters` | `httpNodeAuth` in `settings.js` (required) |

Never commit `flows_cred.json`, `settings.js` or the `context/` folder.

### ESPHome

| What | Where | Protection |
| --- | --- | --- |
| Wi-Fi network and password | setup hotspot → flash | hotspot password `setup_ap_password` |
| MQTT broker, user, password, site and meter IDs | module web page → flash | page login `web_password` (digest authentication); password write-only |
| Page login, hotspot password, OTA password | `secrets.yaml` when flashing | ESPHome's own secrets file; never committed |

MQTT `topic_prefix: null` and `discovery: false` keep every entity off the broker: no state topics, no command topics. *Factory reset* cannot be triggered over MQTT.

### Python

| What | Where | Protection |
| --- | --- | --- |
| MQTT password | settings page → `settings.json` (mode 600, systemd `StateDirectory` mode 700), or environment variable `MQTT_PASSWORD` | write-only on the page; file readable only by the service user |
| Settings-page login | environment variable `WEB_PASSWORD` | systemd `EnvironmentFile` with mode 600, or Docker `.env`; without it the page stays off |
| Settings page | `http://<pi>:8080` | HTTP Basic login, per-start form token against cross-site posts, values escaped; plain HTTP, so local network only |
| Everything else | YAML config file | no secrets; may be committed per site in a private repo |

The service runs as an unprivileged user in group `dialout`, with `ProtectSystem=strict`.

## Personal data

- Meter serial numbers (DSMR `0-0:96.1.1`) are never published; they only appear in local diagnostics.
- Fixtures contain made-up values; recorded real data must be stripped of serial numbers before it is committed.
- Readings are personal data of the household. Who may read the `energy` topic is decided on the broker (ACLs per site user).

## Reporting a problem

Report security issues privately to the maintainers (use GitHub's *Report a vulnerability* on the Kinheim repository), not in a public issue.
