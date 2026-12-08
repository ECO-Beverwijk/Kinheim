# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Fred de Borst and contributors
# See NOTICE.md for additional terms.
"""Writers must produce exactly fixtures/kinheim-v0/, byte for byte."""

import json

import pytest

from energy_adapters.writers import mqtt_json, mqtt_kinheimv0

NAMES = ["dsmr/dsmr5", "dsmr/dsmr22-no-crc", "youless/e", "homewizard/api-v1-data", "homeassistant/events-state"]


@pytest.mark.parametrize("name", NAMES)
def test_kinheim_v0_matches_fixture(name, fixture_json):
    reading = fixture_json(f"meterreading/{name}.json")
    reading.setdefault("timestamp", "2025-12-08T10:35:00.000Z")
    want = fixture_json(f"kinheim-v0/{name}.json")
    msg = mqtt_kinheimv0.build_message(reading)
    assert (msg.topic, msg.qos, msg.retain) == (want["topic"], want["qos"], want["retain"])
    assert msg.payload == want["payload"]
    # Same JSON text (field order, no "1717.0") as JavaScript JSON.stringify
    assert msg.payload_json() == json.dumps(want["payload"], separators=(",", ":"))


def test_kinheim_v0_rejects_unknown_version():
    with pytest.raises(mqtt_kinheimv0.RejectedReading):
        mqtt_kinheimv0.build_message({"schemaVersion": 2, "siteId": "s", "meterId": "m",
                                      "timestamp": "2025-12-08T10:35:00Z"})


def test_kinheim_v0_rejects_missing_tariffs():
    with pytest.raises(mqtt_kinheimv0.RejectedReading, match="Tariff fields missing"):
        mqtt_kinheimv0.build_message({"schemaVersion": 1, "siteId": "s", "meterId": "m",
                                      "timestamp": "2025-12-08T10:35:00Z", "energyImportKWh": 1, "energyExportKWh": 1})


def test_json_writer_topic(fixture_json):
    reading = fixture_json("meterreading/dsmr/dsmr5.json")
    msg = mqtt_json.build_message(reading)
    assert msg.topic == "energy-v1/demo0001/mtr01/meterreading"
    assert msg.qos == 1 and msg.payload == reading


def test_reader_output_validates_against_schema(fixture_text):
    jsonschema = pytest.importorskip("jsonschema")
    from conftest import FIXTURES

    from energy_adapters.readers.p1_telegram import P1TelegramReader

    schema = json.loads((FIXTURES.parent / "contracts/meterreading/v1.schema.json").read_text())
    reading = P1TelegramReader("demo0001", "mtr01").feed(fixture_text("devices/dsmr/dsmr5.txt"))[0]
    jsonschema.validate(reading.to_dict(), schema)
