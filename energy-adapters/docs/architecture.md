# Architecture

## One idea, three platforms

Every adapter is **reader → contract → writer(s)**. The platform only changes how the parts are packaged:

| Concept | Node-RED | ESPHome | Python |
| --- | --- | --- | --- |
| Contract `MeterReading` | JSON message in `msg.payload` | `mr_*` global variables (double) | `MeterReading` dataclass, `to_dict()` |
| Shared parser | `src/parsers/*.js` | `packages/common/kinheim.h` | `energy_adapters/parsers/` |
| Reader | subflow | package that writes the globals | class in `readers/` |
| Transport | node in the adapter tab (http request, serial in, tcp in, HA nodes) | ESPHome component (uart + dsmr, http_request) | `p1_serial` (USB, GPIO UART, socket) or `http_dongle` (urllib) |
| Writer | subflow | package that reads the globals | class in `writers/` |
| Adapter | tab | YAML file with `packages:` | config file + runner |
| Per-site settings | settings page `/energy-adapters`, or subflow properties | module web page | settings page `:8080`, or config file |
| Credentials | settings page or broker node (encrypted) | module web page (write-only) | settings page (write-only, file mode 600) or environment variable |

## Repository layout and why

```
contracts/   targets/   fixtures/   docs/        shared by all platforms
nodered/     esphome/   python/                  one folder per platform
```

- **Platform first.** Each platform builds, tests and deploys differently, and has its own CI workflow with path filters.
- **Same inner layout.** Inside each platform: parsers, readers, writers, adapters, docs, tests. Someone who knows one platform finds their way in another.
- **Same names.** An adapter has the same name on every platform (`p1-serial-to-mqtt-kinheimv0`). The adapter matrix in the root README is names × platforms.
- **One source, many downloads.** In Node-RED every part exists once in `src/`; `build.py` generates one ready-to-import file per adapter, a full set and a composer page in `dist/`. Repetition only exists in generated files, which CI checks are up to date.
- **Shared fixtures.** `fixtures/devices/` holds real-format device data; `fixtures/meterreading/` and `fixtures/kinheim-v0/` hold the expected results. Every platform's tests read them. If one platform drifts, its CI fails.
- **Contracts are versioned by folder** (`meterreading/v1`). A breaking change adds `v2` next to `v1`; readers and writers migrate one at a time.
- **Targets are documented separately.** `targets/kinheim-v0/` describes a format the platform owns; our writers implement it but do not define it.

## Data flow and timing

1. The reader gets device data: polled every interval (HTTP), pushed by the device (P1 telegrams every 1–10 s) or pushed by Home Assistant.
2. It validates the data (CRC, required values, units) and builds one `MeterReading` per interval boundary (:00, :05, …). Invalid or stale data produces nothing; old values are never re-sent with a new timestamp.
3. Each writer checks the contract (version, required fields), translates it, waits a random 1–5 s (so not all sites publish at once) and publishes.

## Test pyramid

| Level | Where | Runs in CI |
| --- | --- | --- |
| Fixtures valid against schemas | `scripts/validate_fixtures.py` | `contracts.yml` |
| Parsers, readers, writers against fixtures | `nodered/test`, `esphome/test`, `python/tests` | per platform |
| Configuration valid / firmware builds | `esphome config`, `esphome compile` | `esphome.yml` |
| Real device and broker | manual, per adapter's DOCUMENTATION.md §Testing | no |
