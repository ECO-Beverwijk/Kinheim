# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Fred de Borst and contributors
# See NOTICE.md for additional terms.
"""The Python reader must give exactly the MeterReading in fixtures/, like Node-RED."""

from energy_adapters.readers.p1_telegram import P1TelegramReader


def make_reader(**kw):
    return P1TelegramReader(site_id="demo0001", meter_id="mtr01", interval_min=5, tolerance_s=5, **kw)


def test_fixture_dsmr5(fixture_text, fixture_json):
    readings = make_reader().feed(fixture_text("devices/dsmr/dsmr5.txt"))
    assert len(readings) == 1
    assert readings[0].to_dict() == fixture_json("meterreading/dsmr/dsmr5.json")


def test_fixture_dsmr5_in_small_pieces(fixture_text, fixture_json):
    reader = make_reader()
    data = fixture_text("devices/dsmr/dsmr5.txt").encode("latin-1")
    readings = []
    for i in range(0, len(data), 7):                 # 7-byte pieces, as from a slow serial port
        readings += reader.feed(data[i:i + 7])
    assert [r.to_dict() for r in readings] == [fixture_json("meterreading/dsmr/dsmr5.json")]


def test_fixture_bad_crc_dropped(fixture_text):
    reader = make_reader()
    assert reader.feed(fixture_text("devices/dsmr/dsmr5-bad-crc.txt")) == []
    assert reader.crc_errors == 1


def test_fixture_dsmr22_uses_machine_clock(fixture_text, fixture_json):
    # No meter clock: the machine clock decides. Put it exactly on a boundary.
    reader = make_reader(clock_ms=lambda: 1765190100000)
    readings = reader.feed(fixture_text("devices/dsmr/dsmr22-no-crc.txt") + "/")
    assert len(readings) == 1
    got = readings[0].to_dict()
    assert got.pop("timestamp") == "2025-12-08T10:35:00.000Z"
    assert got == fixture_json("meterreading/dsmr/dsmr22-no-crc.json")


def test_one_reading_per_boundary(fixture_text):
    reader = make_reader()
    t = fixture_text("devices/dsmr/dsmr5.txt")
    assert len(reader.feed(t)) == 1
    assert reader.feed(t) == []                      # same boundary again: nothing
