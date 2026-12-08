// SPDX-License-Identifier: AGPL-3.0-only
// SPDX-FileCopyrightText: 2026 Fred de Borst and contributors
// See NOTICE.md for additional terms.
// ============================================================
// p1-telegram-reader · Step 1: assemble, check, parse, snapshot
// ------------------------------------------------------------
// ALL knowledge about P1 / DSMR lives here and in the shared
// dsmr-telegram-parser (placed above this code by build.py).
//
// Input: raw P1 data from any transport node in the adapter tab:
//   - "serial in" node (USB P1 cable)
//   - "tcp in" node (network P1 dongle, e.g. ser2net)
// Pieces of any size are fine; they are buffered until a telegram is
// complete.
//
// Output 1: one MeterReading per interval (default every 5 minutes).
// Output 2: diagnostics, every telegram with all OBIS values (for
//           debugging; not wired to a writer).
//
// How the snapshot moment is chosen:
//   A DSMR 5 meter sends a telegram every second, DSMR 4 every 10 s.
//   The reader uses the METER'S OWN CLOCK (0-0:1.0.0). The first
//   telegram whose meter time lies within TOLERANCE_S seconds of an
//   interval boundary (:00, :05, :10, ...) becomes the snapshot for
//   that boundary. Each boundary is sent at most once.
//   The timestamp in the MeterReading is the boundary itself, like the
//   original flow; the exact meter time is kept in extra.meterTime.
//
// Differences from the original flow:
//   - 5-minute interval instead of 15 (as noted in the original flow),
//     configurable.
//   - CRC check: damaged telegrams are dropped. The original flow did
//     not check the CRC, so a read error could reach the platform.
//   - Telegrams split over several serial messages are reassembled.
//   - Missing meter readings: nothing is sent (the original sent null).
//   - Site ID is a subflow setting instead of a flow variable.
// ============================================================

// ---------- Settings ----------

const intervalMs = Number(env.get('INTERVAL_MIN')) * 60000;
const toleranceMs = Number(env.get('TOLERANCE_S')) * 1000;
// From the settings page, else the subflow settings (shared/settings.js).
registerAdapter('p1-telegram-reader', ['siteId', 'meterId']);
const siteId = adapterSetting('siteId', 'SITE_ID');
const meterId = adapterSetting('meterId', 'METER_ID');

// ---------- Helpers ----------

function amsterdamTime(ms) {
    return new Date(ms).toLocaleTimeString('en-GB', { timeZone: 'Europe/Amsterdam' });
}

function round3(value) {
    return Math.round(value * 1000) / 1000;
}

// Warn at most once per minute, so a wrong baud rate does not flood the log.
function warnThrottled(text) {
    const now = Date.now();
    if (now - (context.get('lastWarnAt') || 0) > 60000) {
        node.warn(text);
        context.set('lastWarnAt', now);
    }
}

// Value of an OBIS object, converted to the wanted unit.
// Returns undefined if missing or in an unknown unit.
const FACTORS = {
    kWh: { kWh: 1, Wh: 0.001 },
    W:   { kW: 1000, W: 1 },
    V:   { V: 1 },
    A:   { A: 1 },
    m3:  { m3: 1, 'm³': 1 }
};
function obis(objects, code, wantedUnit, index) {
    const raw = (objects[code] || [])[index || 0];
    const v = dsmrValue(raw);
    if (!v) return undefined;
    const factor = FACTORS[wantedUnit][v.unit];
    return factor === undefined ? undefined : v.value * factor;
}

// ---------- Settings check ----------

if (!(intervalMs > 0) || !(toleranceMs >= 0) || !siteId || !meterId) {
    node.status({ fill: 'red', shape: 'ring', text: 'check settings (INTERVAL_MIN, TOLERANCE_S, SITE_ID, METER_ID)' });
    return null;
}

// ---------- 1. Assemble telegrams from the incoming pieces ----------

const piece = Buffer.isBuffer(msg.payload) ? msg.payload.toString('latin1') : String(msg.payload == null ? '' : msg.payload);
let buffer = (context.get('buffer') || '') + piece;
if (buffer.length > 20000) buffer = buffer.slice(-5000);   // safety: never grow without limit

const { telegrams, rest } = dsmrExtract(buffer);
context.set('buffer', rest);

for (const telegram of telegrams) {
    handleTelegram(telegram);
}
return null;   // all output goes through node.send() in handleTelegram

// ---------- 2. Handle one complete telegram ----------

function handleTelegram(telegram) {
    // 2a. CRC check
    if (!dsmrCrcOk(telegram)) {
        const bad = (context.get('crcErrors') || 0) + 1;
        context.set('crcErrors', bad);
        warnThrottled('P1 telegram dropped: CRC error (' + bad + ' in total). Check cable and baud rate.');
        return;
    }

    const parsed = dsmrParse(telegram.text);
    const o = parsed.objects;

    // 2b. Meter time. Old meters (DSMR 2.2) have none: use the clock of this machine.
    const meterMs = dsmrTime((o['0-0:1.0.0'] || [])[0]);
    const timeMs = meterMs !== undefined ? meterMs : Date.now();

    // 2c. Diagnostics output: every telegram, all OBIS values as received.
    node.send([null, {
        topic: 'p1/telegram',
        payload: {
            header: parsed.header,
            crc: telegram.crc,
            meterTime: meterMs !== undefined ? new Date(meterMs).toISOString() : null,
            objects: o
        },
        telegram: telegram.text
    }]);

    const errors = context.get('crcErrors') || 0;
    node.status({
        fill: 'green', shape: 'dot',
        text: 'meter ' + amsterdamTime(timeMs) + (errors ? ' · CRC errors: ' + errors : '')
    });

    // 2d. Is this telegram the snapshot for an interval boundary?
    const boundary = Math.round(timeMs / intervalMs) * intervalMs;
    if (Math.abs(timeMs - boundary) > toleranceMs) return;
    if (context.get('lastBoundary') === boundary) return;   // already sent

    // 2e. Meter readings (required)
    const importT1 = obis(o, '1-0:1.8.1', 'kWh');
    const importT2 = obis(o, '1-0:1.8.2', 'kWh');
    const exportT1 = obis(o, '1-0:2.8.1', 'kWh');
    const exportT2 = obis(o, '1-0:2.8.2', 'kWh');

    const invalid = [['1-0:1.8.1', importT1], ['1-0:1.8.2', importT2], ['1-0:2.8.1', exportT1], ['1-0:2.8.2', exportT2]]
        .filter(([, v]) => v === undefined || v < 0)
        .map(([code]) => code);
    if (invalid.length > 0) {
        // Not marked as sent: the next telegram in the same window can still succeed.
        warnThrottled('P1 telegram without valid meter reading: ' + invalid.join(', '));
        return;
    }

    // 2f. Build the MeterReading
    const reading = {
        schemaVersion: 1,
        siteId: siteId,
        meterId: meterId,
        source: 'p1-telegram',
        timestamp: new Date(boundary).toISOString(),
        energyImportKWh: round3(importT1 + importT2),
        energyExportKWh: round3(exportT1 + exportT2),
        energyImportT1KWh: round3(importT1),
        energyImportT2KWh: round3(importT2),
        energyExportT1KWh: round3(exportT1),
        energyExportT2KWh: round3(exportT2)
    };

    // Power: DSMR reports import (1.7.0) and export (2.7.0) separately, in kW.
    const powerImport = obis(o, '1-0:1.7.0', 'W');
    const powerExport = obis(o, '1-0:2.7.0', 'W');
    if (powerImport !== undefined) reading.powerImportW = Math.round(powerImport);
    if (powerExport !== undefined) reading.powerExportW = Math.round(powerExport);

    // Per phase: voltage, current, and power as import minus export (signed).
    const PHASES = {
        L1: { v: '1-0:32.7.0', a: '1-0:31.7.0', pin: '1-0:21.7.0', pout: '1-0:22.7.0' },
        L2: { v: '1-0:52.7.0', a: '1-0:51.7.0', pin: '1-0:41.7.0', pout: '1-0:42.7.0' },
        L3: { v: '1-0:72.7.0', a: '1-0:71.7.0', pin: '1-0:61.7.0', pout: '1-0:62.7.0' }
    };
    const phases = {};
    for (const [name, c] of Object.entries(PHASES)) {
        const p = {};
        const voltage = obis(o, c.v, 'V');
        const current = obis(o, c.a, 'A');
        const pin = obis(o, c.pin, 'W');
        const pout = obis(o, c.pout, 'W');
        if (voltage !== undefined) p.voltageV = voltage;
        if (current !== undefined) p.currentA = current;
        if (pin !== undefined || pout !== undefined) p.powerW = Math.round((pin || 0) - (pout || 0));
        if (Object.keys(p).length > 0) phases[name] = p;
    }
    if (Object.keys(phases).length > 0) reading.phases = phases;

    // Extra: exact meter time, and gas from the M-Bus channel whose device type is 3 (gas).
    const extra = {};
    if (meterMs !== undefined) extra.meterTime = new Date(meterMs).toISOString();
    for (let ch = 1; ch <= 4; ch++) {
        const type = dsmrValue((o['0-' + ch + ':24.1.0'] || [])[0]);
        if (type && type.value === 3) {
            const gas = obis(o, '0-' + ch + ':24.2.1', 'm3', 1);   // value 0 = time, value 1 = reading
            if (gas !== undefined) extra.gasM3 = round3(gas);
            break;
        }
    }
    if (Object.keys(extra).length > 0) reading.extra = extra;

    // 2g. Check: meter readings must not decrease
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
    context.set('lastBoundary', boundary);

    node.send([{ payload: reading }, null]);
}
