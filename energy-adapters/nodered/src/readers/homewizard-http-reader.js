// SPDX-License-Identifier: AGPL-3.0-only
// SPDX-FileCopyrightText: 2026 Fred de Borst and contributors
// See NOTICE.md for additional terms.
// ============================================================
// homewizard-http-reader · Step 3: parse, normalise, validate
// ------------------------------------------------------------
// ALL knowledge about the HomeWizard P1 meter lives here. After this
// node only the MeterReading contract exists.
//
// What the HomeWizard local API v1 returns on /api/v1/data
// (relevant fields; which ones appear depends on the smart meter):
//   total_power_import_t1_kwh  import, tariff 1 = low/off-peak  [kWh]
//   total_power_import_t2_kwh  import, tariff 2 = normal/peak   [kWh]
//   total_power_export_t1_kwh  export, tariff 1                 [kWh]
//   total_power_export_t2_kwh  export, tariff 2                 [kWh]
//   total_power_import_kwh     import, all tariffs              [kWh]
//   total_power_export_kwh     export, all tariffs              [kWh]
//   active_power_w             current net power [W], negative when exporting
//   active_power_l1_w ..l3_w   power per phase [W]
//   active_voltage_l1_v ..l3_v voltage per phase [V]
//   active_current_l1_a ..l3_a current per phase [A]
//   total_gas_m3               gas meter reading [m³]
//   wifi_strength              Wi-Fi signal strength [%]
//
// Differences from the original flow:
//   - One message from start to end: no flow variables and no fixed
//     5-second wait.
//   - If a meter reading is missing, NOTHING is sent (the original
//     flow silently sent 0).
//   - If the meter is unreachable, NOTHING is sent (the original flow
//     re-sent the previous values with a new timestamp).
// ============================================================

// ---------- Helpers ----------

function clock() {
    return new Date().toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit', timeZone: 'Europe/Amsterdam' });
}

// Convert a value to a number, or undefined if that is not possible.
function toNumber(value) {
    if (typeof value === 'number') return Number.isFinite(value) ? value : undefined;
    if (typeof value === 'string' && value.trim() !== '') {
        const n = Number(value.trim());
        return Number.isFinite(n) ? n : undefined;
    }
    return undefined;
}

function round3(value) {
    return Math.round(value * 1000) / 1000;
}

function fail(text) {
    node.status({ fill: 'red', shape: 'ring', text: text + ' · ' + clock() });
    node.warn(text);
    return null;
}

// ---------- 1. Check the HomeWizard response ----------

if (msg.statusCode !== 200) {
    // A common cause: the meter got a new IP address from the router
    // after a reboot. See the README, "Fixed IP address".
    return fail('HomeWizard not reachable at ' + msg.url + ' (' + (msg.statusCode || 'no connection') + ') - IP changed?');
}

let data;
try {
    data = typeof msg.payload === 'string' ? JSON.parse(msg.payload) : msg.payload;
} catch (err) {
    return fail('HomeWizard response is not valid JSON');
}

if (!data || typeof data !== 'object' || Array.isArray(data)) {
    return fail('HomeWizard response contains no readings');
}

// ---------- 2. Read and check the meter readings ----------

const importT1 = toNumber(data.total_power_import_t1_kwh);
const importT2 = toNumber(data.total_power_import_t2_kwh);
const exportT1 = toNumber(data.total_power_export_t1_kwh);
const exportT2 = toNumber(data.total_power_export_t2_kwh);

const invalid = [
    ['total_power_import_t1_kwh', importT1],
    ['total_power_import_t2_kwh', importT2],
    ['total_power_export_t1_kwh', exportT1],
    ['total_power_export_t2_kwh', exportT2]
]
    .filter(([, value]) => value === undefined || value < 0)
    .map(([name]) => name);

if (invalid.length > 0) {
    return fail('Invalid meter reading: ' + invalid.join(', '));
}

// ---------- 3. Settings for this metering point ----------

// From the settings page, else the subflow settings (shared/settings.js).
registerAdapter('homewizard-http-reader', ['deviceUrl', 'siteId', 'meterId']);
const siteId = adapterSetting('siteId', 'SITE_ID');
const meterId = adapterSetting('meterId', 'METER_ID');

if (!siteId || !meterId) {
    return fail('SITE_ID or METER_ID not set');
}

// ---------- 4. Map to the MeterReading contract ----------

// Totals: use the meter's own total if present. Some meters (e.g. in
// Belgium) also have tariffs 3 and 4; the meter's total includes them,
// a sum of T1 + T2 would not.
const importTotal = toNumber(data.total_power_import_kwh);
const exportTotal = toNumber(data.total_power_export_kwh);

const reading = {
    schemaVersion: 1,
    siteId: siteId,
    meterId: meterId,
    source: 'homewizard-http',
    timestamp: new Date().toISOString(),

    energyImportKWh: round3(importTotal !== undefined ? importTotal : importT1 + importT2),
    energyExportKWh: round3(exportTotal !== undefined ? exportTotal : exportT1 + exportT2),

    // T1 = low/off-peak, T2 = normal/peak (DSMR).
    energyImportT1KWh: round3(importT1),
    energyImportT2KWh: round3(importT2),
    energyExportT1KWh: round3(exportT1),
    energyExportT2KWh: round3(exportT2)
};

// Current power: one signed net value, split into import and export.
const power = toNumber(data.active_power_w);
if (power !== undefined) {
    reading.powerImportW = Math.max(power, 0);
    reading.powerExportW = Math.max(-power, 0);
}

// Per-phase values, only for phases the meter actually reports.
const phases = {};
for (const phase of ['l1', 'l2', 'l3']) {
    const values = {};
    const voltage = toNumber(data['active_voltage_' + phase + '_v']);
    const current = toNumber(data['active_current_' + phase + '_a']);
    const phasePower = toNumber(data['active_power_' + phase + '_w']);
    if (voltage !== undefined) values.voltageV = voltage;
    if (current !== undefined) values.currentA = current;
    if (phasePower !== undefined) values.powerW = phasePower;
    if (Object.keys(values).length > 0) phases[phase.toUpperCase()] = values;
}
if (Object.keys(phases).length > 0) {
    reading.phases = phases;
}

// Values that do not fit the contract (yet) go into "extra".
const extra = {};
const gas = toNumber(data.total_gas_m3);
const wifi = toNumber(data.wifi_strength);
if (gas !== undefined) extra.gasM3 = round3(gas);
if (wifi !== undefined) extra.wifiStrengthPct = wifi;
if (Object.keys(extra).length > 0) {
    reading.extra = extra;
}

// ---------- 5. Check: meter readings must not decrease ----------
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
return { payload: reading };
