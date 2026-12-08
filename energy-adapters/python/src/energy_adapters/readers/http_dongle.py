# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Fred de Borst and contributors
# See NOTICE.md for additional terms.
"""Polling loop shared by the HTTP dongle readers (HomeWizard, YouLess).

One request right after start, then one at every interval boundary
(:00, :05, ...), like the Node-RED readers. The timestamp of a reading is
the moment of reading. A failed request sends nothing (never an old or
zero value) and calls on_unreachable(), so the caller can search for the
dongle again.
"""

from __future__ import annotations

import json
import logging
import time
import urllib.request
from collections.abc import Callable, Iterator
from typing import Any

from energy_adapters.contract import MeterReading

log = logging.getLogger(__name__)


def get_json(url: str, timeout_s: float = 5.0) -> Any:
    """GET a URL and parse the JSON. Raises OSError (incl. timeouts) or ValueError."""
    with urllib.request.urlopen(url, timeout=timeout_s) as response:
        if response.status != 200:
            raise OSError(f"HTTP {response.status}")
        return json.loads(response.read().decode("utf-8"))


def poll_readings(
    name: str,
    fetch: Callable[[str], Any],
    to_reading: Callable[[Any, str, str, int], MeterReading | None],
    site_id: str,
    meter_id: str,
    address: Callable[[], str | None],
    interval_min: int = 5,
    should_stop: Callable[[], bool] = lambda: False,
    on_unreachable: Callable[[], None] = lambda: None,
    clock: Callable[[], float] = time.time,
    sleep: Callable[[float], None] = time.sleep,
    read_on_start: bool = True,
) -> Iterator[MeterReading]:
    """Yield one MeterReading per interval boundary until should_stop() is true.

    address() is asked before every request, so a rediscovered address is
    used straight away.
    """
    step = interval_min * 60
    first = read_on_start
    while not should_stop():
        if first:
            first = False
        else:
            due = (clock() // step + 1) * step  # next boundary
            while clock() < due:
                if should_stop():
                    return
                sleep(min(0.5, due - clock()))

        host = address()
        if not host:
            log.warning("%s: no address yet (fill it in on the settings page)", name)
            on_unreachable()
            continue
        try:
            data = fetch(host)
        except (OSError, ValueError) as err:  # URLError and timeouts are OSErrors
            log.warning("%s not reachable at %s (%s) - IP changed?", name, host, err)
            on_unreachable()
            continue
        reading = to_reading(data, site_id, meter_id, int(clock() * 1000))
        if reading is not None:
            yield reading
