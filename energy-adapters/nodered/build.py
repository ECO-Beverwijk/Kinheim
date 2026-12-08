# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Fred de Borst and contributors
# See NOTICE.md for additional terms.
"""
Builds the Node-RED downloads in nodered/dist/ from the sources in
nodered/src/ (parsers/, readers/, writers/, shared/, settings/).

    python3 nodered/build.py

Outputs (all generated; never edit them by hand):

  dist/<adapter>.json   one ready-to-import file per adapter: only that reader,
                        the ECO-Kinheim writer, the settings page and the broker.
                        Empty site ID and address: filled in on the settings page.
  dist/all-adapters.json  every reader and writer, with the tabs of the
                        ECO-Kinheim sites (demo0001, demo0002, demo0003, demo0004).
  dist/composer.html    a page to pick a reader and writers and download a
                        custom file; works offline.

The building blocks below are defined ONCE. The bundles repeat them, but
only in generated files, so they can never drift apart.
"""
import json
import pathlib

HERE = pathlib.Path(__file__).parent
SRC = HERE / "src"
DIST = HERE / "dist"


def js(name, **replace):
    """Read a source file and fill in __PLACEHOLDERS__."""
    code = (SRC / name).read_text(encoding="utf-8")
    for key, value in replace.items():
        code = code.replace(f"__{key}__", value)
    return code


def function_node(id, z, name, code, x, y, init="", final=""):
    return {"id": id, "type": "function", "z": z, "name": name, "func": code,
            "outputs": 1, "timeout": 0, "noerr": 0, "initialize": init,
            "finalize": final, "libs": [], "x": x, "y": y, "wires": [[]]}


def env_def(name, typ, value, label):
    return {"name": name, "type": typ, "value": value,
            "ui": {"label": {"en-US": label}, "type": "input",
                   "opts": {"types": [typ, "env"]}}}


def status_node(id, z, scope, x, y):
    return {"id": id, "type": "status", "z": z, "name": "", "scope": scope,
            "x": x, "y": y, "wires": [[]]}


def instance_env(pairs):
    return [{"name": n, "value": v, "type": t} for n, v, t in pairs]


# Existing production broker node: included unchanged so the export
# imports on its own. When importing next to the running flows,
# untick it so the existing node (with credentials) is used.
BROKER = "54cd1d750c5df866"


# ---------------------------------------------------------------- readers

def http_reader(sf, name, endpoint, parse_file, info, default_url, ids):
    plan, http, parse, status = ids
    return [
        {"id": sf, "type": "subflow", "name": name, "info": info,
         "category": "energy adapters",
         "in": [{"x": 60, "y": 80, "wires": [{"id": plan}]}],
         "out": [{"x": 780, "y": 80, "wires": [{"id": parse, "port": 0}]}],
         "env": [env_def("ADAPTER_ID", "str", "", "Adapter ID (settings page)"),
                 env_def("DEVICE_URL", "str", default_url, "Device address"),
                 env_def("INTERVAL_MIN", "num", "5", "Interval (minutes)"),
                 env_def("READ_ON_START", "bool", "true", "Read once on start"),
                 env_def("SITE_ID", "str", "", "Site ID"),
                 env_def("METER_ID", "str", "mtr01", "Meter ID")],
         "meta": {"module": name, "version": "1.0.0",
                  "desc": f"{endpoint} to MeterReading", "license": ""},
         "color": "#C0DEED", "icon": "font-awesome/fa-tachometer",
         "status": {"x": 780, "y": 160, "wires": [{"id": status, "port": 0}]}},
        dict(function_node(plan, sf, "1 · prepare request",
                           js("shared/settings.js") + "\n\n" + js("shared/reader-schedule-message.js", READER=name, ENDPOINT=endpoint), 210, 80,
                           init=js("shared/reader-schedule-start.js", READER=name),
                           final=js("shared/reader-schedule-stop.js", READER=name)),
             wires=[[http]]),
        {"id": http, "type": "http request", "z": sf, "name": f"2 · GET {endpoint}",
         "method": "GET", "ret": "txt", "paytoqs": "ignore", "url": "", "tls": "",
         "persist": False, "proxy": "", "insecureHTTPParser": False, "authType": "",
         "senderr": False, "headers": [], "x": 420, "y": 80, "wires": [[parse]]},
        function_node(parse, sf, "3 · parse to MeterReading", js("shared/settings.js") + "\n\n" + js(parse_file), 630, 80),
        status_node(status, sf, [plan, parse], 630, 160),
    ]


READER_YOULESS = "a1d0b0000000b001"
READER_HOMEWIZARD = "a1d0e0000000e001"

youless_reader = http_reader(
    READER_YOULESS, "youless-http-reader", "/e", "readers/youless-http-reader.js",
    ("**Reader** · reads a YouLess (P1 dongle) over HTTP (`/e`) and outputs a "
     "`MeterReading` (schemaVersion 1).\n\n"
     "### Input\nOptional. Every message triggers an extra reading (for testing).\n\n"
     "### Output\n`msg.payload` = MeterReading with totals and per-tariff meter readings, "
     "current power, and gas in `extra`.\n\n"
     "### Settings\n- **DEVICE_URL**: YouLess address, e.g. `http://192.0.2.11`\n"
     "- **INTERVAL_MIN**: minutes between readings, aligned to the clock\n"
     "- **READ_ON_START**: read once right after deploy\n"
     "- **SITE_ID** / **METER_ID**: identity of the metering point\n\n"
     "Errors (no connection, missing meter reading) give a red status and a warning; "
     "nothing is sent."),
    "http://192.0.2.11",
    ("a1d0b0000000b010", "a1d0b0000000b020", "a1d0b0000000b030", "a1d0b0000000b040"))

homewizard_reader = http_reader(
    READER_HOMEWIZARD, "homewizard-http-reader", "/api/v1/data", "readers/homewizard-http-reader.js",
    ("**Reader** · reads a HomeWizard Wi-Fi P1 meter over its local API v1 "
     "(`/api/v1/data`) and outputs a `MeterReading` (schemaVersion 1).\n\n"
     "### Input\nOptional. Every message triggers an extra reading (for testing).\n\n"
     "### Output\n`msg.payload` = MeterReading with totals and per-tariff meter readings, "
     "current power, per-phase values, and gas and Wi-Fi strength in `extra`.\n\n"
     "### Settings\n- **DEVICE_URL**: HomeWizard address, e.g. `http://192.0.2.2`. "
     "Give the meter a fixed IP address in the router (see README).\n"
     "- **INTERVAL_MIN**: minutes between readings, aligned to the clock\n"
     "- **READ_ON_START**: read once right after deploy\n"
     "- **SITE_ID** / **METER_ID**: identity of the metering point\n\n"
     "The local API must be enabled in the HomeWizard Energy app."),
    "http://192.0.2.2",
    ("a1d0e0000000e010", "a1d0e0000000e020", "a1d0e0000000e030", "a1d0e0000000e040"))


# Home Assistant reader: no HTTP request. State messages come in through the
# subflow input (from the user's own Home Assistant nodes); a clock node
# triggers a snapshot every INTERVAL_MIN minutes.
READER_HA = "a1d0900000009001"
HA = {"clock": "a1d0900000009010", "collect": "a1d0900000009020", "status": "a1d0900000009040"}

homeassistant_reader = [
    {"id": READER_HA, "type": "subflow", "name": "homeassistant-ws-reader",
     "info": ("**Reader** · takes P1 meter states from Home Assistant nodes "
              "(node-red-contrib-home-assistant-websocket) and outputs one `MeterReading` "
              "snapshot (schemaVersion 1) every `INTERVAL_MIN` minutes.\n\n"
              "### Input\nState messages from **events: state** or **current state** nodes, "
              "or plain messages with `topic` = entity ID and `payload` = value. "
              "Messages for other entities are ignored. A message with `tick: true` "
              "triggers an extra snapshot (for testing).\n\n"
              "### Output\n`msg.payload` = MeterReading with totals and per-tariff meter readings, "
              "current power, and gas in `extra`.\n\n"
              "### Settings\n- **ENTITY_IMPORT_T1 / _T2, ENTITY_EXPORT_T1 / _T2**: required\n"
              "- **ENTITY_POWER_NET** (signed) or **ENTITY_POWER_IMPORT / _EXPORT**: optional\n"
              "- **ENTITY_GAS**: optional\n"
              "- **INTERVAL_MIN**: minutes between snapshots, aligned to the clock\n"
              "- **MAX_SILENCE_MIN**: no snapshot if Home Assistant sent nothing for this long\n"
              "- **SITE_ID** / **METER_ID**: identity of the metering point\n\n"
              "Units come from `unit_of_measurement` (kWh, Wh, W, kW, m³)."),
     "category": "energy adapters",
     "in": [{"x": 60, "y": 80, "wires": [{"id": HA["collect"]}]}],
     "out": [{"x": 640, "y": 80, "wires": [{"id": HA["collect"], "port": 0}]}],
     "env": [env_def("ADAPTER_ID", "str", "", "Adapter ID (settings page)"),
             env_def("ENTITY_IMPORT_T1", "str", "sensor.electricity_meter_energy_consumption_tarif_1", "Entity: import tariff 1 (low)"),
             env_def("ENTITY_IMPORT_T2", "str", "sensor.electricity_meter_energy_consumption_tarif_2", "Entity: import tariff 2 (normal)"),
             env_def("ENTITY_EXPORT_T1", "str", "sensor.electricity_meter_energy_production_tarif_1", "Entity: export tariff 1 (low)"),
             env_def("ENTITY_EXPORT_T2", "str", "sensor.electricity_meter_energy_production_tarif_2", "Entity: export tariff 2 (normal)"),
             env_def("ENTITY_POWER_NET", "str", "", "Entity: net power, signed (optional)"),
             env_def("ENTITY_POWER_IMPORT", "str", "sensor.electricity_meter_power_consumption", "Entity: power import (optional)"),
             env_def("ENTITY_POWER_EXPORT", "str", "sensor.electricity_meter_power_production", "Entity: power export (optional)"),
             env_def("ENTITY_GAS", "str", "sensor.gas_meter_gas_consumption", "Entity: gas (optional)"),
             env_def("INTERVAL_MIN", "num", "5", "Interval (minutes)"),
             env_def("READ_ON_START", "bool", "false", "Snapshot once on start"),
             env_def("MAX_SILENCE_MIN", "num", "15", "Max silence from HA (minutes, 0 = off)"),
             env_def("SITE_ID", "str", "", "Site ID"),
             env_def("METER_ID", "str", "mtr01", "Meter ID")],
     "meta": {"module": "homeassistant-ws-reader", "version": "1.0.0",
              "desc": "Home Assistant P1 states to MeterReading", "license": ""},
     "color": "#C0DEED", "icon": "font-awesome/fa-home",
     "status": {"x": 640, "y": 160, "wires": [{"id": HA["status"], "port": 0}]}},
    dict(function_node(HA["clock"], READER_HA, "1 · clock",
                       js("shared/reader-clock-message.js", READER="homeassistant-ws-reader"), 200, 160,
                       init=js("shared/reader-schedule-start.js", READER="homeassistant-ws-reader"),
                       final=js("shared/reader-schedule-stop.js", READER="homeassistant-ws-reader")),
         wires=[[HA["collect"]]]),
    function_node(HA["collect"], READER_HA, "2 · collect states, emit MeterReading",
                  js("shared/settings.js") + "\n\n" + js("readers/homeassistant-ws-reader.js"), 400, 80),
    status_node(HA["status"], READER_HA, [HA["clock"], HA["collect"]], 400, 160),
]


# P1 telegram reader: no transport inside. Raw data comes in from a
# "serial in" or "tcp in" node in the adapter tab, because those nodes need
# a config node (serial port, host) that differs per machine.
READER_P1 = "a1d0700000007001"
P1 = {"parse": "a1d0700000007010", "status": "a1d0700000007040"}

p1_reader = [
    {"id": READER_P1, "type": "subflow", "name": "p1-telegram-reader",
     "info": ("**Reader** · takes raw P1 data (DSMR telegrams) from a **serial in** or **tcp in** "
              "node, checks the CRC, and outputs one `MeterReading` (schemaVersion 1) per "
              "interval, using the meter's own clock.\n\n"
              "### Input\nRaw P1 data in pieces of any size (string or Buffer).\n\n"
              "### Outputs\n1. `MeterReading`, once per interval boundary (:00, :05, ...).\n"
              "2. Diagnostics: every telegram with all OBIS values (`msg.payload.objects`) "
              "and the raw text (`msg.telegram`).\n\n"
              "### Settings\n- **INTERVAL_MIN**: minutes between readings (default 5)\n"
              "- **TOLERANCE_S**: how far from the boundary a telegram may be (default 5; "
              "keep at least 5 for DSMR 4 meters that send every 10 s)\n"
              "- **SITE_ID** / **METER_ID**: identity of the metering point"),
     "category": "energy adapters",
     "in": [{"x": 60, "y": 80, "wires": [{"id": P1["parse"]}]}],
     "out": [{"x": 520, "y": 60, "wires": [{"id": P1["parse"], "port": 0}]},
             {"x": 520, "y": 120, "wires": [{"id": P1["parse"], "port": 1}]}],
     "outputLabels": ["MeterReading", "diagnostics: every telegram"],
     "env": [env_def("ADAPTER_ID", "str", "", "Adapter ID (settings page)"),
             env_def("INTERVAL_MIN", "num", "5", "Interval (minutes)"),
             env_def("TOLERANCE_S", "num", "5", "Tolerance around boundary (s)"),
             env_def("SITE_ID", "str", "", "Site ID"),
             env_def("METER_ID", "str", "mtr01", "Meter ID")],
     "meta": {"module": "p1-telegram-reader", "version": "1.0.0",
              "desc": "DSMR P1 telegrams to MeterReading", "license": ""},
     "color": "#C0DEED", "icon": "font-awesome/fa-plug",
     "status": {"x": 520, "y": 180, "wires": [{"id": P1["status"], "port": 0}]}},
    dict(function_node(P1["parse"], READER_P1, "1 · assemble, check CRC, parse, snapshot",
                       js("shared/settings.js") + "\n\n" + js("parsers/dsmr-telegram-parser.js") + "\n\n" + js("readers/p1-telegram-reader.js"),
                       290, 80),
         outputs=2, wires=[[], []]),
    status_node(P1["status"], READER_P1, [P1["parse"]], 290, 180),
]


# ---------------------------------------------------------------- writers

def mqtt_writer(sf, name, js_file, info, env, ids, func_name):
    func, delay, mqtt, status = ids
    return [
        {"id": sf, "type": "subflow", "name": name, "info": info,
         "category": "energy adapters",
         "in": [{"x": 60, "y": 80, "wires": [{"id": func}]}], "out": [],
         "env": env,
         "meta": {"module": name, "version": "1.0.0", "desc": info.split("\n")[0], "license": ""},
         "color": "#D8BFD8", "icon": "node-red/bridge.svg",
         "status": {"x": 780, "y": 160, "wires": [{"id": status, "port": 0}]}},
        dict(function_node(func, sf, func_name, js(js_file), 220, 80), wires=[[delay]]),
        {"id": delay, "type": "delay", "z": sf, "name": "2 · jitter (msg.delay)",
         "pauseType": "delayv", "timeout": "1", "timeoutUnits": "seconds", "rate": "1",
         "nbRateUnits": "1", "rateUnits": "second", "randomFirst": "1", "randomLast": "5",
         "randomUnits": "seconds", "drop": False, "allowrate": False, "outputs": 1,
         "x": 450, "y": 80, "wires": [[mqtt]]},
        {"id": mqtt, "type": "mqtt out", "z": sf, "name": "3 · publish", "topic": "",
         "qos": "", "retain": "", "respTopic": "", "contentType": "application/json",
         "userProps": "", "correl": "", "expiry": "", "broker": BROKER,
         "x": 660, "y": 80, "wires": []},
        status_node(status, sf, [func], 630, 160),
    ]


WRITER_V0 = "a1d0c0000000c001"
WRITER_JSON = "a1d0d0000000d001"

writer_v0 = mqtt_writer(
    WRITER_V0, "mqtt-kinheimv0-writer", "writers/mqtt-kinheimv0-writer.js",
    ("**Writer** · translates a `MeterReading` into the current ECO-Kinheim production "
     "format (`site_id`, `meter_id`, `imp_low_kwh`, ..., `timestamp` in nanoseconds) "
     "and publishes it over MQTT.\n\n"
     "Requires the tariff fields `energyImportT1KWh`, `energyImportT2KWh`, "
     "`energyExportT1KWh`, `energyExportT2KWh`.\n\n"
     "### Settings\n- **MQTT_TOPIC**: default `energy`\n"
     "- **MQTT_QOS**: default 2 (as in production)\n"
     "- **JITTER_MIN_S / JITTER_MAX_S**: random wait before publishing\n\n"
     "Broker: the *HiveMQ-Kinheim* node."),
    [env_def("MQTT_TOPIC", "str", "energy", "MQTT topic"),
     env_def("MQTT_QOS", "num", "2", "QoS (0, 1 or 2)"),
     env_def("JITTER_MIN_S", "num", "1", "Jitter minimum (s)"),
     env_def("JITTER_MAX_S", "num", "5", "Jitter maximum (s)")],
    ("a1d0c0000000c010", "a1d0c0000000c020", "a1d0c0000000c030", "a1d0c0000000c040"),
    "1 · translate to kinheim-v0")

writer_json = mqtt_writer(
    WRITER_JSON, "mqtt-json-writer", "writers/mqtt-json-writer.js",
    ("**Writer** · publishes a `MeterReading` unchanged as JSON over MQTT on "
     "`<TOPIC_PREFIX>/<siteId>/<meterId>/meterreading`.\n\n"
     "### Settings\n- **TOPIC_PREFIX**: default `energy-v1`\n- **MQTT_QOS**: default 1\n"
     "- **JITTER_MIN_S / JITTER_MAX_S**: random wait before publishing"),
    [env_def("TOPIC_PREFIX", "str", "energy-v1", "Topic prefix"),
     env_def("MQTT_QOS", "num", "1", "QoS (0, 1 or 2)"),
     env_def("JITTER_MIN_S", "num", "1", "Jitter minimum (s)"),
     env_def("JITTER_MAX_S", "num", "5", "Jitter maximum (s)")],
    ("a1d0d0000000d010", "a1d0d0000000d020", "a1d0d0000000d030", "a1d0d0000000d040"),
    "1 · check and address")


# ---------------------------------------------------------------- adapter tabs

WRITER_INSTANCES = {
    "kinheimv0": lambda i, tab: {"id": i(20), "type": "subflow:" + WRITER_V0, "z": tab,
                                 "name": "ECO-Kinheim (energy)",
                                 "env": instance_env([("MQTT_TOPIC", "energy", "str"), ("MQTT_QOS", "2", "num"),
                                                      ("JITTER_MIN_S", "1", "num"), ("JITTER_MAX_S", "5", "num")]),
                                 "x": 500, "y": 140, "wires": []},
    "json": lambda i, tab: {"id": i(30), "type": "subflow:" + WRITER_JSON, "z": tab,
                            "name": "MeterReading (energy-v1)",
                            "env": instance_env([("TOPIC_PREFIX", "energy-v1", "str"), ("MQTT_QOS", "1", "num")]),
                            "x": 510, "y": 200, "wires": []},
}


def adapter_tab(tab, label, info, comment, reader_sf, reader_name, reader_env,
                id_prefix, writers=(("kinheimv0", False), ("json", True))):
    """An adapter tab: reader instance -> writer instances (+ debug, test inject).

    writers: (writer key, disabled) pairs, see WRITER_INSTANCES.
    """
    i = lambda n: f"{id_prefix}{n:03d}"
    writer_nodes = []
    for key, disabled in writers:
        w = WRITER_INSTANCES[key](i, tab)
        if disabled:
            w["d"] = True
            w["name"] += " (disabled)"
        writer_nodes.append(w)
    return [
        {"id": tab, "type": "tab", "label": label, "disabled": False, "info": info, "env": []},
        {"id": i(2), "type": "comment", "z": tab, "name": comment,
         "info": "This tab is wiring only. All logic lives in the subflows.\n"
                 "Settings: http://<node-red>:1880/energy-adapters, or double-click a subflow node.",
         "x": 290, "y": 60, "wires": []},
        {"id": i(10), "type": "subflow:" + reader_sf, "z": tab, "name": reader_name,
         "env": instance_env(reader_env), "x": 190, "y": 140,
         "wires": [[w["id"] for w in writer_nodes] + [i(40)]]},
        *writer_nodes,
        {"id": i(40), "type": "debug", "z": tab, "name": "show MeterReading",
         "active": False, "tosidebar": True, "console": False, "tostatus": False,
         "complete": "payload", "targetType": "msg", "statusVal": "", "statusType": "auto",
         "x": 500, "y": 260, "wires": []},
        {"id": i(50), "type": "inject", "z": tab, "name": "read now (test)",
         "props": [{"p": "payload"}], "repeat": "", "crontab": "", "once": False,
         "onceDelay": 0.1, "topic": "", "payload": "", "payloadType": "date",
         "x": 170, "y": 220, "wires": [[i(10)]]},
    ]


def homeassistant_extras(nodes, tab, id_prefix):
    """The test inject sends a tick; a link-in node gives the user's HA nodes a way in."""
    for n in nodes:
        if n["type"] == "inject":
            n["props"] = [{"p": "tick", "v": "true", "vt": "bool"}]
            n["payloadType"] = "str"
            n["name"] = "snapshot now (test)"
    nodes.append({"id": f"{id_prefix}060", "type": "link in", "z": tab,
                  "name": "to homeassistant-ws-reader", "links": [], "x": 140, "y": 300,
                  "wires": [[f"{id_prefix}010"]]})
    nodes.append({"id": f"{id_prefix}061", "type": "comment", "z": tab,
                  "name": "← wire your HA 'events: state' node here (Output on connect: on)",
                  "info": ("Use one events: state node per entity, or one node whose entity filter "
                           "matches all P1 entities. Enable 'Output on connect' so the reader has all "
                           "values right after a restart. Messages for other entities are ignored."),
                  "x": 400, "y": 300, "wires": []})
    return nodes


SERIAL_PORT = "8228936f2632fb4c"


def p1_extras(nodes, tab, id_prefix):
    """Two reader outputs (MeterReading, diagnostics); serial in + alternative tcp in; no test inject."""
    reader_id = f"{id_prefix}010"
    for n in nodes:
        if n["id"] == reader_id:
            n["x"] = 360
            n["wires"] = [n["wires"][0], [f"{id_prefix}070"]]
            n["inputs"] = 1
            n["outputs"] = 2
    nodes = [n for n in nodes if n["type"] != "inject"]   # the meter sends by itself
    nodes += [
        {"id": f"{id_prefix}060", "type": "serial in", "z": tab, "name": "P1 USB cable",
         "serial": SERIAL_PORT, "x": 130, "y": 140, "wires": [[reader_id]]},
        {"id": f"{id_prefix}061", "type": "tcp in", "z": tab, "d": True,
         "name": "P1 network dongle (TCP, alternative)", "server": "client",
         "host": "192.0.2.50", "port": "8088", "datamode": "stream", "datatype": "utf8",
         "newline": "", "topic": "", "trim": False, "base64": False, "tls": "",
         "x": 170, "y": 200, "wires": [[reader_id]]},
        {"id": f"{id_prefix}070", "type": "debug", "z": tab, "name": "diagnostics: every telegram",
         "active": False, "tosidebar": True, "console": False, "tostatus": False,
         "complete": "payload", "targetType": "msg", "statusVal": "", "statusType": "auto",
         "x": 620, "y": 320, "wires": []},
    ]
    return nodes


youless_tab = adapter_tab(
    "a1d0a0000000a001", "youless-http-to-mqtt-kinheimv0",
    ("Adapter demo0001 · YouLess (P1) over HTTP to MQTT in the ECO-Kinheim format.\n\n"
     "Wiring: `youless-http-reader` → `mqtt-kinheimv0-writer`. "
     "`mqtt-json-writer` is ready but disabled.\n\n"
     "See nodered/adapters/youless-http-to-mqtt-kinheimv0/README.md."),
    "DEMO · YouLess 192.0.2.11 → MQTT 'energy' (ECO-Kinheim)",
    READER_YOULESS, "YouLess demo0001",
    [("ADAPTER_ID", "youless-demo0001", "str"), ("DEVICE_URL", "http://192.0.2.11", "str"), ("INTERVAL_MIN", "5", "num"),
     ("READ_ON_START", "true", "bool"), ("SITE_ID", "demo0001", "str"),
     ("METER_ID", "mtr01", "str")],
    id_prefix="a1d0a0000000a", writers=(("kinheimv0", False), ("json", True)))

homewizard_tab = adapter_tab(
    "a1d0f0000000f001", "homewizard-http-to-mqtt-kinheimv0",
    ("Adapter demo0002 · HomeWizard P1 meter over HTTP (local API v1) to MQTT in the "
     "ECO-Kinheim format.\n\n"
     "Wiring: `homewizard-http-reader` → `mqtt-kinheimv0-writer`. The writer is DISABLED, "
     "as the MQTT output was in the original flow. Enable it to go live.\n\n"
     "See nodered/adapters/homewizard-http-to-mqtt-kinheimv0/README.md."),
    "DEMO · HomeWizard 192.0.2.2 → MQTT 'energy' (writer disabled, as before)",
    READER_HOMEWIZARD, "HomeWizard demo0002",
    [("ADAPTER_ID", "homewizard-demo0002", "str"), ("DEVICE_URL", "http://192.0.2.2", "str"), ("INTERVAL_MIN", "5", "num"),
     ("READ_ON_START", "true", "bool"), ("SITE_ID", "demo0002", "str"),
     ("METER_ID", "mtr01", "str")],
    id_prefix="a1d0f0000000f", writers=(("kinheimv0", True), ("json", True)))


homeassistant_tab = adapter_tab(
    "a1d0800000008001", "homeassistant-ws-to-mqtt-kinheimv0",
    ("Adapter demo0003 · P1 meter states from Home Assistant to MQTT in the ECO-Kinheim format.\n\n"
     "Wire your Home Assistant **events: state** node(s) into the reader, directly or "
     "through the link-in node **to homeassistant-ws-reader**.\n\n"
     "Wiring: `homeassistant-ws-reader` → `mqtt-kinheimv0-writer` (disabled until tested).\n\n"
     "See nodered/adapters/homeassistant-ws-to-mqtt-kinheimv0/README.md."),
    "DEMO · Home Assistant P1 entities → MQTT 'energy' (writer disabled until tested)",
    READER_HA, "Home Assistant demo0003",
    [("ADAPTER_ID", "homeassistant-demo0003", "str"),
     ("ENTITY_IMPORT_T1", "sensor.electricity_meter_energy_consumption_tarif_1", "str"),
     ("ENTITY_IMPORT_T2", "sensor.electricity_meter_energy_consumption_tarif_2", "str"),
     ("ENTITY_EXPORT_T1", "sensor.electricity_meter_energy_production_tarif_1", "str"),
     ("ENTITY_EXPORT_T2", "sensor.electricity_meter_energy_production_tarif_2", "str"),
     ("ENTITY_POWER_NET", "", "str"),
     ("ENTITY_POWER_IMPORT", "sensor.electricity_meter_power_consumption", "str"),
     ("ENTITY_POWER_EXPORT", "sensor.electricity_meter_power_production", "str"),
     ("ENTITY_GAS", "sensor.gas_meter_gas_consumption", "str"),
     ("INTERVAL_MIN", "5", "num"), ("READ_ON_START", "false", "bool"),
     ("MAX_SILENCE_MIN", "15", "num"),
     ("SITE_ID", "demo0003", "str"), ("METER_ID", "mtr01", "str")],
    id_prefix="a1d0800000008", writers=(("kinheimv0", True), ("json", True)))

homeassistant_tab = homeassistant_extras(homeassistant_tab, "a1d0800000008001", "a1d0800000008")


p1_tab = adapter_tab(
    "a1d0600000006001", "p1-serial-to-mqtt-kinheimv0",
    ("Adapter demo0004 · P1 USB cable on the Raspberry Pi to MQTT in the ECO-Kinheim format.\n\n"
     "Wiring: serial in → `p1-telegram-reader` → `mqtt-kinheimv0-writer`. The writer is "
     "DISABLED, as the MQTT output was in the original flow.\n\n"
     "Alternative input: the disabled tcp in node for a network P1 dongle. Use one input only.\n\n"
     "See nodered/adapters/p1-serial-to-mqtt-kinheimv0/README.md."),
    "DEMO · P1 cable /dev/ttyUSB0 → MQTT 'energy' (writer disabled, as before)",
    READER_P1, "P1 demo0004",
    [("ADAPTER_ID", "p1-demo0004", "str"), ("INTERVAL_MIN", "5", "num"), ("TOLERANCE_S", "5", "num"),
     ("SITE_ID", "demo0004", "str"), ("METER_ID", "mtr01", "str")],
    id_prefix="a1d0600000006", writers=(("kinheimv0", True), ("json", True)))

p1_tab = p1_extras(p1_tab, "a1d0600000006001", "a1d0600000006")

# ---------------------------------------------------------------- settings page
# A small web page served by Node-RED itself (core nodes only):
#   http://<node-red>:1880/energy-adapters
# for the MQTT broker and, per adapter, device address, site ID and meter ID.
ST = "a1d0500000005001"
settings_tab = [
    {"id": ST, "type": "tab", "label": "energy-adapters settings", "disabled": False,
     "info": ("Settings page for all energy adapters on this Node-RED:\n\n"
              "**http://<node-red>:1880/energy-adapters**\n\n"
              "Protect it with `httpNodeAuth` in settings.js, and enable a persistent context "
              "store so the settings survive a restart. See nodered/README.md."), "env": []},
    {"id": "a1d0500000005002", "type": "comment", "z": ST,
     "name": "Settings page: http://<node-red>:1880/energy-adapters (protect with httpNodeAuth)",
     "info": "", "x": 330, "y": 40, "wires": []},
    {"id": "a1d0500000005010", "type": "http in", "z": ST, "name": "GET settings page",
     "url": "/energy-adapters", "method": "get", "upload": False, "swaggerDoc": "",
     "x": 150, "y": 100, "wires": [["a1d0500000005011"]]},
    function_node("a1d0500000005011", ST, "render page", js("settings/render-page.js"), 360, 100),
    {"id": "a1d0500000005012", "type": "http response", "z": ST, "name": "", "statusCode": "",
     "headers": {}, "x": 690, "y": 100, "wires": []},
    {"id": "a1d0500000005020", "type": "http in", "z": ST, "name": "POST settings",
     "url": "/energy-adapters", "method": "post", "upload": False, "swaggerDoc": "",
     "x": 140, "y": 180, "wires": [["a1d0500000005021"]]},
    dict(function_node("a1d0500000005021", ST, "check and save", js("settings/save-settings.js"), 360, 180),
         outputs=2, wires=[["a1d0500000005022"], ["a1d0500000005030"]]),
    {"id": "a1d0500000005022", "type": "http response", "z": ST, "name": "", "statusCode": "",
     "headers": {}, "x": 690, "y": 160, "wires": []},
    {"id": "a1d0500000005023", "type": "inject", "z": ST, "name": "on start",
     "props": [{"p": "payload"}], "repeat": "", "crontab": "", "once": True, "onceDelay": "3",
     "topic": "", "payload": "", "payloadType": "date", "x": 140, "y": 260,
     "wires": [["a1d0500000005024"]]},
    function_node("a1d0500000005024", ST, "apply saved broker settings", js("settings/apply-broker.js"), 380, 260),
    {"id": "a1d0500000005030", "type": "mqtt out", "z": ST,
     "name": "broker control (connect only, never publishes)", "topic": "", "qos": "", "retain": "",
     "respTopic": "", "contentType": "", "userProps": "", "correl": "", "expiry": "",
     "broker": BROKER, "x": 720, "y": 220, "wires": []},
]
settings_tab[9]["wires"] = [["a1d0500000005030"]]   # apply -> broker control
settings_tab[3]["wires"] = [["a1d0500000005012"]]   # render page -> http response


# ---------------------------------------------------------------- config nodes

config = [
    # The real broker host is not in this public repository: it is entered on the
    # settings page (or in this node). ".invalid" never resolves, so nothing leaks.
    {"id": BROKER, "type": "mqtt-broker", "name": "HiveMQ-Kinheim",
     "broker": "set-your-broker-on-the-settings-page.invalid", "port": "8883",
     "tls": "2982b7a702383c52", "clientid": "",
     "autoConnect": True, "usetls": True, "protocolVersion": "5", "keepalive": "60",
     "cleansession": True, "autoUnsubscribe": True, "birthTopic": "", "birthQos": "0",
     "birthRetain": "false", "birthPayload": "", "birthMsg": {}, "closeTopic": "",
     "closeQos": "0", "closeRetain": "false", "closePayload": "", "closeMsg": {},
     "willTopic": "", "willQos": "0", "willRetain": "false", "willPayload": "",
     "willMsg": {}, "userProps": "", "sessionExpiry": ""},
    {"id": "2982b7a702383c52", "type": "tls-config", "name": "", "cert": "", "key": "",
     "ca": "", "certname": "", "keyname": "", "caname": "", "servername": "",
     "verifyservercert": True, "alpnprotocol": ""},
    # Serial port of the P1 cable, unchanged from the original flow.
    {"id": SERIAL_PORT, "type": "serial-port", "name": "",
     "serialport": "/dev/ttyUSB0", "serialbaud": "115200", "databits": 8, "parity": "none",
     "stopbits": 1, "waitfor": "", "dtr": "none", "rts": "none", "cts": "none", "dsr": "none",
     "newline": "!", "bin": "false", "out": "char", "addchar": "", "responsetimeout": 10000},
]

# ================================================================ outputs

def check(nodes, name):
    ids = [n["id"] for n in nodes]
    assert len(ids) == len(set(ids)), f"{name}: duplicate node ids"
    known = set(ids)
    for n in nodes:
        for out in n.get("wires", []):
            for target in out:
                assert target in known, f"{name}: {n.get('name')} wired to missing {target}"
        if n["type"].startswith("subflow:"):
            assert n["type"][8:] in known, f"{name}: subflow {n['type']} missing"
    return nodes


def write_json(path, nodes):
    path.write_text(json.dumps(nodes, indent=4, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {path.relative_to(HERE.parent)} ({len(nodes)} nodes)")


broker_nodes = config[:2]
serial_nodes = config[2:]

# A generic broker node for the downloads: no fixed client ID (Node-RED makes a
# random one, so two installations never push each other off the broker).
generic_broker_nodes = [dict(broker_nodes[0], clientid=""), broker_nodes[1]]

DIST.mkdir(exist_ok=True)

# ---------------------------------------------------------------- 1. all adapters (the ECO-Kinheim sites)
all_nodes = check(youless_reader + homewizard_reader + homeassistant_reader + p1_reader
                  + writer_v0 + writer_json
                  + youless_tab + homewizard_tab + homeassistant_tab + p1_tab + settings_tab + config,
                  "all-adapters")
write_json(DIST / "all-adapters.json", all_nodes)

# ---------------------------------------------------------------- 2. one bundle per adapter
# Generic: empty site ID and device address, filled in on the settings page.
# The ECO-Kinheim writer is ON: the reader sends nothing until a site ID (and
# address) is set, so nothing reaches the platform before the user is ready.

def setup_comment(fields):
    return ("START HERE: 1 Deploy · 2 open http://<node-red>:1880/energy-adapters · "
            f"3 fill in the MQTT broker, {fields} · 4 Save")

BUNDLES = {
    "youless-http-to-mqtt-kinheimv0": dict(
        title="YouLess dongle", reader_key="youless-http", reader_nodes=youless_reader,
        reader_sf=READER_YOULESS, reader_name="YouLess", prefix="b2e0a00000000",
        fields=["deviceUrl", "siteId", "meterId"],
        env=[("ADAPTER_ID", "youless-1", "str"), ("DEVICE_URL", "", "str"), ("INTERVAL_MIN", "5", "num"),
             ("READ_ON_START", "true", "bool"), ("SITE_ID", "", "str"), ("METER_ID", "mtr01", "str")],
        comment=setup_comment("the YouLess address (http://…), site ID and meter ID"),
        description="Reads a YouLess LS120 on the P1 port over the local network (http://<youless>/e)."),
    "homewizard-http-to-mqtt-kinheimv0": dict(
        title="HomeWizard Wi-Fi P1 meter", reader_key="homewizard-http", reader_nodes=homewizard_reader,
        reader_sf=READER_HOMEWIZARD, reader_name="HomeWizard", prefix="b2e0b00000000",
        fields=["deviceUrl", "siteId", "meterId"],
        env=[("ADAPTER_ID", "homewizard-1", "str"), ("DEVICE_URL", "", "str"), ("INTERVAL_MIN", "5", "num"),
             ("READ_ON_START", "true", "bool"), ("SITE_ID", "", "str"), ("METER_ID", "mtr01", "str")],
        comment=setup_comment("the HomeWizard address (http://…), site ID and meter ID"),
        description="Reads a HomeWizard Wi-Fi P1 meter over its local API v1 (enable it in the HomeWizard app)."),
    "homeassistant-ws-to-mqtt-kinheimv0": dict(
        title="Home Assistant P1 entities", reader_key="homeassistant-ws", reader_nodes=homeassistant_reader,
        reader_sf=READER_HA, reader_name="Home Assistant", prefix="b2e0c00000000",
        fields=["siteId", "meterId"], extras=homeassistant_extras,
        env=[("ADAPTER_ID", "homeassistant-1", "str"),
             ("ENTITY_IMPORT_T1", "sensor.electricity_meter_energy_consumption_tarif_1", "str"),
             ("ENTITY_IMPORT_T2", "sensor.electricity_meter_energy_consumption_tarif_2", "str"),
             ("ENTITY_EXPORT_T1", "sensor.electricity_meter_energy_production_tarif_1", "str"),
             ("ENTITY_EXPORT_T2", "sensor.electricity_meter_energy_production_tarif_2", "str"),
             ("ENTITY_POWER_NET", "", "str"),
             ("ENTITY_POWER_IMPORT", "sensor.electricity_meter_power_consumption", "str"),
             ("ENTITY_POWER_EXPORT", "sensor.electricity_meter_power_production", "str"),
             ("ENTITY_GAS", "sensor.gas_meter_gas_consumption", "str"),
             ("INTERVAL_MIN", "5", "num"), ("READ_ON_START", "false", "bool"),
             ("MAX_SILENCE_MIN", "15", "num"), ("SITE_ID", "", "str"), ("METER_ID", "mtr01", "str")],
        comment=setup_comment("site ID and meter ID; then wire an HA 'events: state' node in"),
        description="Takes P1 meter entities from Home Assistant (needs the Home Assistant nodes in Node-RED)."),
    "p1-serial-to-mqtt-kinheimv0": dict(
        title="P1 USB cable (or network dongle)", reader_key="p1-telegram", reader_nodes=p1_reader,
        reader_sf=READER_P1, reader_name="P1 meter", prefix="b2e0d00000000",
        fields=["siteId", "meterId"], extras=p1_extras, serial=True,
        env=[("ADAPTER_ID", "p1-1", "str"), ("INTERVAL_MIN", "5", "num"), ("TOLERANCE_S", "5", "num"),
             ("SITE_ID", "", "str"), ("METER_ID", "mtr01", "str")],
        comment=setup_comment("site ID and meter ID (serial port: double-click 'P1 USB cable')"),
        description="Reads the meter directly through a P1 USB cable on /dev/ttyUSB0 (needs node-red-node-serialport)."),
}


def generic_tab(adapter, b, writers):
    tab = b["prefix"] + "001"
    nodes = adapter_tab(
        tab, adapter,
        (f"{b['description']}\n\n**Setup:** deploy, then open http://<node-red>:1880/energy-adapters "
         "and fill in the MQTT broker, site ID and meter ID" + (" and the device address" if "deviceUrl" in b["fields"] else "")
         + ". Nothing is sent until the site ID is set.\n\n"
         f"Docs: nodered/adapters/{adapter}/README.md in the energy-adapters repository."),
        b["comment"], b["reader_sf"], b["reader_name"], b["env"], b["prefix"], writers=writers)
    if b.get("extras"):
        nodes = b["extras"](nodes, tab, b["prefix"])
    return nodes


for adapter, b in BUNDLES.items():
    nodes = (b["reader_nodes"] + writer_v0
             + generic_tab(adapter, b, writers=(("kinheimv0", False),))
             + settings_tab + generic_broker_nodes + (serial_nodes if b.get("serial") else []))
    write_json(DIST / f"{adapter}.json", check(nodes, adapter))

# ---------------------------------------------------------------- 3. composer page
# Everything the page needs is embedded, so it also works as a downloaded file.
composer_data = {
    "readers": {
        adapter: {
            "title": b["title"], "description": b["description"], "fields": b["fields"],
            "subflow": b["reader_nodes"], "serial": bool(b.get("serial")),
            "tab": generic_tab(adapter, b, writers=(("kinheimv0", False), ("json", False))),
            "readerInstance": b["prefix"] + "010",
            "writerInstances": {"kinheimv0": b["prefix"] + "020", "json": b["prefix"] + "030"},
        } for adapter, b in BUNDLES.items()},
    "writers": {
        "kinheimv0": {"title": "ECO-Kinheim production (topic energy)", "subflow": writer_v0, "default": True},
        "json": {"title": "MeterReading JSON (topic energy-v1/…)", "subflow": writer_json, "default": False},
    },
    "settings": settings_tab,
    "broker": generic_broker_nodes,
    "serial": serial_nodes,
}
template = (HERE / "composer" / "composer.html").read_text(encoding="utf-8")
html = template.replace("/*__DATA__*/null", json.dumps(composer_data, ensure_ascii=False).replace("</", "<\\/"))
(DIST / "composer.html").write_text(html, encoding="utf-8")
print(f"wrote {(DIST / 'composer.html').relative_to(HERE.parent)}")
