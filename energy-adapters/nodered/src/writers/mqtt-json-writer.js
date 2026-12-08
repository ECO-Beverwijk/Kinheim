// SPDX-License-Identifier: AGPL-3.0-only
// SPDX-FileCopyrightText: 2026 Fred de Borst and contributors
// See NOTICE.md for additional terms.
// ============================================================
// mqtt-json-writer · Publish MeterReading unchanged over MQTT
// ------------------------------------------------------------
// The standard writer from the guidelines: the internal contract is
// also the external message. Nothing is translated, only checked.
//
// Topic: <TOPIC_PREFIX>/<siteId>/<meterId>/meterreading
// for example: energy-v1/demo0001/mtr01/meterreading
//
// In the adapters this writer is DISABLED by default. Enable it once
// consumers are ready for the new format (see README, "Migrating").
// ============================================================

const HIGHEST_SCHEMA_VERSION = 1;

const r = msg.payload;

function reject(text) {
    node.status({ fill: 'red', shape: 'ring', text: text });
    node.warn(text);
    return null;
}

// ---------- 1. Check the contract ----------

if (!r || typeof r !== 'object') {
    return reject('No MeterReading received');
}
if (!Number.isInteger(r.schemaVersion) || r.schemaVersion > HIGHEST_SCHEMA_VERSION) {
    return reject('Unknown schemaVersion: ' + r.schemaVersion);
}
if (!r.meterId || !Number.isFinite(Date.parse(r.timestamp))) {
    return reject('meterId or timestamp missing or invalid');
}

// ---------- 2. Topic and MQTT settings ----------

const prefix = String(env.get('TOPIC_PREFIX') || 'energy-v1').replace(/\/+$/, '');
const sitePart = r.siteId ? '/' + r.siteId : '';

msg.topic = prefix + sitePart + '/' + r.meterId + '/meterreading';
msg.qos = Number(env.get('MQTT_QOS'));
msg.retain = false;

// The MeterReading is passed on unchanged; the mqtt out node turns it into JSON.
msg.payload = r;

// ---------- 3. Jitter ----------
const minMs = Number(env.get('JITTER_MIN_S')) * 1000;
const maxMs = Number(env.get('JITTER_MAX_S')) * 1000;
msg.delay = Math.round(minMs + Math.random() * Math.max(maxMs - minMs, 0));

node.status({ fill: 'green', shape: 'dot', text: msg.topic });
return msg;
