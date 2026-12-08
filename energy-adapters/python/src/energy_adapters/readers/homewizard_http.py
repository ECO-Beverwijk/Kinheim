# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Fred de Borst and contributors
# See NOTICE.md for additional terms.
"""homewizard-http-reader: HomeWizard Wi-Fi P1 meter over its local API v1.

The Python version of nodered/src/readers/homewizard-http-reader.js, with
the same field mapping (checked against fixtures/homewizard/).

Polls http://<address>/api/v1/data once per interval boundary (:00, :05,
...), using only the standard library (see http_dongle.py).
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable, Iterator
from typing import Any

from energy_adapters.contract import MeterReading, iso_utc, round3
from energy_adapters.readers.http_dongle import get_json, poll_readings

log = logging.getLogger(__name__)

TARIFFS = ("total_power_import_t1_kwh", "total_power_import_t2_kwh",
           "total_power_export_t1_kwh", "total_power_export_t2_kwh")


def _num(value: Any) -> float | None:
    """A number, or None for missing, empty or text (never a silent 0)."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str) and value.strip():
        try:
            return float(value)
        except ValueError:
            return None
    return None


def to_reading(data: dict[str, Any], site_id: str, meter_id: str, timestamp_ms: int) -> MeterReading | None:
    """Map an /api/v1/data response to a MeterReading. None if a tariff reading is missing or negative."""
    it1, it2, et1, et2 = (_num(data.get(k)) for k in TARIFFS)
    invalid = [k for k, v in zip(TARIFFS, (it1, it2, et1, et2)) if v is None or v < 0]
    if invalid:
        log.warning("HomeWizard: invalid meter reading: %s", ", ".join(invalid))
        return None

    # The meter's own totals include tariffs 3 and 4 on meters that have them.
    import_total = _num(data.get("total_power_import_kwh"))
    export_total = _num(data.get("total_power_export_kwh"))
    reading = MeterReading(
        site_id=site_id,
        meter_id=meter_id,
        source="homewizard-http",
        timestamp=iso_utc(timestamp_ms),
        energy_import_kwh=round3(import_total if import_total is not None else it1 + it2),
        energy_export_kwh=round3(export_total if export_total is not None else et1 + et2),
        energy_import_t1_kwh=round3(it1),
        energy_import_t2_kwh=round3(it2),
        energy_export_t1_kwh=round3(et1),
        energy_export_t2_kwh=round3(et2),
    )

    power = _num(data.get("active_power_w"))  # signed: negative = export
    if power is not None:
        reading.power_import_w = max(power, 0.0)
        reading.power_export_w = max(-power, 0.0)

    for phase in ("l1", "l2", "l3"):
        values: dict[str, float] = {}
        for key, field in ((f"active_voltage_{phase}_v", "voltageV"), (f"active_current_{phase}_a", "currentA"),
                           (f"active_power_{phase}_w", "powerW")):
            v = _num(data.get(key))
            if v is not None:
                values[field] = v
        if values:
            reading.phases[phase.upper()] = values

    gas = _num(data.get("total_gas_m3"))
    wifi = _num(data.get("wifi_strength"))
    if gas is not None:
        reading.extra["gasM3"] = round3(gas)
    if wifi is not None:
        reading.extra["wifiStrengthPct"] = wifi
    return reading


def fetch(address: str, timeout_s: float = 5.0) -> dict[str, Any]:
    """GET http://<address>/api/v1/data. Raises OSError or ValueError on failure."""
    data = get_json(f"http://{address}/api/v1/data", timeout_s)
    if not isinstance(data, dict):
        raise ValueError("response is not a JSON object")  # noqa: TRY004 - the poll loop handles ValueError
    return data


def homewizard_readings(site_id: str, meter_id: str, address: Callable[[], str | None], interval_min: int = 5,
                        should_stop: Callable[[], bool] = lambda: False,
                        on_unreachable: Callable[[], None] = lambda: None,
                        clock: Callable[[], float] = time.time, sleep: Callable[[float], None] = time.sleep,
                        get: Callable[[str], dict[str, Any]] = fetch,
                        read_on_start: bool = True) -> Iterator[MeterReading]:
    """One MeterReading per interval boundary from a HomeWizard P1 meter (see http_dongle.poll_readings)."""
    return poll_readings("HomeWizard", get, to_reading, site_id, meter_id, address, interval_min,
                         should_stop, on_unreachable, clock, sleep, read_on_start)
