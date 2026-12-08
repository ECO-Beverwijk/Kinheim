# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Fred de Borst and contributors
# See NOTICE.md for additional terms.
"""p1-serial transport: reads a P1 USB cable and feeds a P1TelegramReader.

`port` is a device path (/dev/ttyUSB0) or any pyserial URL, e.g.
socket://192.0.2.50:8088 for a P1 network dongle (ser2net), so the
same code serves the cable and the network dongle.

Recovers the serial connection by itself with exponential backoff
(1 s up to 60 s), so an unplugged cable never stops the program.
"""

from __future__ import annotations

import glob
import logging
import os
import time
from collections.abc import Callable, Iterator

from energy_adapters.contract import MeterReading
from energy_adapters.readers.p1_telegram import P1TelegramReader

log = logging.getLogger(__name__)


def serial_readings(
    reader: P1TelegramReader,
    port: str = "/dev/ttyUSB0",
    baudrate: int = 115200,
    bytesize: int = 8,
    parity: str = "N",
    stopbits: int = 1,
    should_stop: Callable[[], bool] = lambda: False,
) -> Iterator[MeterReading]:
    """Yield MeterReadings from the serial port until should_stop() is true.

    Defaults are for DSMR 4 and 5 (115200 baud, 8N1). Old DSMR 2.2 / 3.0
    meters: 9600 baud, bytesize 7, parity "E".
    """
    import serial  # imported here so the tests do not need pyserial

    backoff = 1.0
    while not should_stop():
        try:
            with serial.serial_for_url(port, baudrate=baudrate, bytesize=bytesize, parity=parity,
                                       stopbits=stopbits, timeout=1) as ser:
                log.info("Serial port %s open (%d baud)", port, baudrate)
                backoff = 1.0
                while not should_stop():
                    data = ser.read(1024)
                    if data:
                        yield from reader.feed(data)
        except serial.SerialException as err:
            log.error("Serial port %s: %s - retrying in %.0f s", port, err, backoff)
            deadline = time.monotonic() + backoff
            while time.monotonic() < deadline and not should_stop():   # stay responsive to a stop
                time.sleep(0.2)
            backoff = min(backoff * 2, 60.0)


def candidate_ports() -> list[tuple[str, str]]:
    """Serial ports present on this machine, with a short description, for the settings page."""
    found: list[tuple[str, str]] = []
    for path in sorted(glob.glob("/dev/serial/by-id/*")):
        found.append((path, "USB cable (stable name)"))
    for path in sorted(glob.glob("/dev/ttyUSB*") + glob.glob("/dev/ttyACM*")):
        found.append((path, "USB cable"))
    if os.path.exists("/dev/serial0"):
        found.append(("/dev/serial0", "GPIO UART, RXD on pin 10 (serial cable)"))
    return found
