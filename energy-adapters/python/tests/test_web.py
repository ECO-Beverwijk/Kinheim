# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Fred de Borst and contributors
# See NOTICE.md for additional terms.
"""The settings page, against a real server on a free local port."""

import base64
import re
import urllib.error
import urllib.parse
import urllib.request

import pytest

from energy_adapters.discovery import FoundDevice
from energy_adapters.settings import SettingsStore
from energy_adapters.web import SettingsWebServer, Status

AUTH = "Basic " + base64.b64encode(b"admin:pw").decode()


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


@pytest.fixture
def page(tmp_path):
    store = SettingsStore(tmp_path / "settings.json")
    found = [FoundDevice("p1meter-0A1B2C", "192.0.2.2", "HWE-P1", "5c2f", True)]
    server = SettingsWebServer(store, Status(), lambda: {"adapter": "p1-serial-to-mqtt-kinheimv0"},
                               "admin", "pw", "127.0.0.1", 0, discover=lambda: found)
    server.start()
    opener = urllib.request.build_opener(NoRedirect)

    def call(method="GET", form=None, auth=AUTH):
        data = urllib.parse.urlencode(form).encode() if form is not None else None
        req = urllib.request.Request(f"http://127.0.0.1:{server.port}/", data=data, method=method)
        if auth:
            req.add_header("Authorization", auth)
        try:
            with opener.open(req) as r:
                return r.status, r.read().decode()
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode()

    def token():
        return re.search(r'name="token" value="([^"]+)"', call()[1]).group(1)

    yield call, token, store
    server.stop()


def test_login_required(page):
    call, _, _ = page
    assert call(auth=None)[0] == 401
    assert call(auth="Basic " + base64.b64encode(b"admin:wrong").decode())[0] == 401
    assert call()[0] == 200


def test_save_and_password_never_shown(page):
    call, token, store = page
    code, _ = call("POST", {"token": token(), "source_type": "p1-usb", "site_id": "site0042",
                            "mqtt_host": "b.example", "mqtt_password": "TopSecret", "mqtt_tls": "1"})
    assert code == 303
    assert store.get()["site"]["site_id"] == "site0042"
    html = call()[1]
    assert "TopSecret" not in html and "saved - leave empty to keep" in html


def test_form_without_token_is_refused(page):
    call, _, store = page
    assert call("POST", {"site_id": "x"})[0] == 403
    assert store.version == 0


def test_search_shows_meters_without_saving_and_use_saves(page):
    call, token, store = page
    code, html = call("POST", {"token": token(), "action": "discover", "site_id": "typed"})
    assert code == 200 and "192.0.2.2" in html and 'value="typed"' in html
    assert store.version == 0                                     # nothing saved by searching
    code, _ = call("POST", {"token": token(), "use_address": "192.0.2.2", "site_id": "typed"})
    assert code == 303
    saved = store.get()
    assert saved["source"] == {"type": "homewizard-http", "address": "192.0.2.2"}
    assert saved["site"]["site_id"] == "typed"


def test_values_are_escaped(page):
    call, token, _store = page
    call("POST", {"token": token(), "mqtt_username": '"><script>alert(1)</script>'})
    assert "<script>alert(1)" not in call()[1]
