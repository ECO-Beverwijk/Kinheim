# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Fred de Borst and contributors
# See NOTICE.md for additional terms.
"""Settings entered on the web page, stored next to the config file.

The config file (YAML) holds defaults and installation settings; the web
page holds what a user fills in: the meter connection (HTTP dongle,
P1 USB cable or serial cable on the GPIO pins), MQTT broker and credentials, site ID,
meter ID, serial port and which writers are on. Values from the page win.

The settings file is written atomically with mode 600 (only the service
user can read it). The MQTT password is stored there, never shown again.
"""

from __future__ import annotations

import copy
import json
import os
import re
import tempfile
import threading
from pathlib import Path
from typing import Any

EMPTY: dict[str, Any] = {
    "source": {"type": "", "address": ""},  # type: "" (config file) or a key of SOURCES; address: HTTP dongle
    "mqtt": {"host": "", "port": None, "tls": True, "username": "", "password": "", "client_id": ""},
    "site": {"site_id": "", "meter_id": ""},
    "serial": {"port": "", "baudrate": None},
    "writers": {},  # writer type -> enabled
}

_ID = re.compile(r"^[A-Za-z0-9_-]{1,32}$")
_HOST = re.compile(r"^[A-Za-z0-9.-]{1,253}$")
_PORT_PATH = re.compile(r"^(/dev/[A-Za-z0-9._/-]+|socket://[A-Za-z0-9.-]+:\d{1,5}|rfc2217://[A-Za-z0-9.-]+:\d{1,5})$")
WRITER_TYPES = ("mqtt-kinheimv0", "mqtt-json")
SOURCES = {  # web-page choice -> adapter name
    "homewizard-http": "homewizard-http-to-mqtt-kinheimv0",  # 1. HTTP dongle: HomeWizard
    "youless-http": "youless-http-to-mqtt-kinheimv0",        # 1. HTTP dongle: YouLess
    "p1-usb": "p1-serial-to-mqtt-kinheimv0",                 # 2. P1 USB cable
    "p1-gpio": "p1-serial-to-mqtt-kinheimv0",                # 3. serial cable on the Pi's GPIO UART
}
HTTP_SOURCES = ("homewizard-http", "youless-http")
GPIO_PORT = "/dev/serial0"
_IPV4 = re.compile(r"^(25[0-5]|2[0-4]\d|1?\d?\d)(\.(25[0-5]|2[0-4]\d|1?\d?\d)){3}$")
BAUDRATES = (9600, 115200)


class SettingsStore:
    """Thread-safe settings with a version number that changes on every save."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self._lock = threading.Lock()
        self._data = copy.deepcopy(EMPTY)
        self.version = 0
        self.changed = threading.Event()
        if self.path.exists():
            saved = json.loads(self.path.read_text(encoding="utf-8"))
            for section, values in saved.items():
                if section in self._data and isinstance(values, dict):
                    self._data[section].update(values)

    def get(self) -> dict[str, Any]:
        with self._lock:
            return copy.deepcopy(self._data)

    def save(self, data: dict[str, Any]) -> None:
        """Write atomically, readable only by the owner, then signal the change."""
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix=".settings-")
            try:
                os.fchmod(fd, 0o600)
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=2)
                os.replace(tmp, self.path)
            except BaseException:
                Path(tmp).unlink(missing_ok=True)
                raise
            self._data = copy.deepcopy(data)
            self.version += 1
        self.changed.set()


def apply_form(current: dict[str, Any], form: dict[str, str]) -> tuple[dict[str, Any], str | None]:
    """Check a submitted form and return (new settings, None) or (current, error).

    - An empty password field keeps the saved password; a ticked
      "mqtt_password_clear" removes it.
    - Empty fields mean "use the config file".
    """
    def text(name: str) -> str:
        return (form.get(name) or "").strip()

    new = copy.deepcopy(current)

    source = text("source_type")
    if source and source not in SOURCES:
        return current, "unknown meter connection"
    new["source"]["type"] = source
    address = text("address").removeprefix("http://").rstrip("/")
    host, _, port_part = address.partition(":")  # an optional :port, e.g. 192.0.2.2:8080
    if address and (not (_IPV4.match(host) or _HOST.match(host))
                    or (port_part and not (port_part.isdigit() and 0 < int(port_part) < 65536))):
        return current, "dongle address must be an IP address (192.0.2.2) or host name, optionally with :port"
    new["source"]["address"] = address

    m = new["mqtt"]
    m["host"] = text("mqtt_host")
    m["username"] = text("mqtt_username")
    m["client_id"] = text("mqtt_client_id")
    m["tls"] = form.get("mqtt_tls") == "1"
    port = text("mqtt_port")
    if form.get("mqtt_password_clear") == "1":
        m["password"] = ""
    if form.get("mqtt_password"):
        m["password"] = form["mqtt_password"]  # not stripped: spaces can be part of a password

    if m["host"] and not _HOST.match(m["host"]):
        return current, "MQTT host may only contain letters, digits, dots and hyphens"
    if port:
        if not port.isdigit() or not 0 < int(port) < 65536:
            return current, "MQTT port must be 1-65535"
        m["port"] = int(port)
    else:
        m["port"] = None
    if m["client_id"] and not _ID.match(m["client_id"]):
        return current, "client ID may only contain letters, digits, - and _ (max 32)"

    for key in ("site_id", "meter_id"):
        value = text(key)
        if value and not _ID.match(value):
            return current, f"{key.replace('_', ' ')} may only contain letters, digits, - and _ (max 32)"
        new["site"][key] = value

    serial_port = text("serial_port")
    if serial_port and not _PORT_PATH.match(serial_port):
        return current, "serial port must be a device (/dev/ttyUSB0) or socket://host:port"
    new["serial"]["port"] = serial_port
    baud = text("serial_baudrate")
    if baud and (not baud.isdigit() or int(baud) not in BAUDRATES):
        return current, "baud rate must be 115200 (DSMR 4/5) or 9600 (DSMR 2.2/3)"
    new["serial"]["baudrate"] = int(baud) if baud else None

    new["writers"] = {w: form.get(f"writer_{w}") == "1" for w in WRITER_TYPES}
    return new, None


def effective_config(file_cfg: dict[str, Any], web: dict[str, Any]) -> dict[str, Any]:
    """The config file with the web-page values on top. Empty web values keep the file's value."""
    cfg = copy.deepcopy(file_cfg or {})
    source = web.get("source", {})
    if source.get("type"):
        cfg["adapter"] = SOURCES[source["type"]]
        cfg.setdefault("reader", {})["source"] = source["type"]
        if source["type"] == "p1-gpio":
            cfg["reader"].setdefault("serial", {})["port"] = GPIO_PORT  # unless set on the page (below)
    if source.get("address"):
        cfg.setdefault("reader", {}).setdefault("http", {})["address"] = source["address"]
    mqtt = cfg.setdefault("mqtt", {})
    site = cfg.setdefault("site", {})
    serial = cfg.setdefault("reader", {}).setdefault("serial", {})

    w = web["mqtt"]
    if w["host"]:
        mqtt["host"] = w["host"]
        mqtt["tls"] = w["tls"]
    for src, dst in (("port", "port"), ("username", "username"), ("client_id", "client_id")):
        if w.get(src):
            mqtt[dst] = w[src]
    if w["password"]:
        mqtt["password"] = w["password"]  # the page wins over the environment variable

    for key in ("site_id", "meter_id"):
        if web["site"].get(key):
            site[key] = web["site"][key]
    if web["serial"].get("port"):
        serial["port"] = web["serial"]["port"]
    if web["serial"].get("baudrate"):
        serial["baudrate"] = web["serial"]["baudrate"]
        if web["serial"]["baudrate"] == 9600:  # DSMR 2.2 / 3.0
            serial.update(bytesize=7, parity="E")

    if web.get("writers"):
        by_type = {w.get("type"): w for w in cfg.setdefault("writers", [])}
        for wtype, enabled in web["writers"].items():
            if wtype in by_type:
                by_type[wtype]["enabled"] = enabled
            else:
                cfg["writers"].append({"type": wtype, "enabled": enabled})
    return cfg


def missing_settings(cfg: dict[str, Any]) -> list[str]:
    """What still has to be filled in before the adapter can run."""
    missing = []
    if cfg.get("adapter") not in SOURCES.values():
        missing.append("meter connection")
    if cfg.get("adapter") == SOURCES["youless-http"] and not (cfg.get("reader", {}).get("http") or {}).get("address"):
        missing.append("YouLess address")
    if not (cfg.get("mqtt") or {}).get("host"):
        missing.append("MQTT host")
    if not (cfg.get("site") or {}).get("site_id"):
        missing.append("site ID")
    return missing
