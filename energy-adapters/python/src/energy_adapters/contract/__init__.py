# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Fred de Borst and contributors
# See NOTICE.md for additional terms.
"""The MeterReading contract (contracts/meterreading/v1.schema.json).

Readers create MeterReading objects; writers only read them. A reader and
a writer never refer to each other.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

SCHEMA_VERSION = 1


def js_round(value: float) -> int:
    """Round half up, like JavaScript Math.round (Python's round() rounds half to even)."""
    return math.floor(value + 0.5)


def round3(value: float) -> float:
    """Round to 3 decimals (1 Wh), half up, like the other platforms."""
    return math.floor(value * 1000 + 0.5) / 1000


def iso_utc(epoch_ms: int) -> str:
    """Milliseconds since 1970 -> '2025-12-08T10:35:00.000Z' (same format as JavaScript toISOString)."""
    dt = datetime.fromtimestamp(epoch_ms / 1000, tz=timezone.utc)
    return dt.strftime("%Y-%m-%dT%H:%M:%S.") + f"{epoch_ms % 1000:03d}Z"


@dataclass
class MeterReading:
    """One meter reading. Units are in the field names; unknown optional values are None."""

    meter_id: str
    source: str
    timestamp: str
    energy_import_kwh: float
    energy_export_kwh: float
    site_id: str | None = None
    energy_import_t1_kwh: float | None = None
    energy_import_t2_kwh: float | None = None
    energy_export_t1_kwh: float | None = None
    energy_export_t2_kwh: float | None = None
    power_import_w: float | None = None
    power_export_w: float | None = None
    phases: dict[str, dict[str, float]] = field(default_factory=dict)
    extra: dict[str, Any] = field(default_factory=dict)
    schema_version: int = SCHEMA_VERSION

    def to_dict(self) -> dict[str, Any]:
        """The contract as JSON-ready dict, field order and names as in the schema.

        Optional fields that are unknown are left out (contract rule:
        missing means omitted, never 0 or null).
        """
        out: dict[str, Any] = {"schemaVersion": self.schema_version}
        if self.site_id:
            out["siteId"] = self.site_id
        out["meterId"] = self.meter_id
        out["source"] = self.source
        out["timestamp"] = self.timestamp
        pairs = [
            ("energyImportKWh", self.energy_import_kwh),
            ("energyExportKWh", self.energy_export_kwh),
            ("energyImportT1KWh", self.energy_import_t1_kwh),
            ("energyImportT2KWh", self.energy_import_t2_kwh),
            ("energyExportT1KWh", self.energy_export_t1_kwh),
            ("energyExportT2KWh", self.energy_export_t2_kwh),
            ("powerImportW", self.power_import_w),
            ("powerExportW", self.power_export_w),
        ]
        for key, value in pairs:
            if value is not None:
                out[key] = json_number(value)
        if self.phases:
            out["phases"] = {p: {k: json_number(v) for k, v in vals.items()} for p, vals in self.phases.items()}
        if self.extra:
            out["extra"] = {k: json_number(v) if isinstance(v, float) else v for k, v in self.extra.items()}
        return out

    def has_tariffs(self) -> bool:
        """True if all four per-tariff meter readings are known."""
        return all(
            v is not None
            for v in (
                self.energy_import_t1_kwh,
                self.energy_import_t2_kwh,
                self.energy_export_t1_kwh,
                self.energy_export_t2_kwh,
            )
        )


def json_number(value: float) -> float | int:
    """Whole numbers as int, so JSON shows 1717 and not 1717.0 (same text as the other platforms)."""
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value
