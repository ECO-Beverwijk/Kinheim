# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Fred de Borst and contributors
# See NOTICE.md for additional terms.
"""mqtt-kinheimv0-writer: MeterReading -> ECO-Kinheim production message.

The Python version of nodered/src/writers/mqtt-kinheimv0-writer.js.
Produces exactly targets/kinheim-v0 (checked against fixtures/kinheim-v0/).
Knows only the contract, nothing about devices.
"""

from __future__ import annotations

import calendar
import json
import logging
import random
import threading
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from energy_adapters.contract import MeterReading

log = logging.getLogger(__name__)

HIGHEST_SCHEMA_VERSION = 1
TARIFF_FIELDS = ("energyImportT1KWh", "energyImportT2KWh", "energyExportT1KWh", "energyExportT2KWh")


class RejectedReading(ValueError):
    """The MeterReading cannot be turned into this format; nothing is sent."""


@dataclass
class Message:
    topic: str
    payload: dict[str, Any]
    qos: int
    retain: bool = False

    def payload_json(self) -> str:
        # Compact, field order kept: the same text as the Node-RED and ESPHome writers.
        return json.dumps(self.payload, separators=(",", ":"))


def _epoch_ms(iso: str) -> int:
    """'2025-12-08T10:35:00.000Z' -> milliseconds since 1970."""
    dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    return calendar.timegm(dt.utctimetuple()) * 1000 + dt.microsecond // 1000


def build_message(reading: dict[str, Any], topic: str = "energy", qos: int = 2) -> Message:
    """Translate a MeterReading (contract dict) into the kinheim-v0 message. Raises RejectedReading."""
    if not isinstance(reading, dict):
        raise RejectedReading("No MeterReading received")
    version = reading.get("schemaVersion")
    if not isinstance(version, int) or version > HIGHEST_SCHEMA_VERSION:
        raise RejectedReading(f"Unknown schemaVersion: {version}")
    if not reading.get("siteId") or not reading.get("meterId"):
        raise RejectedReading("siteId or meterId missing")
    try:
        ms = _epoch_ms(reading["timestamp"])
    except (KeyError, TypeError, ValueError) as err:
        raise RejectedReading(f"Invalid timestamp: {reading.get('timestamp')}") from err
    missing = [f for f in TARIFF_FIELDS if not isinstance(reading.get(f), (int, float))]
    if missing:
        raise RejectedReading("Tariff fields missing: " + ", ".join(missing))

    payload = {
        "site_id": reading["siteId"],
        "meter_id": reading["meterId"],
        "imp_low_kwh": reading["energyImportT1KWh"],
        "imp_high_kwh": reading["energyImportT2KWh"],
        "exp_low_kwh": reading["energyExportT1KWh"],
        "exp_high_kwh": reading["energyExportT2KWh"],
        # nanoseconds as a 19-digit string; Python ints are exact, no BigInt needed
        "timestamp": str(ms * 1_000_000),
    }
    return Message(topic=topic, payload=payload, qos=qos, retain=False)


class KinheimV0Writer:
    """Publishes MeterReadings in the kinheim-v0 format through an MQTT client."""

    def __init__(self, mqtt_client: Any, topic: str = "energy", qos: int = 2,
                 jitter_s: tuple[float, float] = (1.0, 5.0)) -> None:
        self.client = mqtt_client
        self.topic = topic
        self.qos = qos
        self.jitter_s = jitter_s

    def write(self, reading: MeterReading) -> bool:
        try:
            message = build_message(reading.to_dict(), self.topic, self.qos)
        except RejectedReading as err:
            log.warning("kinheim-v0: not sent: %s", err)
            return False
        # Jitter: all sites read at the same moment; spread the messages.
        # A timer, so the reader (serial port) is never blocked while waiting.
        threading.Timer(random.uniform(*self.jitter_s), self._publish, args=(message, reading.timestamp)).start()
        return True

    def _publish(self, message: Message, timestamp: str) -> None:
        info = self.client.publish(message.topic, message.payload_json(), qos=message.qos, retain=message.retain)
        if info.rc == 0:
            log.info("kinheim-v0: published to %s (%s)", message.topic, timestamp)
        else:
            log.warning("kinheim-v0: publish failed (rc=%s)", info.rc)
