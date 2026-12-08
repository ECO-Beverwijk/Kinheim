// SPDX-License-Identifier: AGPL-3.0-only
// SPDX-FileCopyrightText: 2026 Fred de Borst and contributors
// See NOTICE.md for additional terms.
// ============================================================
// Settings page · POST /energy-adapters
// ------------------------------------------------------------
// Checks and saves the form, then:
//   output 1: redirect back to the page ("Saved" or an error)
//   output 2: MQTT control message to reconnect the broker with the
//             new settings (only when the broker settings changed)
//
// Rules:
//   - An empty password field keeps the saved password.
//   - An empty adapter field means: use the subflow setting.
//   - Nothing is saved when a value is invalid.
// ============================================================

const form = msg.payload || {};
const all = global.get('energyAdapters') || {};
const oldBroker = all.broker || {};
const registry = all.registry || {};

function text(name) {
    return String(form[name] === undefined ? '' : form[name]).trim();
}

function redirect(query) {
    return [{ statusCode: 303, headers: { Location: 'energy-adapters?' + query, 'Cache-Control': 'no-store' }, payload: '', req: msg.req, res: msg.res }, null];
}

function reject(reason) {
    node.warn('Settings not saved: ' + reason);
    return redirect('error=' + encodeURIComponent(reason));
}

// ---------- Broker ----------
const broker = {
    host: text('broker_host'),
    port: text('broker_port') === '' ? '' : Number(text('broker_port')),
    tls: form.broker_tls === '1',
    username: text('broker_username'),
    clientid: text('broker_clientid'),
    password: oldBroker.password || ''
};
if (form.broker_password_clear === '1') broker.password = '';
if (text('broker_password') !== '') broker.password = String(form.broker_password);   // not trimmed: spaces can be part of a password

if (broker.host && !/^[A-Za-z0-9.-]+$/.test(broker.host)) return reject('broker host may only contain letters, digits, dots and hyphens');
if (broker.port !== '' && !(Number.isInteger(broker.port) && broker.port > 0 && broker.port < 65536)) return reject('broker port must be 1-65535');

// ---------- Adapters ----------
const ID_PATTERN = /^[A-Za-z0-9_-]{1,32}$/;
const adapters = {};
for (const id of Object.keys(registry)) {
    const values = {};
    for (const f of registry[id].fields || []) {
        const v = text(`${id}__${f}`);
        if (v === '') continue;   // empty: use the subflow setting
        if (f === 'deviceUrl' && !/^https?:\/\/[^\s"'<>]+$/.test(v)) return reject(`${id}: device address must start with http:// or https://`);
        if ((f === 'siteId' || f === 'meterId') && !ID_PATTERN.test(v)) return reject(`${id}: ${f} may only contain letters, digits, - and _ (max 32)`);
        values[f] = v;
    }
    adapters[id] = values;
}

// ---------- Save ----------
all.broker = broker;
all.adapters = adapters;
global.set('energyAdapters', all);

// ---------- Reconnect the broker if its settings changed ----------
const keys = ['host', 'port', 'tls', 'username', 'password', 'clientid'];
const changed = keys.some(k => String(oldBroker[k] === undefined ? '' : oldBroker[k]) !== String(broker[k]));
let control = null;
if (changed && broker.host) {
    control = { action: 'connect', broker: { broker: broker.host, force: true } };
    if (broker.port !== '') control.broker.port = broker.port;
    control.broker.usetls = broker.tls;
    if (broker.username) control.broker.username = broker.username;
    if (broker.password) control.broker.password = broker.password;
    if (broker.clientid) control.broker.clientid = broker.clientid;
}

node.status({ fill: 'green', shape: 'dot', text: 'saved ' + new Date().toLocaleTimeString('en-GB', { timeZone: 'Europe/Amsterdam' }) });
const [response] = redirect('saved=1');
return [response, control];
