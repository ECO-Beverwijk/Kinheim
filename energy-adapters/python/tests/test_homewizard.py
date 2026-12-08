# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Fred de Borst and contributors
# See NOTICE.md for additional terms.
"""The Python HomeWizard reader must give exactly fixtures/meterreading/homewizard/, like Node-RED."""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from energy_adapters.readers import homewizard_http as hw


def test_fixture_mapping(fixture_json):
    data = fixture_json("devices/homewizard/api-v1-data.json")
    got = hw.to_reading(data, "demo0001", "mtr01", 1765190100000).to_dict()
    assert got.pop("timestamp") == "2025-12-08T10:35:00.000Z"
    assert got == fixture_json("meterreading/homewizard/api-v1-data.json")


def test_missing_tariff_gives_nothing(fixture_json):
    data = fixture_json("devices/homewizard/api-v1-data.json")
    data["total_power_export_t2_kwh"] = ""
    assert hw.to_reading(data, "s", "m", 0) is None


def test_totals_from_tariffs_when_meter_has_none(fixture_json):
    data = fixture_json("devices/homewizard/api-v1-data.json")
    del data["total_power_import_kwh"]
    assert hw.to_reading(data, "s", "m", 0).energy_import_kwh == 5801.567


class FakeClock:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t

    def sleep(self, s):
        self.t += s


def test_polls_on_start_and_on_boundaries(fixture_json):
    clock = FakeClock(1765190000.0)          # 10:33:20 UTC
    calls = []

    def get(host):
        calls.append((host, clock()))
        return fixture_json("devices/homewizard/api-v1-data.json")

    stop = {"n": 0}
    gen = hw.homewizard_readings("s", "m", lambda: "192.0.2.2", 5, should_stop=lambda: len(calls) >= 3,
                                 clock=clock, sleep=clock.sleep, get=get)
    readings = list(gen)
    assert len(readings) == 3
    assert calls[0][1] == 1765190000.0                       # right after start
    assert calls[1][1] >= 1765190100.0 and calls[1][1] < 1765190101   # 10:35:00
    assert calls[2][1] >= 1765190400.0 and calls[2][1] < 1765190401   # 10:40:00
    assert stop["n"] == 0


def test_unreachable_calls_back_and_sends_nothing():
    clock = FakeClock(1765190000.0)
    events = []

    def get(host):
        raise OSError("timed out")

    gen = hw.homewizard_readings("s", "m", lambda: "192.0.2.2", 5, should_stop=lambda: len(events) >= 2,
                                 on_unreachable=lambda: events.append(clock()), clock=clock, sleep=clock.sleep, get=get)
    assert list(gen) == []
    assert len(events) == 2


def test_fetch_from_a_real_http_server(fixture_text, fixture_json):
    body = fixture_text("devices/homewizard/api-v1-data.json").encode()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            assert self.path == "/api/v1/data"
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        data = hw.fetch(f"127.0.0.1:{server.server_address[1]}")
        assert data == json.loads(body)
    finally:
        server.shutdown()


def test_youless_fixture_mapping(fixture_json):
    from energy_adapters.readers import youless_http as yl
    got = yl.to_reading(fixture_json("devices/youless/e.json"), "demo0001", "mtr01", 1765190100000).to_dict()
    assert got.pop("timestamp") == "2025-12-08T10:35:00.000Z"
    assert got == fixture_json("meterreading/youless/e.json")


def test_youless_missing_value_gives_nothing():
    from energy_adapters.readers import youless_http as yl
    assert yl.to_reading([{"p1": 1, "p2": 2, "n1": 3, "n2": ""}], "s", "m", 0) is None
