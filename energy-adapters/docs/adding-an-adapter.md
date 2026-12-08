# Adding an adapter

Read [adapter-guidelines.md](adapter-guidelines.md) first. This page is the step-by-step version.

## 1. Decide what is new

| You want | You add |
| --- | --- |
| An existing adapter on another platform | the reader and adapter wiring on that platform; reuse fixtures and writers |
| A new device | fixtures + a reader (+ a parser if the format needs one) |
| A new target | a `targets/<name>/` description + a writer |
| A new kind of measurement (battery, charger) | a new contract in `contracts/<name>/v1.schema.json` first |

Name it with the patterns from the guidelines, the same on every platform, e.g. `sunspec-modbustcp-to-mqtt-kinheimv0`.

## 2. Fixtures first

1. Record real data from the device; remove serial numbers and other personal data.
2. Add it to `fixtures/devices/<device>/`.
3. Write the expected `fixtures/meterreading/<device>/<name>.json` and `fixtures/kinheim-v0/<device>/<name>.json` **by hand**, checked against the meter's display.
4. `npm run test:fixtures`.

## 3. Build it on the platform

### Node-RED

1. `nodered/src/readers/<reader>.js` (and `parsers/` if needed). Start with `registerAdapter(...)` and use `adapterSetting(...)` for site ID, meter ID and device address, so the settings page works.
2. Add the subflow and an adapter tab in `nodered/build.py`; give the reader instance a unique `ADAPTER_ID`.
3. Tests in `nodered/test/` that run the fixtures through the reader.
4. Add a bundle entry in `BUNDLES` in `build.py`, so it gets its own download and appears in the composer.
5. `npm test && npm run build`; commit the source and the rebuilt `nodered/dist/`.

### ESPHome

1. `esphome/packages/readers/<reader>.yaml` that only writes the `mr_*` globals. Shared C++ goes into `packages/common/kinheim.h`, with tests in `esphome/test/` against the fixtures.
2. `esphome/adapters/<adapter>.yaml` combining `device`, `contract`, the reader and the writers; an example module file in `esphome/examples/`.
3. `esphome config esphome/adapters/<adapter>.yaml`.

### Python

1. `python/src/energy_adapters/readers/<reader>.py` returning `MeterReading` objects.
2. Wire it in `adapters/runner.py`; config example in `python/config/examples/`.
3. Tests in `python/tests/` against the fixtures; `pytest`.

## 4. Document

Per adapter and platform, a `README.md` (what it does, install, settings, status, limitations) and a `DOCUMENTATION.md` (structure, field mapping, error handling, testing, differences from other platforms). Copy an existing pair as a template. Add the adapter to the matrix in the root `README.md` and to `CHANGELOG.md`.

## 5. Pull request

The PR template contains the guidelines checklist. CI runs only the platforms you changed, plus everything when `contracts/` or `fixtures/` changed.
