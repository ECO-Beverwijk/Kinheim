# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Fred de Borst and contributors
# See NOTICE.md for additional terms.
"""mqtt-json-writer: MeterReading unchanged as JSON over MQTT.

Topic: <prefix>/<siteId>/<meterId>/meterreading, QoS 1, no retain.
The Python version of nodered/src/writers/mqtt-json-writer.js.
"""

from __future__ import annotations

import json
import logging
import random
import threading
from typing import Any

from energy_adapters.contract import MeterReading
from energy_adapters.writers.mqtt_kinheimv0 import HIGHEST_SCHEMA_VERSION, Message, RejectedReading

log = logging.getLogger(__name__)


def build_message(reading: dict[str, Any], prefix: str = "energy-v1", qos: int = 1) -> Message:
    version = reading.get("schemaVersion")
    if not isinstance(version, int) or version > HIGHEST_SCHEMA_VERSION:
        raise RejectedReading(f"Unknown schemaVersion: {version}")
    if not reading.get("meterId") or not reading.get("timestamp"):
        raise RejectedReading("meterId or timestamp missing")
    site = f"/{reading['siteId']}" if reading.get("siteId") else ""
    topic = f"{prefix.rstrip('/')}{site}/{reading['meterId']}/meterreading"
    return Message(topic=topic, payload=reading, qos=qos, retain=False)


class MeterReadingJsonWriter:
    def __init__(self, mqtt_client: Any, prefix: str = "energy-v1", qos: int = 1,
                 jitter_s: tuple[float, float] = (1.0, 5.0)) -> None:
        self.client = mqtt_client
        self.prefix = prefix
        self.qos = qos
        self.jitter_s = jitter_s

    def write(self, reading: MeterReading) -> bool:
        try:
            message = build_message(reading.to_dict(), self.prefix, self.qos)
        except RejectedReading as err:
            log.warning("meterreading: not sent: %s", err)
            return False
        threading.Timer(random.uniform(*self.jitter_s), self._publish, args=(message,)).start()
        return True

    def _publish(self, message: Message) -> None:
        info = self.client.publish(message.topic, json.dumps(message.payload, separators=(",", ":")),
                                   qos=message.qos, retain=False)
        if info.rc == 0:
            log.info("meterreading: published to %s", message.topic)
        else:
            log.warning("meterreading: publish failed (rc=%s)", info.rc)
