// SPDX-License-Identifier: AGPL-3.0-only
// SPDX-FileCopyrightText: 2026 Fred de Borst and contributors
// See NOTICE.md for additional terms.
// ============================================================
// mqtt-kinheimv0-writer · Translate to the production format
// ------------------------------------------------------------
// Turns a MeterReading into exactly the message the original flows
// sent, so everything listening on topic "energy" keeps working:
//
//   {
//     "site_id":      "demo0001",
//     "meter_id":     "mtr01",
//     "imp_low_kwh":  1234.567,
//     "imp_high_kwh": 2345.678,
//     "exp_low_kwh":  345.678,
//     "exp_high_kwh": 456.789,
//     "timestamp":    "1765189500000000000"   (nanoseconds, as a string)
//   }
//
// This writer knows ONLY the MeterReading contract. There is no
// knowledge of YouLess, HomeWizard or P1 here; every reader that
// delivers the contract with tariff fields works with this writer.
// ============================================================

const HIGHEST_SCHEMA_VERSION = 1;

const r = msg.payload;

// Report a problem and send nothing.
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
if (!r.siteId || !r.meterId) {
    return reject('siteId or meterId missing');
}

const ms = Date.parse(r.timestamp);
if (!Number.isFinite(ms)) {
    return reject('Invalid timestamp: ' + r.timestamp);
}

// This format needs the readings per tariff. A reader that only
// delivers totals cannot be used with this writer.
const tariffFields = ['energyImportT1KWh', 'energyImportT2KWh', 'energyExportT1KWh', 'energyExportT2KWh'];
const missing = tariffFields.filter(f => typeof r[f] !== 'number');
if (missing.length > 0) {
    return reject('Tariff fields missing: ' + missing.join(', '));
}

// ---------- 2. Translate to the production format ----------

// Time in nanoseconds as a 19-digit string. BigInt is needed because
// a number this large does not fit exactly in a normal JavaScript number.
const timestampNs = (BigInt(ms) * 1000000n).toString();

msg.payload = {
    site_id:      r.siteId,
    meter_id:     r.meterId,
    imp_low_kwh:  r.energyImportT1KWh,
    imp_high_kwh: r.energyImportT2KWh,
    exp_low_kwh:  r.energyExportT1KWh,
    exp_high_kwh: r.energyExportT2KWh,
    timestamp:    timestampNs
};

// ---------- 3. MQTT settings ----------
// The mqtt out node in this subflow has no topic or QoS of its own;
// it uses what is set here.

msg.topic = String(env.get('MQTT_TOPIC') || 'energy');
msg.qos = Number(env.get('MQTT_QOS'));
msg.retain = false; // never retain measurements on the broker

// ---------- 4. Jitter ----------
// All sites read at the same moment. A random wait prevents them
// from all arriving at the broker at once.
const minMs = Number(env.get('JITTER_MIN_S')) * 1000;
const maxMs = Number(env.get('JITTER_MAX_S')) * 1000;
msg.delay = Math.round(minMs + Math.random() * Math.max(maxMs - minMs, 0));

node.status({ fill: 'green', shape: 'dot', text: 'to ' + msg.topic + ' · ' + new Date(ms).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit', timeZone: 'Europe/Amsterdam' }) });
return msg;
