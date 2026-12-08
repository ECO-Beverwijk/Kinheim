# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Fred de Borst and contributors
# See NOTICE.md for additional terms.
from energy_adapters.discovery import device_from_service


def test_txt_record_of_a_p1_meter():
    # As announced by a HomeWizard P1 meter on _hwenergy._tcp
    txt = {b"api_enabled": b"1", b"path": b"/api/v1", b"product_name": b"P1 Meter",
           b"product_type": b"HWE-P1", b"serial": b"5c2faf0a1b2c"}
    d = device_from_service("p1meter-0A1B2C._hwenergy._tcp.local.", ["fe80::1", "192.0.2.2"], txt)
    assert (d.name, d.address, d.product_type, d.serial, d.api_enabled) == \
        ("p1meter-0A1B2C", "192.0.2.2", "HWE-P1", "5c2faf0a1b2c", True)


def test_no_ipv4_address():
    assert device_from_service("x._hwenergy._tcp.local.", ["fe80::1"], {}) is None
