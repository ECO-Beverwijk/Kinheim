# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Fred de Borst and contributors
# See NOTICE.md for additional terms.
"""Settings web page for the Python adapter: http://<pi>:8080

Python standard library only (http.server), so it runs on a Raspberry
Pi Zero W without extra packages.

- Login with HTTP Basic authentication (user and password from the config
  and an environment variable). Without a password the page does not start.
- The MQTT password is write-only: never sent back to the browser.
- A form token protects against other web sites submitting the form with
  the browser's saved login (CSRF).
- Saving restarts the adapter inside the program with the new settings.
- "Find on the network" searches for HomeWizard P1 meters (mDNS) and lets
  the user pick one.
"""

from __future__ import annotations

import base64
import hmac
import html
import logging
import secrets
import threading
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs

from energy_adapters.discovery import DiscoveryUnavailable, FoundDevice
from energy_adapters.settings import WRITER_TYPES, SettingsStore, apply_form

log = logging.getLogger(__name__)

WRITER_LABELS = {
    "mqtt-kinheimv0": "ECO-Kinheim production (topic energy)",
    "mqtt-json": "MeterReading JSON (topic energy-v1/…)",
}


class Status:
    """What the page shows under "Status". Updated by the runner."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.values: dict[str, str] = {"state": "starting"}

    def set(self, **values: str) -> None:
        with self.lock:
            self.values.update(values)

    def get(self) -> dict[str, str]:
        with self.lock:
            return dict(self.values)


def _e(value: Any) -> str:
    return html.escape("" if value is None else str(value), quote=True)


SOURCE_GROUPS = [  # (heading, [(source type, label, explanation)])
    ("1 · HTTP dongle on the network", [
        ("homewizard-http", "HomeWizard Wi-Fi P1 meter", "address below, or leave empty to find it automatically"),
        ("youless-http", "YouLess LS120", "fill in its address below"),
    ]),
    ("2 · P1 USB cable", [
        ("p1-usb", "USB cable from the meter's P1 port to this Pi", "usually /dev/ttyUSB0"),
    ]),
    ("3 · Serial cable on the Pi's GPIO pins", [
        ("p1-gpio", "P1 data via an inverter to GPIO15 / RXD (pin 10)", "/dev/serial0; enable the UART first, see the README"),
    ]),
]
DEFAULT_SOURCE = {"p1-serial-to-mqtt-kinheimv0": "p1-usb", "homewizard-http-to-mqtt-kinheimv0": "homewizard-http",
                  "youless-http-to-mqtt-kinheimv0": "youless-http"}


def render_found(found: list[FoundDevice] | None, note: str) -> str:
    """Result of "Find on the network": one button per meter found."""
    if found is None and not note:
        return ""
    if not found:
        return f'<p class="note">{_e(note or "No HomeWizard P1 meter found. Is the local API switched on in the HomeWizard app, and is it on the same network?")}</p>'
    rows = "".join(
        f'<div class="found"><span><b>{_e(d.address)}</b> · {_e(d.name)}{"" if d.api_enabled else " · local API OFF"}</span>'
        f'<button type="submit" name="use_address" value="{_e(d.address)}">Use this one and save</button></div>'
        for d in found)
    return f'<p class="note">Found on the network:</p>{rows}'


def render_page(web: dict[str, Any], defaults: dict[str, Any], status: dict[str, str], token: str,
                message: str = "", error: str = "", found: list[FoundDevice] | None = None,
                found_note: str = "", ports: list[tuple[str, str]] | None = None) -> str:
    """The settings page. Empty fields show the config-file value as a grey hint."""
    m, s, ser, src = web["mqtt"], web["site"], web["serial"], web["source"]
    source = src["type"] or DEFAULT_SOURCE.get(defaults.get("adapter", ""), "")
    daddr = (defaults.get("reader", {}).get("http") or {}).get("address", "")
    sources = "".join(
        f'<p class="group">{_e(heading)}</p>' + "".join(
            f'<div class="row"><input type="radio" name="source_type" value="{k}" id="s_{k}"{" checked" if source == k else ""}>'
            f'<label for="s_{k}"><b>{_e(t)}</b> · <span class="note">{_e(d)}</span></label></div>' for k, t, d in options)
        for heading, options in SOURCE_GROUPS)
    port_list = ", ".join(f"{p} ({d})" for p, d in (ports or [])) or "none found"
    dm = defaults.get("mqtt", {})
    ds = defaults.get("site", {})
    dser = defaults.get("reader", {}).get("serial", {})
    dwriters = {w.get("type"): w.get("enabled", False) for w in defaults.get("writers", [])}

    def field(name: str, label: str, value: Any, hint: Any = "", kind: str = "text") -> str:
        return (f'<label>{_e(label)}<input name="{name}" type="{kind}" value="{_e(value)}" '
                f'placeholder="{_e(hint)}" autocomplete="off"></label>')

    writers = "".join(
        f'<div class="row"><input type="checkbox" name="writer_{w}" value="1" id="w_{w}"'
        f'{" checked" if web["writers"].get(w, dwriters.get(w, False)) else ""}>'
        f'<label for="w_{w}">{_e(WRITER_LABELS[w])}</label></div>' for w in WRITER_TYPES)
    status_rows = "".join(f"<tr><th>{_e(k)}</th><td>{_e(v)}</td></tr>" for k, v in status.items())
    baud = ser.get("baudrate") or ""

    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Energy adapter · settings</title>
<style>
 body{{font-family:system-ui,sans-serif;max-width:560px;margin:24px auto;padding:0 16px;color:#222}}
 h1{{font-size:1.4em}} fieldset{{border:1px solid #ccc;border-radius:8px;margin:16px 0;padding:8px 16px 16px}}
 legend{{font-weight:600;padding:0 6px}} label{{display:block;margin-top:12px;font-size:.9em}}
 input[type=text],input[type=password],select{{display:block;width:100%;box-sizing:border-box;padding:8px;margin-top:4px;border:1px solid #bbb;border-radius:6px;font-size:1em}}
 .row{{display:flex;gap:8px;align-items:center;margin-top:10px}} .row label{{margin:0}}
 .group{{margin:14px 0 0;font-weight:600;font-size:.9em}}
 .found{{display:flex;justify-content:space-between;align-items:center;gap:8px;border:1px solid #ddd;border-radius:6px;padding:6px 10px;margin-top:6px}}
 .found button,button.small{{margin:0;padding:6px 12px;font-size:.9em}} button.secondary{{background:#eef2f7;color:#2b6cb0}}
 .note{{color:#666;font-size:.85em}} .ok{{background:#e6f4ea;padding:8px 12px;border-radius:6px}}
 .err{{background:#fce8e6;padding:8px 12px;border-radius:6px}}
 table{{width:100%;font-size:.9em;border-collapse:collapse}} th{{text-align:left;color:#666;font-weight:400;padding:4px 8px 4px 0;width:40%}} td{{padding:4px 0}}
 button{{margin-top:16px;padding:10px 20px;font-size:1em;border:0;border-radius:6px;background:#2b6cb0;color:#fff;cursor:pointer}}
</style></head><body>
<h1>Energy adapter · settings</h1>
{f'<p class="ok">{_e(message)}</p>' if message else ''}{f'<p class="err">Not saved: {_e(error)}</p>' if error else ''}
<fieldset><legend>Status</legend><table>{status_rows}</table></fieldset>
<form method="post" action="/" id="settings">
<input type="hidden" name="token" value="{_e(token)}">
<fieldset><legend>Meter connection</legend>{sources}
<p class="note">USB or GPIO cable: see "Serial port" below. HomeWizard: fill in its address, or leave it empty to find it automatically. YouLess: fill in its address.</p>
{field("address", "Dongle address (IP or host name) · HTTP dongle only", src["address"], daddr or "HomeWizard: empty = find automatically")}
<div class="row"><button type="submit" name="action" value="discover" class="small secondary">Find HomeWizard on the network</button></div>
{render_found(found, found_note)}
</fieldset>
<fieldset><legend>MQTT broker</legend>
{field("mqtt_host", "Host", m["host"], dm.get("host", "broker.example.com"))}
{field("mqtt_port", "Port", m["port"] or "", dm.get("port", 8883))}
<div class="row"><input type="checkbox" name="mqtt_tls" value="1" id="tls"{" checked" if m["tls"] else ""}><label for="tls">TLS (encrypted)</label></div>
{field("mqtt_username", "Username", m["username"], dm.get("username", ""))}
{field("mqtt_password", "Password", "", "saved - leave empty to keep" if m["password"] else "not set on this page", "password")}
<div class="row"><input type="checkbox" name="mqtt_password_clear" value="1" id="pwc"><label for="pwc">Remove the saved password</label></div>
{field("mqtt_client_id", "Client ID (unique)", m["client_id"], dm.get("client_id", ""))}
</fieldset>
<fieldset><legend>Metering point</legend>
{field("site_id", "Site ID", s["site_id"], ds.get("site_id", "demo0001"))}
{field("meter_id", "Meter ID", s["meter_id"], ds.get("meter_id", "mtr01"))}
</fieldset>
<fieldset><legend>Serial port · USB or GPIO cable only</legend>
{field("serial_port", "Serial port (empty = /dev/ttyUSB0 for USB, /dev/serial0 for GPIO)", ser["port"], dser.get("port", ""))}
<p class="note">Found on this Pi: {_e(port_list)}. A P1 network dongle: socket://host:port.</p>
<label>Baud rate<select name="serial_baudrate">
<option value=""{" selected" if not baud else ""}>from the config file ({_e(dser.get("baudrate", 115200))})</option>
<option value="115200"{" selected" if baud == 115200 else ""}>115200 · DSMR 4 and 5</option>
<option value="9600"{" selected" if baud == 9600 else ""}>9600 · DSMR 2.2 and 3.0</option></select></label>
</fieldset>
<fieldset><legend>Publish to</legend>{writers}</fieldset>
<p class="note">Empty fields use the config file (shown grey). Saving restarts the adapter with the new settings.</p>
<button type="submit">Save</button>
</form></body></html>"""


class SettingsWebServer:
    def __init__(self, store: SettingsStore, status: Status, defaults: Callable[[], dict[str, Any]],
                 username: str, password: str, bind: str = "0.0.0.0", port: int = 8080,
                 discover: Callable[[], list[FoundDevice]] | None = None,
                 ports: Callable[[], list[tuple[str, str]]] = list) -> None:
        self.store = store
        self.status = status
        self.defaults = defaults
        self.discover = discover
        self.ports = ports
        self.username = username
        self.password = password
        self.token = secrets.token_urlsafe(24)  # new per start; the page always carries the current one
        self.server = ThreadingHTTPServer((bind, port), self._handler())
        self.thread = threading.Thread(target=self.server.serve_forever, name="settings-web", daemon=True)

    @property
    def port(self) -> int:
        return self.server.server_address[1]

    def start(self) -> None:
        self.thread.start()
        log.info("Settings page on http://%s:%d/", self.server.server_address[0], self.port)

    def stop(self) -> None:
        self.server.shutdown()
        self.server.server_close()

    def _authorised(self, header: str | None) -> bool:
        if not header or not header.startswith("Basic "):
            return False
        try:
            user, _, pw = base64.b64decode(header[6:]).decode("utf-8").partition(":")
        except (ValueError, UnicodeDecodeError):
            return False
        return hmac.compare_digest(user, self.username) & hmac.compare_digest(pw, self.password)

    def _handler(self):
        web = self

        class Handler(BaseHTTPRequestHandler):
            server_version = "energy-adapter"

            def log_message(self, fmt, *args):  # quiet: no request lines in the service log
                log.debug("web: " + fmt, *args)

            def _send(self, code: int, body: str = "", headers: dict[str, str] | None = None) -> None:
                data = body.encode("utf-8")
                self.send_response(code)
                for k, v in {"Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store",
                             "X-Frame-Options": "DENY", "Content-Length": str(len(data)), **(headers or {})}.items():
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(data)

            def _check_login(self) -> bool:
                if web._authorised(self.headers.get("Authorization")):
                    return True
                self._send(401, "Login required", {"WWW-Authenticate": 'Basic realm="energy-adapter", charset="UTF-8"'})
                return False

            def _page(self, message: str = "", error: str = "", code: int = 200, values: dict | None = None,
                      found: list[FoundDevice] | None = None, found_note: str = "") -> None:
                self._send(code, render_page(values or web.store.get(), web.defaults(), web.status.get(), web.token,
                                             message, error, found, found_note, web.ports()))

            def do_GET(self):
                if not self._check_login():
                    return
                if self.path.split("?")[0] != "/":
                    self._send(404, "Not found")
                    return
                self._page(message="Saved. The adapter restarts with the new settings." if self.path.endswith("?saved=1") else "")

            def do_POST(self):
                if not self._check_login():
                    return
                length = int(self.headers.get("Content-Length") or 0)
                if length > 10_000:
                    self._send(413, "Too large")
                    return
                form = {k: v[0] for k, v in parse_qs(self.rfile.read(length).decode("utf-8"), keep_blank_values=True).items()}
                if not hmac.compare_digest(form.get("token", ""), web.token):
                    self._page(error="the page was out of date; please try again", code=403)
                    return
                if form.get("use_address"):  # "Use this one" after a search
                    form["address"] = form["use_address"]
                    form["source_type"] = "homewizard-http"
                new, error = apply_form(web.store.get(), form)
                if form.get("action") == "discover" and not error:
                    # Search, then show the page with the values as typed (not saved yet).
                    if web.discover is None:
                        self._page(values=new, found=[], found_note="Searching is not available here.")
                        return
                    try:
                        found = web.discover()
                    except DiscoveryUnavailable as err:
                        self._page(values=new, found=[], found_note=f"Searching needs an extra package: {err}")
                        return
                    self._page(values=new, found=found, message="Not saved yet: pick a meter, or press Save.")
                    return
                if error:
                    log.warning("Settings not saved: %s", error)
                    self._page(error=error, code=400)
                    return
                web.store.save(new)
                log.info("Settings saved from the web page")
                self._send(303, "", {"Location": "/?saved=1"})

        return Handler
