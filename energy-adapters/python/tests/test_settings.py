# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Fred de Borst and contributors
# See NOTICE.md for additional terms.
import copy
import os
import stat

from energy_adapters.settings import EMPTY, SettingsStore, apply_form, effective_config, missing_settings

FILE_CFG = {"adapter": "p1-serial-to-mqtt-kinheimv0", "site": {"site_id": "fromfile", "meter_id": "mtr01"},
            "mqtt": {"host": "file.example", "port": 8883},
            "reader": {"serial": {"port": "/dev/ttyUSB0"}},
            "writers": [{"type": "mqtt-kinheimv0", "enabled": False}]}


def empty():
    return copy.deepcopy(EMPTY)


def test_page_values_win_and_empty_fields_keep_the_file():
    web, err = apply_form(empty(), {"site_id": "fromweb", "mqtt_password": "p", "writer_mqtt-kinheimv0": "1"})
    assert err is None
    cfg = effective_config(FILE_CFG, web)
    assert cfg["site"] == {"site_id": "fromweb", "meter_id": "mtr01"}
    assert cfg["mqtt"]["host"] == "file.example" and cfg["mqtt"]["password"] == "p"
    assert cfg["writers"][0]["enabled"] is True


def test_password_is_kept_when_left_empty_and_can_be_removed():
    web, _ = apply_form(empty(), {"mqtt_password": "secret"})
    web, _ = apply_form(web, {"mqtt_password": ""})
    assert web["mqtt"]["password"] == "secret"
    web, _ = apply_form(web, {"mqtt_password_clear": "1"})
    assert web["mqtt"]["password"] == ""


def test_invalid_values_are_rejected():
    for form in ({"mqtt_host": "bad host"}, {"mqtt_port": "70000"}, {"site_id": "a b"},
                 {"serial_port": "/etc/passwd; x"}, {"serial_baudrate": "4800"}, {"source_type": "x"},
                 {"address": "192.0.2.4/../x"}, {"address": "192.0.2.4:99999"}, {"address": "192.0.2.4:80/x"}):
        current = empty()
        new, err = apply_form(current, form)
        assert err and new is current, form


def test_homewizard_choice():
    web, _ = apply_form(empty(), {"source_type": "homewizard-http", "address": "http://192.0.2.2/"})
    cfg = effective_config({}, web)
    assert cfg["adapter"] == "homewizard-http-to-mqtt-kinheimv0"
    assert cfg["reader"]["http"]["address"] == "192.0.2.2"


def test_dsmr22_baudrate_sets_7e1():
    web, _ = apply_form(empty(), {"serial_baudrate": "9600"})
    serial = effective_config(FILE_CFG, web)["reader"]["serial"]
    assert (serial["baudrate"], serial["bytesize"], serial["parity"]) == (9600, 7, "E")


def test_missing_settings():
    assert missing_settings({}) == ["meter connection", "MQTT host", "site ID"]
    assert missing_settings(FILE_CFG) == []


def test_store_writes_mode_600_and_signals(tmp_path):
    store = SettingsStore(tmp_path / "s" / "settings.json")
    data, _ = apply_form(empty(), {"mqtt_password": "secret"})
    store.save(data)
    assert store.changed.is_set() and store.version == 1
    mode = stat.S_IMODE(os.stat(tmp_path / "s" / "settings.json").st_mode)
    assert mode == 0o600
    assert SettingsStore(tmp_path / "s" / "settings.json").get()["mqtt"]["password"] == "secret"


def test_three_connection_types():
    usb = effective_config({}, apply_form(empty(), {"source_type": "p1-usb"})[0])
    gpio = effective_config({}, apply_form(empty(), {"source_type": "p1-gpio"})[0])
    own = effective_config({}, apply_form(empty(), {"source_type": "p1-gpio", "serial_port": "/dev/ttyAMA0"})[0])
    youless = effective_config({}, apply_form(empty(), {"source_type": "youless-http"})[0])
    assert usb["adapter"] == gpio["adapter"] == "p1-serial-to-mqtt-kinheimv0"
    assert "port" not in usb["reader"].get("serial", {})          # default /dev/ttyUSB0 in the reader
    assert gpio["reader"]["serial"]["port"] == "/dev/serial0"
    assert own["reader"]["serial"]["port"] == "/dev/ttyAMA0"       # page value wins
    assert youless["adapter"] == "youless-http-to-mqtt-kinheimv0"
    assert "YouLess address" in missing_settings(youless)


def test_dongle_address_with_port():
    web, err = apply_form(empty(), {"address": "http://192.0.2.11:8080/"})
    assert err is None and web["source"]["address"] == "192.0.2.11:8080"
