// SPDX-License-Identifier: AGPL-3.0-only
// SPDX-FileCopyrightText: 2026 Fred de Borst and contributors
// See NOTICE.md for additional terms.
// ============================================================
// youless-http-reader · Step 3: parse, normalise, validate
// ------------------------------------------------------------
// ALL knowledge about the YouLess lives here. After this node only
// the MeterReading contract exists; a writer never needs to know
// anything about the YouLess.
//
// What the YouLess returns on /e (relevant fields):
//   p1  = import meter reading, tariff 1 = low/off-peak   [kWh]
//   p2  = import meter reading, tariff 2 = normal/peak    [kWh]
//   n1  = export meter reading, tariff 1 = low/off-peak   [kWh]
//   n2  = export meter reading, tariff 2 = normal/peak    [kWh]
//   pwr = current net power [W]; negative when exporting
//   gas = gas meter reading [m³] (only if a gas meter is connected)
//
// Differences from the original flow:
//   - One message from start to end: no flow variables and no fixed
//     5-second wait. Meter readings and timestamp can never come from
//     different requests.
//   - If a meter reading is missing, NOTHING is sent (the original
//     flow silently sent 0).
//   - The timestamp is the moment of reading, not the moment the
//     clock fired.
// ============================================================

// ---------- Helpers ----------

// Time for the status text, e.g. "11:35".
function clock() {
    return new Date().toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit', timeZone: 'Europe/Amsterdam' });
}

// Convert a value to a number. Returns undefined if that fails, so
// empty values, null or text never silently become 0.
function toNumber(value) {
    if (typeof value === 'number') return Number.isFinite(value) ? value : undefined;
    if (typeof value === 'string' && value.trim() !== '') {
        const n = Number(value.trim());
        return Number.isFinite(n) ? n : undefined;
    }
    return undefined;
}

// Round to 3 decimals (1 Wh), like the original flow.
function round3(value) {
    return Math.round(value * 1000) / 1000;
}

// Report a problem: red status in the editor + warning in the log.
function fail(text) {
    node.status({ fill: 'red', shape: 'ring', text: text + ' · ' + clock() });
    node.warn(text);
    return null;
}

// ---------- 1. Check the YouLess response ----------

if (msg.statusCode !== 200) {
    // On a network error the http request node puts the error code in
    // statusCode and the error text in payload. The next scheduled
    // reading simply tries again.
    return fail('YouLess not reachable (' + (msg.statusCode || 'no connection') + ')');
}

let data;
try {
    const raw = typeof msg.payload === 'string' ? JSON.parse(msg.payload) : msg.payload;
    // The YouLess returns a list with one object: [ { ... } ]
    data = Array.isArray(raw) ? raw[0] : raw;
} catch (err) {
    return fail('YouLess response is not valid JSON');
}

if (!data || typeof data !== 'object') {
    return fail('YouLess response contains no readings');
}

// ---------- 2. Read and check the meter readings ----------

const p1 = toNumber(data.p1);
const p2 = toNumber(data.p2);
const n1 = toNumber(data.n1);
const n2 = toNumber(data.n2);

const invalid = [['p1', p1], ['p2', p2], ['n1', n1], ['n2', n2]]
    .filter(([, value]) => value === undefined || value < 0)
    .map(([name]) => name);

if (invalid.length > 0) {
    return fail('Invalid meter reading: ' + invalid.join(', '));
}

// ---------- 3. Settings for this metering point ----------

// From the settings page, else the subflow settings (shared/settings.js).
registerAdapter('youless-http-reader', ['deviceUrl', 'siteId', 'meterId']);
const siteId = adapterSetting('siteId', 'SITE_ID');
const meterId = adapterSetting('meterId', 'METER_ID');

if (!siteId || !meterId) {
    return fail('SITE_ID or METER_ID not set');
}

// ---------- 4. Map to the MeterReading contract ----------

const reading = {
    schemaVersion: 1,
    siteId: siteId,
    meterId: meterId,
    source: 'youless-http',
    // ISO 8601 in UTC ("Z"). The writer converts it to whatever
    // format the target needs.
    timestamp: new Date().toISOString(),

    // Total meter readings (contract: always cumulative, never a delta).
    energyImportKWh: round3(p1 + p2),
    energyExportKWh: round3(n1 + n2),

    // Meter readings per tariff. T1 = low/off-peak, T2 = normal/peak (DSMR).
    energyImportT1KWh: round3(p1),
    energyImportT2KWh: round3(p2),
    energyExportT1KWh: round3(n1),
    energyExportT2KWh: round3(n2)
};

// Current power: the YouLess gives one signed net value.
// The contract has no negative power, so split into import and export.
const pwr = toNumber(data.pwr);
if (pwr !== undefined) {
    reading.powerImportW = Math.max(pwr, 0);
    reading.powerExportW = Math.max(-pwr, 0);
}

// Gas does not fit MeterReading (yet), so it goes into "extra".
const gas = toNumber(data.gas);
if (gas !== undefined) {
    reading.extra = { gasM3: round3(gas) };
}

// ---------- 5. Check: meter readings must not decrease ----------
// A decrease points to a meter replacement or a dongle fault. The
// message is still sent (otherwise it would stay blocked forever
// after a meter replacement), but the problem is reported clearly.
const lastImport = context.get('lastImport');
const lastExport = context.get('lastExport');
if (lastImport !== undefined && reading.energyImportKWh < lastImport) {
    node.warn('Import meter reading decreased: ' + lastImport + ' -> ' + reading.energyImportKWh + ' kWh');
}
if (lastExport !== undefined && reading.energyExportKWh < lastExport) {
    node.warn('Export meter reading decreased: ' + lastExport + ' -> ' + reading.energyExportKWh + ' kWh');
}
context.set('lastImport', reading.energyImportKWh);
context.set('lastExport', reading.energyExportKWh);

// ---------- 6. Output ----------

node.status({ fill: 'green', shape: 'dot', text: reading.energyImportKWh + ' kWh in · ' + clock() });

// New message, so no HTTP data (headers, url) leaks to the writer.
// Only the contract is passed on.
return { payload: reading };
