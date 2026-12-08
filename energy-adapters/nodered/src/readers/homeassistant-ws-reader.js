// SPDX-License-Identifier: AGPL-3.0-only
// SPDX-FileCopyrightText: 2026 Fred de Borst and contributors
// See NOTICE.md for additional terms.
// ============================================================
// homeassistant-ws-reader · Step 2: collect states, emit snapshots
// ------------------------------------------------------------
// ALL knowledge about Home Assistant lives here. After this node only
// the MeterReading contract exists.
//
// This node receives two kinds of messages:
//
//   1. STATE messages from Home Assistant nodes
//      (node-red-contrib-home-assistant-websocket), wired into the
//      subflow input. Supported shapes:
//        - "events: state" node:  msg.data.new_state = { state, attributes, ... }
//        - "current state" node:  msg.data = { entity_id, state, attributes, ... }
//        - plain message:         msg.topic = entity_id, msg.payload = value
//      The latest value of each configured entity is stored.
//
//   2. TICK messages ({ tick: true }) from the clock (step 1) or from a
//      test inject. On a tick the stored values are turned into ONE
//      MeterReading snapshot.
//
// Why snapshots and not one message per state change?
//   A P1 meter updates every few seconds. Home Assistant passes each
//   change on separately. The production format needs all four tariff
//   readings together, once per interval, like the other adapters.
//
// Which entity is which is set in the subflow settings (ENTITY_*),
// because entity IDs differ per Home Assistant installation.
// Units are read from the entity's unit_of_measurement attribute and
// converted to contract units (kWh, W).
// ============================================================

// ---------- Helpers ----------

function clock() {
    return new Date().toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit', timeZone: 'Europe/Amsterdam' });
}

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

// Settings: which entity plays which role. Empty = not used.
function setting(name) {
    return String(env.get(name) || '').trim();
}

const ROLES = {
    importT1:    { entity: setting('ENTITY_IMPORT_T1'),    kind: 'energy', required: true },
    importT2:    { entity: setting('ENTITY_IMPORT_T2'),    kind: 'energy', required: true },
    exportT1:    { entity: setting('ENTITY_EXPORT_T1'),    kind: 'energy', required: true },
    exportT2:    { entity: setting('ENTITY_EXPORT_T2'),    kind: 'energy', required: true },
    powerNet:    { entity: setting('ENTITY_POWER_NET'),    kind: 'power',  required: false },
    powerImport: { entity: setting('ENTITY_POWER_IMPORT'), kind: 'power',  required: false },
    powerExport: { entity: setting('ENTITY_POWER_EXPORT'), kind: 'power',  required: false },
    gas:         { entity: setting('ENTITY_GAS'),          kind: 'gas',    required: false }
};

// Convert a Home Assistant value to contract units.
// Returns undefined for an unknown unit, so a wrong value is never stored.
// A missing unit (plain messages) is taken as the contract unit.
const UNIT_FACTORS = {
    energy: { kwh: 1, wh: 0.001, mwh: 1000, '': 1 },
    power:  { w: 1, kw: 1000, mw: 1000000, '': 1 },
    gas:    { 'm³': 1, m3: 1, '': 1 }
};

function normalise(kind, value, unit) {
    const factor = UNIT_FACTORS[kind][String(unit || '').trim().toLowerCase()];
    return factor === undefined ? undefined : value * factor;
}

// Read entity ID, state and unit from any of the supported message shapes.
function readStateMessage(m) {
    const d = m.data;
    if (d && typeof d === 'object' && 'new_state' in d) {
        // "events: state" node. new_state is null when an entity is removed.
        const s = d.new_state || {};
        return { entityId: d.entity_id || s.entity_id || m.topic, state: s.state, unit: (s.attributes || {}).unit_of_measurement };
    }
    if (d && typeof d === 'object' && d.entity_id && 'state' in d) {
        // "current state" node.
        return { entityId: d.entity_id, state: d.state, unit: (d.attributes || {}).unit_of_measurement };
    }
    // Plain message: topic = entity ID, payload = value.
    return { entityId: m.topic, state: m.payload, unit: m.unit };
}

// ================================================================
// A. STATE message: store the latest value
// ================================================================

registerAdapter('homeassistant-ws-reader', ['siteId', 'meterId']);

if (msg.tick !== true) {
    const { entityId, state, unit } = readStateMessage(msg);
    const role = Object.keys(ROLES).find(r => ROLES[r].entity && ROLES[r].entity === entityId);

    if (!role) {
        // Not one of our entities: ignore quietly. This allows one broad
        // "events: state" node to feed the reader.
        return null;
    }

    const states = context.get('states') || {};
    const value = toNumber(state);

    if (value === undefined) {
        // "unavailable", "unknown" or text: Home Assistant has no valid value.
        states[role] = { value: undefined, problem: String(state) };
    } else {
        const converted = normalise(ROLES[role].kind, value, unit);
        states[role] = converted === undefined
            ? { value: undefined, problem: 'unknown unit "' + unit + '"' }
            : { value: converted };
    }

    context.set('states', states);
    context.set('lastMessageAt', Date.now());
    return null;
}

// ================================================================
// B. TICK: turn the stored values into one MeterReading
// ================================================================

const states = context.get('states') || {};

// ---------- 1. Is Home Assistant still delivering data? ----------
// Meter readings can stay unchanged for hours (e.g. the peak tariff at
// night), so the age of each value says nothing. But the P1 meter's
// power value changes every few seconds: if NO message at all arrived
// for MAX_SILENCE_MIN minutes, the connection is assumed to be lost and
// nothing is sent. This prevents re-sending old readings with a new
// timestamp.
const maxSilenceMin = Number(env.get('MAX_SILENCE_MIN'));
const lastMessageAt = context.get('lastMessageAt');
if (!lastMessageAt) {
    return fail('No data from Home Assistant yet');
}
if (maxSilenceMin > 0 && Date.now() - lastMessageAt > maxSilenceMin * 60000) {
    return fail('No data from Home Assistant for over ' + maxSilenceMin + ' min');
}

// ---------- 2. Check that all required values are known ----------

const unconfigured = Object.keys(ROLES).filter(r => ROLES[r].required && !ROLES[r].entity);
if (unconfigured.length > 0) {
    return fail('Entity not configured: ' + unconfigured.join(', '));
}

const missing = Object.keys(ROLES)
    .filter(r => ROLES[r].required)
    .filter(r => !states[r] || states[r].value === undefined || states[r].value < 0)
    .map(r => ROLES[r].entity + (states[r] && states[r].problem ? ' (' + states[r].problem + ')' : ' (no value)'));

if (missing.length > 0) {
    return fail('Missing: ' + missing.join(', '));
}

// ---------- 3. Settings for this metering point ----------

// From the settings page, else the subflow settings (shared/settings.js).
const siteId = adapterSetting('siteId', 'SITE_ID');
const meterId = adapterSetting('meterId', 'METER_ID');
if (!siteId || !meterId) {
    return fail('SITE_ID or METER_ID not set');
}

// ---------- 4. Map to the MeterReading contract ----------

const v = r => states[r] && states[r].value;

const reading = {
    schemaVersion: 1,
    siteId: siteId,
    meterId: meterId,
    source: 'homeassistant-ws',
    // Moment of the snapshot. The values are the latest Home Assistant
    // reported before this moment.
    timestamp: new Date().toISOString(),

    energyImportKWh: round3(v('importT1') + v('importT2')),
    energyExportKWh: round3(v('exportT1') + v('exportT2')),
    energyImportT1KWh: round3(v('importT1')),
    energyImportT2KWh: round3(v('importT2')),
    energyExportT1KWh: round3(v('exportT1')),
    energyExportT2KWh: round3(v('exportT2'))
};

// Power: either one signed net entity, or separate import/export entities.
if (v('powerNet') !== undefined) {
    reading.powerImportW = Math.max(v('powerNet'), 0);
    reading.powerExportW = Math.max(-v('powerNet'), 0);
} else {
    if (v('powerImport') !== undefined) reading.powerImportW = Math.max(v('powerImport'), 0);
    if (v('powerExport') !== undefined) reading.powerExportW = Math.max(v('powerExport'), 0);
}

if (v('gas') !== undefined) {
    reading.extra = { gasM3: round3(v('gas')) };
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
