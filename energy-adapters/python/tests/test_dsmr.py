# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Fred de Borst and contributors
# See NOTICE.md for additional terms.
from energy_adapters.parsers import dsmr


def test_crc16_check_value():
    assert dsmr.crc16("123456789") == 0xBB3D


def test_meter_time_winter_and_summer():
    assert dsmr.meter_time_ms("251208113500W") == 1765190100000          # 10:35:00 UTC
    assert dsmr.meter_time_ms("250708113500S") == 1751967300000          # 09:35:00 UTC


def test_fixture_dsmr5_has_valid_crc(fixture_text):
    telegrams, _rest = dsmr.extract(fixture_text("devices/dsmr/dsmr5.txt"))
    assert len(telegrams) == 1 and telegrams[0].crc_ok()


def test_telegram_split_with_crc_in_next_piece(fixture_text):
    t = fixture_text("devices/dsmr/dsmr5.txt")
    cut = t.index("!") + 1                       # like a serial port splitting on "!"
    telegrams, rest = dsmr.extract(t[:cut])
    assert telegrams == []
    telegrams, rest = dsmr.extract(rest + t[cut:])
    assert len(telegrams) == 1 and telegrams[0].crc_ok()


def test_fixture_bad_crc_is_detected(fixture_text):
    telegrams, _ = dsmr.extract(fixture_text("devices/dsmr/dsmr5-bad-crc.txt"))
    assert len(telegrams) == 1 and not telegrams[0].crc_ok()


def test_fixture_dsmr22_without_crc(fixture_text):
    telegrams, _ = dsmr.extract(fixture_text("devices/dsmr/dsmr22-no-crc.txt") + "/")
    assert len(telegrams) == 1 and telegrams[0].crc is None and telegrams[0].crc_ok()


def test_obis_units(fixture_text):
    _, o = dsmr.parse(fixture_text("devices/dsmr/dsmr5.txt"))
    assert dsmr.obis(o, "1-0:1.8.1", "kWh") == 3012.456
    assert round(dsmr.obis(o, "1-0:1.7.0", "W")) == 412
    assert dsmr.obis(o, "1-0:32.7.0", "kWh") is None       # wrong unit: never guessed
    assert dsmr.obis(o, "0-1:24.2.1", "m3", 1) == 1532.12
