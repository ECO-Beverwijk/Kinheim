# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Fred de Borst and contributors
# See NOTICE.md for additional terms.
"""Command-line runner: wires one reader to its writers, with a settings page.

    energy-adapter --config /etc/energy-adapters/kinheim.yaml

What runs is decided by the config file plus the settings web page
(http://<pi>:8080). The page wins where it has a value, so the config
file can be almost empty: install, start, open the page, fill in.

Meter connections (chosen on the page, or `adapter` in the config file):
    1 HTTP dongle         homewizard-http-to-mqtt-kinheimv0, youless-http-to-mqtt-kinheimv0
    2 P1 USB cable        p1-serial-to-mqtt-kinheimv0 on /dev/ttyUSB0
    3 GPIO serial cable   p1-serial-to-mqtt-kinheimv0 on /dev/serial0

The program keeps running while settings are incomplete (only the page is
active) and restarts the adapter internally whenever settings are saved.

Secrets: the MQTT password is entered on the page (stored with mode 600)
or comes from the environment variable MQTT_PASSWORD. The page's own login
password comes from the environment variable WEB_PASSWORD.
"""

from __future__ import annotations

import argparse
import logging
import os
import signal
import sys
import time
from collections.abc import Callable, Iterator
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

from energy_adapters import __version__
from energy_adapters.contract import MeterReading
from energy_adapters.settings import EMPTY, SettingsStore, effective_config, missing_settings
from energy_adapters.web import SettingsWebServer, Status
from energy_adapters.writers.mqtt_json import MeterReadingJsonWriter
from energy_adapters.writers.mqtt_kinheimv0 import KinheimV0Writer

log = logging.getLogger("energy_adapters")


class ConfigError(Exception):
    """A setting is missing or wrong; shown on the page, the program keeps running."""


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")  # noqa: DTZ005  (local time on purpose: console log)


# ---------------------------------------------------------------- MQTT and writers

def connect_mqtt(cfg: dict[str, Any], client_id: str, status: Status):
    """Connect in the background with TLS; reconnects by itself."""
    import paho.mqtt.client as mqtt

    username = os.environ.get(cfg.get("username_env", "MQTT_USERNAME")) or cfg.get("username")
    password = cfg.get("password") or os.environ.get(cfg.get("password_env", "MQTT_PASSWORD"))
    if username and not password:
        raise ConfigError("MQTT password missing: enter it on the settings page (or set MQTT_PASSWORD)")

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=client_id, clean_session=True)
    if username:
        client.username_pw_set(username, password)
    if cfg.get("tls", True):
        client.tls_set()  # system CA certificates

    def on_connect(c, u, flags, reason, props):
        log.info("MQTT connected to %s (%s)", cfg["host"], reason)
        status.set(MQTT=f"connected to {cfg['host']} since {_now()}")

    def on_disconnect(c, u, flags, reason, props):
        log.warning("MQTT disconnected (%s), reconnecting", reason)
        status.set(MQTT=f"disconnected ({reason}), retrying")

    client.on_connect = on_connect
    client.on_disconnect = on_disconnect
    client.reconnect_delay_set(min_delay=1, max_delay=60)
    client.connect_async(cfg["host"], int(cfg.get("port") or 8883), keepalive=60)
    client.loop_start()
    return client


def build_writers(cfg: dict[str, Any], client) -> list:
    writers = []
    for w in cfg.get("writers", []):
        if not w.get("enabled", False):
            continue
        jitter = (float(w.get("jitter_min_s", 1)), float(w.get("jitter_max_s", 5)))
        if w["type"] == "mqtt-kinheimv0":
            writers.append(KinheimV0Writer(client, w.get("topic", "energy"), int(w.get("qos", 2)), jitter))
        elif w["type"] == "mqtt-json":
            writers.append(MeterReadingJsonWriter(client, w.get("prefix", "energy-v1"), int(w.get("qos", 1)), jitter))
        else:
            raise ConfigError(f"Unknown writer type: {w['type']}")
    return writers


# ---------------------------------------------------------------- readers

def p1_serial_source(cfg: dict[str, Any], should_stop: Callable[[], bool], status: Status) -> Iterator[MeterReading]:
    from energy_adapters.readers.p1_serial import serial_readings
    from energy_adapters.readers.p1_telegram import P1TelegramReader

    reader_cfg = cfg.get("reader", {})
    serial_cfg = reader_cfg.get("serial", {})
    gpio = reader_cfg.get("source") == "p1-gpio"
    reader = P1TelegramReader(
        site_id=cfg["site"]["site_id"],
        meter_id=cfg["site"].get("meter_id") or "mtr01",
        interval_min=int(reader_cfg.get("interval_min", 5)),
        tolerance_s=int(reader_cfg.get("tolerance_s", 5)),
    )
    port = serial_cfg.get("port") or ("/dev/serial0" if gpio else "/dev/ttyUSB0")
    status.set(**{"meter connection": f"P1 {'serial cable on the GPIO UART' if gpio else 'cable'} on {port}"})
    for reading in serial_readings(
        reader, port=port, baudrate=int(serial_cfg.get("baudrate", 115200)),
        bytesize=int(serial_cfg.get("bytesize", 8)), parity=serial_cfg.get("parity", "N"),
        stopbits=int(serial_cfg.get("stopbits", 1)), should_stop=should_stop,
    ):
        if reader.crc_errors:
            status.set(**{"CRC errors": str(reader.crc_errors)})
        yield reading


def http_source(cfg: dict[str, Any], should_stop: Callable[[], bool], status: Status,
                discover: Callable[[], list] | None) -> Iterator[MeterReading]:
    """HTTP dongle: HomeWizard (address, or found automatically) or YouLess (address)."""
    reader_cfg = cfg.get("reader", {})
    homewizard = cfg["adapter"] == "homewizard-http-to-mqtt-kinheimv0"
    name = "HomeWizard" if homewizard else "YouLess"
    configured = (reader_cfg.get("http") or {}).get("address", "")
    state = {"address": configured}

    def address() -> str | None:
        if state["address"]:
            return state["address"]
        if not homewizard or discover is None:
            status.set(**{"meter connection": f"{name}: no address (fill it in on the settings page)"})
            return None
        try:
            found = discover()
        except Exception as err:  # noqa: BLE001 - discovery is best effort
            status.set(**{"meter connection": f"HomeWizard: searching failed ({err}); fill in the address"})
            return None
        if len(found) == 1:
            state["address"] = found[0].address
            log.info("HomeWizard found at %s (%s)", found[0].address, found[0].name)
            status.set(**{"meter connection": f"HomeWizard at {found[0].address} (found automatically)"})
            return state["address"]
        status.set(**{"meter connection": "HomeWizard: none found" if not found else
                      f"HomeWizard: {len(found)} found, choose one on the settings page"})
        return None

    def on_unreachable() -> None:
        status.set(**{"last error": f"{_now()} {name} not reachable"})
        if not configured:
            state["address"] = ""  # found automatically: search again next time (new IP?)

    if configured:
        status.set(**{"meter connection": f"{name} at {configured}"})
    if homewizard:
        from energy_adapters.readers.homewizard_http import homewizard_readings as readings
    else:
        from energy_adapters.readers.youless_http import youless_readings as readings
    yield from readings(
        site_id=cfg["site"]["site_id"],
        meter_id=cfg["site"].get("meter_id") or "mtr01",
        address=address,
        interval_min=int(reader_cfg.get("interval_min", 5)),
        should_stop=should_stop,
        on_unreachable=on_unreachable,
    )


# ---------------------------------------------------------------- run

def run_once(cfg: dict[str, Any], should_stop: Callable[[], bool], status: Status,
             discover: Callable[[], list] | None = None) -> None:
    """Run one adapter with one set of settings, until should_stop()."""
    adapter = cfg["adapter"]
    site_id = cfg["site"]["site_id"]
    client = connect_mqtt(cfg["mqtt"], cfg["mqtt"].get("client_id") or f"{adapter}-{site_id}", status)
    try:
        writers = build_writers(cfg, client)
        status.set(state=f"running: {adapter}", writers=", ".join(
            w["type"] for w in cfg.get("writers", []) if w.get("enabled")) or "none switched on")
        if not writers:
            log.warning("No writer switched on: readings are logged but not published")
        if adapter == "p1-serial-to-mqtt-kinheimv0":
            source = p1_serial_source(cfg, should_stop, status)
        else:
            source = http_source(cfg, should_stop, status, discover)
        for reading in source:
            log.info("Reading %s: import %.3f kWh, export %.3f kWh",
                     reading.timestamp, reading.energy_import_kwh, reading.energy_export_kwh)
            status.set(**{"last reading": f"{_now()} · import {reading.energy_import_kwh:.3f} kWh, "
                                          f"export {reading.energy_export_kwh:.3f} kWh"})
            for writer in writers:
                writer.write(reading)
    finally:
        client.loop_stop()
        client.disconnect()


def run(file_cfg: dict[str, Any], store: SettingsStore | None, status: Status,
        stopping: Callable[[], bool], discover: Callable[[], list] | None = None) -> None:
    """Keep the adapter running with the current settings; restart it when they change."""
    def changed() -> bool:
        return bool(store and store.changed.is_set())

    while not stopping():
        if store:
            store.changed.clear()
        cfg = effective_config(file_cfg, store.get() if store else EMPTY)
        missing = missing_settings(cfg)
        try:
            if missing:
                raise ConfigError("waiting for settings: " + ", ".join(missing))
            run_once(cfg, lambda: stopping() or changed(), status, discover)
        except ConfigError as err:
            log.warning("%s", err)
            status.set(state=str(err))
            while not stopping() and not changed():
                time.sleep(0.5)
        except Exception as err:
            log.exception("Adapter stopped with an error; retrying in 30 s")
            status.set(state=f"error: {err} (retrying in 30 s)")
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline and not stopping() and not changed():
                time.sleep(0.5)
        if changed():
            log.info("Settings changed: restarting the adapter")
            status.set(state="restarting with the new settings")


def settings_path(cfg: dict[str, Any], config_file: str) -> Path:
    """Where the page's settings are stored: config, else systemd's StateDirectory, else next to the config."""
    web = cfg.get("web") or {}
    if web.get("settings_file"):
        return Path(web["settings_file"])
    if os.environ.get("STATE_DIRECTORY"):
        return Path(os.environ["STATE_DIRECTORY"].split(":")[0]) / "settings.json"
    return Path(config_file).with_suffix(".settings.json")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Run an energy adapter.")
    parser.add_argument("--config", required=True, help="adapter config file (YAML)")
    parser.add_argument("--log-level", default="INFO")
    parser.add_argument("--version", action="version", version=__version__)
    args = parser.parse_args(argv)
    logging.basicConfig(level=args.log_level.upper(), format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    with open(args.config, encoding="utf-8") as f:
        file_cfg = yaml.safe_load(f) or {}

    status = Status()
    stop = {"now": False}
    signal.signal(signal.SIGTERM, lambda *_: stop.update(now=True))
    signal.signal(signal.SIGINT, lambda *_: stop.update(now=True))

    def discover():
        from energy_adapters.discovery import find_homewizard_p1
        return find_homewizard_p1()

    from energy_adapters.readers.p1_serial import candidate_ports

    web_cfg = file_cfg.get("web") or {}
    store = None
    server = None
    if web_cfg.get("enabled", True):
        password = os.environ.get(web_cfg.get("password_env", "WEB_PASSWORD"), "")
        if not password:
            log.error("Settings page OFF: set the environment variable %s (its login password)",
                      web_cfg.get("password_env", "WEB_PASSWORD"))
        else:
            store = SettingsStore(settings_path(file_cfg, args.config))
            server = SettingsWebServer(store, status, lambda: file_cfg, web_cfg.get("username", "admin"), password,
                                       web_cfg.get("bind", "0.0.0.0"), int(web_cfg.get("port", 8080)), discover,
                                       candidate_ports)
            server.start()
    try:
        run(file_cfg, store, status, lambda: stop["now"], discover)
    finally:
        if server:
            server.stop()


if __name__ == "__main__":
    sys.exit(main())
