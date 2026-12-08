# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Fred de Borst and contributors
# See NOTICE.md for additional terms.
"""p1-telegram-reader: raw P1 data in, one MeterReading per interval out.

The Python version of nodered/src/readers/p1-telegram-reader.js, with the
same rules, so both give the same MeterReading for the same telegram
(checked against fixtures/).

It has no transport of its own: feed it the bytes from a serial port
(readers/p1_serial.py) or, later, a TCP socket.

How the snapshot moment is chosen: the meter sends a telegram every
1 s (DSMR 5) or 10 s (DSMR 4). Using the METER'S OWN CLOCK, the first
telegram within `tolerance_s` of an interval boundary (:00, :05, ...)
becomes the snapshot for that boundary. Each boundary is used once.
The MeterReading timestamp is the boundary; the exact meter time goes
into extra.meterTime.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable

from energy_adapters.contract import MeterReading, iso_utc, js_round, round3
from energy_adapters.parsers import dsmr

log = logging.getLogger(__name__)

_PHASES = {
    "L1": ("1-0:32.7.0", "1-0:31.7.0", "1-0:21.7.0", "1-0:22.7.0"),
    "L2": ("1-0:52.7.0", "1-0:51.7.0", "1-0:41.7.0", "1-0:42.7.0"),
    "L3": ("1-0:72.7.0", "1-0:71.7.0", "1-0:61.7.0", "1-0:62.7.0"),
}
_MAX_BUFFER = 20000


class P1TelegramReader:
    """Collects raw P1 data and returns MeterReadings at interval boundaries."""

    source = "p1-telegram"

    def __init__(
        self,
        site_id: str,
        meter_id: str,
        interval_min: int = 5,
        tolerance_s: int = 5,
        on_telegram: Callable[[str, dict[str, list[str]]], None] | None = None,
        clock_ms: Callable[[], int] = lambda: int(time.time() * 1000),
    ) -> None:
        if interval_min <= 0 or tolerance_s < 0 or not site_id or not meter_id:
            raise ValueError("check settings: interval_min > 0, tolerance_s >= 0, site_id and meter_id set")
        self.site_id = site_id
        self.meter_id = meter_id
        self.interval_ms = interval_min * 60_000
        self.tolerance_ms = tolerance_s * 1000
        self.on_telegram = on_telegram  # diagnostics: every valid telegram
        self.clock_ms = clock_ms  # only used for meters without a clock
        self.crc_errors = 0
        self._buffer = ""
        self._last_boundary: int | None = None
        self._last_import: float | None = None
        self._last_export: float | None = None

    def feed(self, data: bytes | str) -> list[MeterReading]:
        """Add a piece of raw P1 data. Returns the MeterReadings that became due (usually none)."""
        piece = data.decode("latin-1") if isinstance(data, bytes) else data
        buffer = self._buffer + piece
        if len(buffer) > _MAX_BUFFER:
            buffer = buffer[-5000:]  # safety: never grow without limit
        telegrams, self._buffer = dsmr.extract(buffer)
        readings = []
        for telegram in telegrams:
            reading = self._handle(telegram)
            if reading is not None:
                readings.append(reading)
        return readings

    def _handle(self, telegram: dsmr.Telegram) -> MeterReading | None:
        # 1. CRC check
        if not telegram.crc_ok():
            self.crc_errors += 1
            log.warning("P1 telegram dropped: CRC error (%d in total). Check cable and baud rate.", self.crc_errors)
            return None

        header, o = dsmr.parse(telegram.text)
        if self.on_telegram:
            self.on_telegram(header, o)

        # 2. Meter time; meters without a clock (DSMR 2.2) use this machine's clock
        meter_ms = dsmr.meter_time_ms((o.get("0-0:1.0.0") or [None])[0])
        time_ms = meter_ms if meter_ms is not None else self.clock_ms()

        # 3. Is this telegram the snapshot for an interval boundary?
        boundary = js_round(time_ms / self.interval_ms) * self.interval_ms
        if abs(time_ms - boundary) > self.tolerance_ms or boundary == self._last_boundary:
            return None

        reading = self.to_reading(o, boundary, meter_ms)
        if reading is None:
            return None  # not marked as sent: the next telegram in the window can try again

        if self._last_import is not None and reading.energy_import_kwh < self._last_import:
            log.warning("Import meter reading decreased: %s -> %s kWh", self._last_import, reading.energy_import_kwh)
        if self._last_export is not None and reading.energy_export_kwh < self._last_export:
            log.warning("Export meter reading decreased: %s -> %s kWh", self._last_export, reading.energy_export_kwh)
        self._last_import = reading.energy_import_kwh
        self._last_export = reading.energy_export_kwh
        self._last_boundary = boundary
        return reading

    def to_reading(self, o: dict[str, list[str]], timestamp_ms: int, meter_ms: int | None) -> MeterReading | None:
        """Map parsed OBIS objects to a MeterReading. None if a tariff reading is missing."""
        it1 = dsmr.obis(o, "1-0:1.8.1", "kWh")
        it2 = dsmr.obis(o, "1-0:1.8.2", "kWh")
        et1 = dsmr.obis(o, "1-0:2.8.1", "kWh")
        et2 = dsmr.obis(o, "1-0:2.8.2", "kWh")
        invalid = [c for c, v in (("1-0:1.8.1", it1), ("1-0:1.8.2", it2), ("1-0:2.8.1", et1), ("1-0:2.8.2", et2))
                   if v is None or v < 0]
        if invalid:
            log.warning("P1 telegram without valid meter reading: %s", ", ".join(invalid))
            return None

        reading = MeterReading(
            site_id=self.site_id,
            meter_id=self.meter_id,
            source=self.source,
            timestamp=iso_utc(timestamp_ms),
            energy_import_kwh=round3(it1 + it2),
            energy_export_kwh=round3(et1 + et2),
            energy_import_t1_kwh=round3(it1),
            energy_import_t2_kwh=round3(it2),
            energy_export_t1_kwh=round3(et1),
            energy_export_t2_kwh=round3(et2),
        )

        power_in = dsmr.obis(o, "1-0:1.7.0", "W")
        power_out = dsmr.obis(o, "1-0:2.7.0", "W")
        if power_in is not None:
            reading.power_import_w = js_round(power_in)
        if power_out is not None:
            reading.power_export_w = js_round(power_out)

        # Per phase: voltage, current, power as import minus export (signed)
        for name, (v_code, a_code, pin_code, pout_code) in _PHASES.items():
            values: dict[str, float] = {}
            voltage = dsmr.obis(o, v_code, "V")
            current = dsmr.obis(o, a_code, "A")
            pin = dsmr.obis(o, pin_code, "W")
            pout = dsmr.obis(o, pout_code, "W")
            if voltage is not None:
                values["voltageV"] = voltage
            if current is not None:
                values["currentA"] = current
            if pin is not None or pout is not None:
                values["powerW"] = js_round((pin or 0) - (pout or 0))
            if values:
                reading.phases[name] = values

        # Extra: exact meter time, and gas from the M-Bus channel whose device type is 3
        if meter_ms is not None:
            reading.extra["meterTime"] = iso_utc(meter_ms)
        for ch in range(1, 5):
            device_type = dsmr.value((o.get(f"0-{ch}:24.1.0") or [None])[0])
            if device_type and device_type[0] == 3:
                gas = dsmr.obis(o, f"0-{ch}:24.2.1", "m3", 1)  # value 0 = time, value 1 = reading
                if gas is not None:
                    reading.extra["gasM3"] = round3(gas)
                break
        return reading
