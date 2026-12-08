# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Fred de Borst and contributors
# See NOTICE.md for additional terms.
"""Find HomeWizard P1 meters on the local network (mDNS).

HomeWizard devices with local API v1 announce themselves as service
"_hwenergy._tcp" with TXT records such as product_type=HWE-P1,
serial=..., api_enabled=1, path=/api/v1.

Needs the optional package "zeroconf":  pip install "energy-adapters[discovery]"
Without it, discovery reports that it is unavailable and the address has to
be filled in on the settings page.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass

log = logging.getLogger(__name__)

SERVICE = "_hwenergy._tcp.local."
P1_PRODUCT_TYPE = "HWE-P1"


@dataclass(frozen=True)
class FoundDevice:
    name: str
    address: str
    product_type: str
    serial: str
    api_enabled: bool


class DiscoveryUnavailable(RuntimeError):
    """The zeroconf package is not installed."""


def device_from_service(name: str, addresses: list[str], txt: dict[bytes | str, bytes | str | None]) -> FoundDevice | None:
    """Turn an mDNS service record into a FoundDevice; None if it has no IPv4 address."""
    def value(key: str) -> str:
        raw = txt.get(key.encode(), txt.get(key))
        return raw.decode() if isinstance(raw, bytes) else (raw or "")

    ipv4 = [a for a in addresses if a.count(".") == 3]
    if not ipv4:
        return None
    return FoundDevice(
        name=name.split(".")[0],
        address=ipv4[0],
        product_type=value("product_type"),
        serial=value("serial"),
        api_enabled=value("api_enabled") == "1",
    )


def find_homewizard_p1(timeout_s: float = 3.0) -> list[FoundDevice]:
    """Search the network for HomeWizard P1 meters for timeout_s seconds."""
    try:
        from zeroconf import ServiceBrowser, ServiceListener, Zeroconf
    except ImportError as err:
        raise DiscoveryUnavailable("install with: pip install \"energy-adapters[discovery]\"") from err

    found: dict[str, FoundDevice] = {}

    class Listener(ServiceListener):
        def _add(self, zc: Zeroconf, type_: str, name: str) -> None:
            info = zc.get_service_info(type_, name, timeout=2000)
            if info is None:
                return
            device = device_from_service(name, info.parsed_addresses(), info.properties)
            if device and device.product_type == P1_PRODUCT_TYPE:
                found[device.serial or device.address] = device

        add_service = _add
        update_service = _add

        def remove_service(self, zc: Zeroconf, type_: str, name: str) -> None:
            pass

    zc = Zeroconf()
    try:
        ServiceBrowser(zc, SERVICE, Listener())
        time.sleep(timeout_s)
    finally:
        zc.close()
    devices = sorted(found.values(), key=lambda d: d.address)
    log.info("Discovery: %d HomeWizard P1 meter(s) found", len(devices))
    return devices
