# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Fred de Borst and contributors
# See NOTICE.md for additional terms.
"""Shared P1 / DSMR telegram functions.

The Python version of nodered/src/parsers/dsmr-telegram-parser.js and
esphome/packages/common/kinheim.h. Pure functions, no I/O.

A DSMR telegram:

    /ISK5\\2M550T-1012            header, starts with "/"

    1-3:0.2.8(50)                DSMR version
    0-0:1.0.0(251208113500W)     meter time, W = winter, S = summer
    1-0:1.8.1(003012.456*kWh)    import tariff 1
    ...
    !B871                        end "!" + CRC16 (DSMR 4 and newer)
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

_LINE = re.compile(r"^(\d+-\d+:\d+\.\d+\.\d+)((?:\([^)]*\))+)$")
_VALUE = re.compile(r"^(-?\d+(?:\.\d+)?)(?:\*(.+))?$")
_TIME = re.compile(r"^(\d{2})(\d{2})(\d{2})(\d{2})(\d{2})(\d{2})([SW])$")
_HEX4 = re.compile(r"^[0-9A-Fa-f]{4}")
_HEX_PARTIAL = re.compile(r"^[0-9A-Fa-f]*$")


def crc16(text: str) -> int:
    """CRC-16/ARC as used by DSMR 4+, over '/' up to and including '!'. crc16('123456789') == 0xBB3D."""
    crc = 0
    for byte in text.encode("latin-1"):
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc


@dataclass
class Telegram:
    text: str  # "/" up to and including "!"
    crc: str | None  # 4 hex characters, or None for old DSMR without CRC

    def crc_ok(self) -> bool:
        """A telegram without CRC (DSMR 2.2 / 3.0) counts as valid."""
        return self.crc is None or crc16(self.text) == int(self.crc, 16)


def extract(buffer: str) -> tuple[list[Telegram], str]:
    """Take all complete telegrams out of a buffer.

    Data from a serial port arrives in pieces of any size; the 4 CRC
    characters often arrive with the next piece. Returns the telegrams and
    the rest of the buffer, to keep for the next call.
    """
    telegrams: list[Telegram] = []
    rest = buffer
    while True:
        start = rest.find("/")
        if start == -1:
            return telegrams, ""  # nothing that looks like a telegram
        end = rest.find("!", start)
        if end == -1:
            return telegrams, rest[start:]  # not complete yet
        after = rest[end + 1 :]
        if _HEX4.match(after):
            telegrams.append(Telegram(rest[start : end + 1], after[:4].upper()))
            rest = after[4:]
        elif len(after) < 4 and _HEX_PARTIAL.match(after):
            return telegrams, rest[start:]  # CRC not (fully) arrived yet
        else:
            telegrams.append(Telegram(rest[start : end + 1], None))  # old DSMR without CRC
            rest = after


def parse(text: str) -> tuple[str, dict[str, list[str]]]:
    """Split a telegram into header and OBIS objects: {'1-0:1.8.1': ['003012.456*kWh'], ...}."""
    lines = text.splitlines()
    header = lines[0].lstrip("/").strip() if lines else ""
    objects: dict[str, list[str]] = {}
    for raw in lines:
        m = _LINE.match(raw.strip())
        if m:
            objects[m.group(1)] = re.findall(r"\(([^)]*)\)", m.group(2))
    return header, objects


def value(raw: str | None) -> tuple[float, str] | None:
    """'003012.456*kWh' -> (3012.456, 'kWh'); '0002' -> (2.0, '')."""
    m = _VALUE.match(raw or "")
    return (float(m.group(1)), m.group(2) or "") if m else None


def meter_time_ms(raw: str | None) -> int | None:
    """'251208113500W' -> milliseconds since 1970 UTC. W = UTC+1, S = UTC+2, independent of this machine."""
    m = _TIME.match(raw or "")
    if not m:
        return None
    yy, mo, dd, hh, mi, ss, season = m.groups()
    offset = timedelta(hours=2 if season == "S" else 1)
    local = datetime(2000 + int(yy), int(mo), int(dd), int(hh), int(mi), int(ss), tzinfo=timezone(offset))
    return int(local.timestamp() * 1000)


_FACTORS = {
    "kWh": {"kWh": 1.0, "Wh": 0.001},
    "W": {"kW": 1000.0, "W": 1.0},
    "V": {"V": 1.0},
    "A": {"A": 1.0},
    "m3": {"m3": 1.0, "m³": 1.0},
}


def obis(objects: dict[str, list[str]], code: str, unit: str, index: int = 0) -> float | None:
    """Value number `index` of an OBIS object, in `unit`. None if missing or in an unknown unit."""
    values = objects.get(code, [])
    if index >= len(values):
        return None
    v = value(values[index])
    if v is None:
        return None
    factor = _FACTORS[unit].get(v[1])
    return None if factor is None else v[0] * factor
