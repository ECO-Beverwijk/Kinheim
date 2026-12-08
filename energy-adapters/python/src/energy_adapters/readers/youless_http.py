# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Fred de Borst and contributors
# See NOTICE.md for additional terms.
"""youless-http-reader: YouLess dongle (LS120) over HTTP.

The Python version of nodered/src/readers/youless-http-reader.js, with the
same field mapping (checked against fixtures/youless/).

What the YouLess returns on /e (relevant fields):
    p1 / p2  import meter reading, tariff 1 (low) / tariff 2 (normal)  [kWh]
    n1 / n2  export meter reading, tariff 1 / tariff 2                 [kWh]
    pwr      current net power [W]; negative when exporting
    gas      gas meter reading [m³]
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable, Iterator
from typing import Any

from energy_adapters.contract import MeterReading, iso_utc, round3
from energy_adapters.readers.http_dongle import get_json, poll_readings

log = logging.getLogger(__name__)


def _num(value: Any) -> float | None:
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


def to_reading(data: Any, site_id: str, meter_id: str, timestamp_ms: int) -> MeterReading | None:
    """Map a /e response ([ { ... } ]) to a MeterReading. None if a meter reading is missing or negative."""
    if isinstance(data, list):
        data = data[0] if data else None
    if not isinstance(data, dict):
        log.warning("YouLess: response contains no readings")
        return None
    p1, p2, n1, n2 = (_num(data.get(k)) for k in ("p1", "p2", "n1", "n2"))
    invalid = [k for k, v in zip(("p1", "p2", "n1", "n2"), (p1, p2, n1, n2)) if v is None or v < 0]
    if invalid:
        log.warning("YouLess: invalid meter reading: %s", ", ".join(invalid))
        return None

    reading = MeterReading(
        site_id=site_id, meter_id=meter_id, source="youless-http", timestamp=iso_utc(timestamp_ms),
        energy_import_kwh=round3(p1 + p2), energy_export_kwh=round3(n1 + n2),
        energy_import_t1_kwh=round3(p1), energy_import_t2_kwh=round3(p2),
        energy_export_t1_kwh=round3(n1), energy_export_t2_kwh=round3(n2),
    )
    pwr = _num(data.get("pwr"))
    if pwr is not None:
        reading.power_import_w = max(pwr, 0.0)
        reading.power_export_w = max(-pwr, 0.0)
    gas = _num(data.get("gas"))
    if gas is not None:
        reading.extra["gasM3"] = round3(gas)
    return reading


def fetch(address: str, timeout_s: float = 5.0) -> Any:
    """GET http://<address>/e."""
    return get_json(f"http://{address}/e", timeout_s)


def youless_readings(site_id: str, meter_id: str, address: Callable[[], str | None], interval_min: int = 5,
                     should_stop: Callable[[], bool] = lambda: False,
                     on_unreachable: Callable[[], None] = lambda: None,
                     clock: Callable[[], float] = time.time, sleep: Callable[[float], None] = time.sleep,
                     get: Callable[[str], Any] = fetch, read_on_start: bool = True) -> Iterator[MeterReading]:
    """One MeterReading per interval boundary from a YouLess (see http_dongle.poll_readings)."""
    return poll_readings("YouLess", get, to_reading, site_id, meter_id, address, interval_min,
                         should_stop, on_unreachable, clock, sleep, read_on_start)
