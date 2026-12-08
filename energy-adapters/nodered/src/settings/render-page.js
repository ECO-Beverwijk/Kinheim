// SPDX-License-Identifier: AGPL-3.0-only
// SPDX-FileCopyrightText: 2026 Fred de Borst and contributors
// See NOTICE.md for additional terms.
// ============================================================
// Settings page · GET /energy-adapters
// ------------------------------------------------------------
// Builds a small HTML form with:
//   - the MQTT broker (host, port, TLS, username, password, client ID)
//   - per adapter on this Node-RED: device address (if it has one),
//     site ID and meter ID
//
// Adapters appear here by themselves: every reader registers itself
// (shared/settings.js) when it runs.
//
// The broker password is never sent back to the browser: the field is
// always empty and only shows whether a password is saved.
// ============================================================

const all = global.get('energyAdapters') || {};
const broker = all.broker || {};
const adapters = all.adapters || {};
const registry = all.registry || {};

// Escape text for use in HTML.
function esc(value) {
    return String(value === undefined || value === null ? '' : value)
        .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}

function field(name, label, value, opts) {
    const o = opts || {};
    return `<label>${esc(label)}<input name="${esc(name)}" type="${o.type || 'text'}" value="${esc(value)}"` +
        `${o.placeholder ? ` placeholder="${esc(o.placeholder)}"` : ''}${o.pattern ? ` pattern="${o.pattern}"` : ''}` +
        `${o.required ? ' required' : ''} autocomplete="off"></label>`;
}

const LABELS = { deviceUrl: 'Device address (URL)', siteId: 'Site ID', meterId: 'Meter ID' };
const HINTS = { deviceUrl: 'http://192.0.2.11', siteId: 'demo0001', meterId: 'mtr01' };

const ids = Object.keys(registry).sort();
const adapterSections = ids.length === 0
    ? '<p class="note">No adapters have run yet. Deploy an adapter tab and reload this page in a minute.</p>'
    : ids.map(id => {
        const reg = registry[id];
        const saved = adapters[id] || {};
        const seen = reg.lastSeen ? new Date(reg.lastSeen).toLocaleString('en-GB', { timeZone: 'Europe/Amsterdam' }) : 'never';
        const inputs = (reg.fields || []).map(f => field(`${id}__${f}`, LABELS[f] || f, saved[f],
            { placeholder: (reg.defaults || {})[f] || HINTS[f], pattern: f === 'deviceUrl' ? 'https?://.+' : '' })).join('');
        return `<fieldset><legend>${esc(id)}</legend><p class="note">${esc(reg.reader)} · last active ${esc(seen)}. ` +
            `An empty field uses the subflow setting (shown grey).</p>${inputs}</fieldset>`;
    }).join('');

const saved = msg.req && msg.req.query && msg.req.query.saved === '1';
const error = msg.req && msg.req.query && msg.req.query.error;

msg.payload = `<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Energy adapters · settings</title>
<style>
 body{font-family:system-ui,sans-serif;max-width:560px;margin:24px auto;padding:0 16px;color:#222}
 h1{font-size:1.4em} fieldset{border:1px solid #ccc;border-radius:8px;margin:16px 0;padding:8px 16px 16px}
 legend{font-weight:600;padding:0 6px} label{display:block;margin-top:12px;font-size:.9em}
 input[type=text],input[type=password],input[type=number]{display:block;width:100%;box-sizing:border-box;padding:8px;margin-top:4px;border:1px solid #bbb;border-radius:6px;font-size:1em}
 .row{display:flex;gap:8px;align-items:center;margin-top:12px} .row input{width:auto;margin:0}
 .note{color:#666;font-size:.85em;margin:4px 0} .ok{background:#e6f4ea;padding:8px 12px;border-radius:6px}
 .err{background:#fce8e6;padding:8px 12px;border-radius:6px}
 button{margin-top:16px;padding:10px 20px;font-size:1em;border:0;border-radius:6px;background:#2b6cb0;color:#fff;cursor:pointer}
</style></head><body>
<h1>Energy adapters · settings</h1>
${saved ? '<p class="ok">Saved. The MQTT connection is renewed with the new settings.</p>' : ''}
${error ? `<p class="err">Not saved: ${esc(error)}</p>` : ''}
<form method="post" action="energy-adapters">
<fieldset><legend>MQTT broker</legend>
${field('broker_host', 'Host', broker.host, { placeholder: 'broker.example.com' })}
${field('broker_port', 'Port', broker.port, { type: 'number', placeholder: '8883' })}
<div class="row"><input type="checkbox" name="broker_tls" value="1"${broker.tls === false ? '' : ' checked'}><span>TLS (encrypted, port 8883)</span></div>
${field('broker_username', 'Username', broker.username)}
${field('broker_password', 'Password', '', { type: 'password', placeholder: broker.password ? 'saved - leave empty to keep' : 'not set' })}
<div class="row"><input type="checkbox" name="broker_password_clear" value="1"><span>Remove the saved password</span></div>
${field('broker_clientid', 'Client ID (unique per Node-RED)', broker.clientid, { placeholder: 'kinheim-demo0001' })}
<p class="note">Empty host: the broker node's own settings in the editor are used.</p>
</fieldset>
${adapterSections}
<button type="submit">Save</button>
</form>
<p class="note">Settings are stored in Node-RED's global context. Enable a persistent context store, or they are lost when Node-RED restarts (see the README).</p>
</body></html>`;

msg.headers = { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store' };
msg.statusCode = 200;
return msg;
