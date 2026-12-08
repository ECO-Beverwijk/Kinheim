# Contracts

The formats between readers and writers. Every platform implements the same contracts.

| Contract | Version | File | Status |
| --- | --- | --- | --- |
| MeterReading | 1 | [`meterreading/v1.schema.json`](meterreading/v1.schema.json) | in use |
| BatteryState | — | `batterystate/v1.schema.json` | planned (home batteries, VPP) |
| ChargerSession | — | `chargersession/v1.schema.json` | planned (charge points) |

Rules (see [docs/adapter-guidelines.md](../docs/adapter-guidelines.md#3-the-contract-meterreading)):

- A new **optional** field keeps the version. A removed, renamed or re-typed field, or a new **required** field, needs a new version folder (`v2`), next to `v1`.
- Readers write the highest version they know; writers accept every version up to their own.
- A change here needs review from a maintainer (see the Kinheim `CONTRIBUTING.md`) and new or updated fixtures.
