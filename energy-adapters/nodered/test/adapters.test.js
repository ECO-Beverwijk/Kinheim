// SPDX-License-Identifier: AGPL-3.0-only
// SPDX-FileCopyrightText: 2026 Fred de Borst and contributors
// See NOTICE.md for additional terms.
// Unit tests for the function-node code, run outside Node-RED.
// Uses only Node.js built-ins:  npm test  (node --test nodered/test/*.test.js)
//
// Each test loads a .js file from nodered/src and runs it the way a
// Node-RED function node does, with small stand-ins for msg, env,
// context and node.

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const SRC = path.join(__dirname, '..', 'src');   // parsers/, readers/, writers/, shared/

// Readers get the shared settings helper in front, as build.py does.
const WITH_SETTINGS = f => f.startsWith('readers/') || f === 'shared/reader-schedule-message.js';

function run(file, msg, envValues = {}, store = new Map(), replace = {}, globalStore = new Map()) {
    let code = fs.readFileSync(path.join(SRC, file), 'utf8');
    if (WITH_SETTINGS(file)) code = fs.readFileSync(path.join(SRC, 'shared/settings.js'), 'utf8') + '\n\n' + code;
    for (const [key, value] of Object.entries(replace)) code = code.split(`__${key}__`).join(value);
    const log = [];
    const node = {
        warn: t => log.push(['warn', t]),
        error: t => log.push(['error', t]),
        status: s => log.push(['status', s.fill, s.text]),
        send: m => log.push(['send', m])
    };
    const env = { get: k => envValues[k] };
    const context = { get: k => store.get(k), set: (k, v) => store.set(k, v) };
    const global = { get: k => globalStore.get(k), set: (k, v) => globalStore.set(k, v) };
    const out = new Function('msg', 'env', 'context', 'node', 'global', code)(msg, env, context, node, global);
    return { out, log };
}

const READER_ENV = { SITE_ID: 'demo0001', METER_ID: 'mtr01' };
const V0_ENV = { MQTT_TOPIC: 'energy', MQTT_QOS: 2, JITTER_MIN_S: 1, JITTER_MAX_S: 5 };
const JSON_ENV = { TOPIC_PREFIX: 'energy-v1', MQTT_QOS: 1, JITTER_MIN_S: 1, JITTER_MAX_S: 5 };

// Example responses. Field names follow the device APIs; values are made up.
const YOULESS = JSON.stringify([{ tm: 1765189500, net: 4321.123, pwr: -850, p1: 3012.456, p2: 2789.111, n1: 512.7, n2: 1204.3, gas: 1532.12 }]);
const HOMEWIZARD = JSON.stringify({
    wifi_ssid: 'home', wifi_strength: 76, smr_version: 50, meter_model: 'ISKRA 2M550T-1012',
    total_power_import_kwh: 5801.567, total_power_import_t1_kwh: 3012.456, total_power_import_t2_kwh: 2789.111,
    total_power_export_kwh: 1717, total_power_export_t1_kwh: 512.7, total_power_export_t2_kwh: 1204.3,
    active_power_w: 412, active_power_l1_w: 412, active_voltage_l1_v: 231.4, active_current_l1_a: 1.8,
    total_gas_m3: 1532.12
});

// ------------------------------------------------------------ schedule

test('schedule: builds the URL and strips a trailing slash', () => {
    const { out } = run('shared/reader-schedule-message.js', {}, { DEVICE_URL: 'http://192.0.2.2/' }, new Map(), { ENDPOINT: '/api/v1/data' });
    assert.deepEqual(out, { url: 'http://192.0.2.2/api/v1/data' });
});

test('schedule: no DEVICE_URL sends nothing', () => {
    const { out, log } = run('shared/reader-schedule-message.js', {}, {}, new Map(), { ENDPOINT: '/e' });
    assert.equal(out, null);
    assert.equal(log[0][0], 'error');
});

// ------------------------------------------------------------ youless reader

test('youless: valid response gives a MeterReading', () => {
    const { out } = run('readers/youless-http-reader.js', { statusCode: 200, payload: YOULESS }, READER_ENV);
    const r = out.payload;
    assert.equal(r.schemaVersion, 1);
    assert.equal(r.source, 'youless-http');
    assert.equal(r.energyImportKWh, 5801.567);
    assert.equal(r.energyExportKWh, 1717);
    assert.equal(r.energyImportT1KWh, 3012.456);
    assert.equal(r.powerImportW, 0);
    assert.equal(r.powerExportW, 850);
    assert.deepEqual(r.extra, { gasM3: 1532.12 });
});

test('youless: no connection sends nothing', () => {
    const { out } = run('readers/youless-http-reader.js', { statusCode: 'ECONNREFUSED', payload: 'Error' }, READER_ENV);
    assert.equal(out, null);
});

test('youless: empty meter reading sends nothing (no silent 0)', () => {
    const { out, log } = run('readers/youless-http-reader.js', { statusCode: 200, payload: JSON.stringify([{ p1: 1, p2: 2, n1: 3, n2: '' }]) }, READER_ENV);
    assert.equal(out, null);
    assert.match(log.find(l => l[0] === 'warn')[1], /n2/);
});

test('youless: decreasing meter reading warns but still sends', () => {
    const store = new Map();
    run('readers/youless-http-reader.js', { statusCode: 200, payload: YOULESS }, READER_ENV, store);
    const { out, log } = run('readers/youless-http-reader.js', { statusCode: 200, payload: JSON.stringify([{ p1: 1, p2: 2, n1: 3, n2: 4 }]) }, READER_ENV, store);
    assert.ok(out);
    assert.ok(log.some(l => l[0] === 'warn' && /decreased/.test(l[1])));
});

// ------------------------------------------------------------ homewizard reader

test('homewizard: valid response gives a MeterReading with phases and extra', () => {
    const { out } = run('readers/homewizard-http-reader.js', { statusCode: 200, payload: HOMEWIZARD }, { SITE_ID: 'demo0002', METER_ID: 'mtr01' });
    const r = out.payload;
    assert.equal(r.source, 'homewizard-http');
    assert.equal(r.siteId, 'demo0002');
    assert.equal(r.energyImportKWh, 5801.567);
    assert.equal(r.energyExportT2KWh, 1204.3);
    assert.equal(r.powerImportW, 412);
    assert.equal(r.powerExportW, 0);
    assert.deepEqual(r.phases, { L1: { voltageV: 231.4, currentA: 1.8, powerW: 412 } });
    assert.deepEqual(r.extra, { gasM3: 1532.12, wifiStrengthPct: 76 });
});

test('homewizard: uses T1 + T2 when the meter has no total', () => {
    const data = JSON.parse(HOMEWIZARD);
    delete data.total_power_import_kwh;
    const { out } = run('readers/homewizard-http-reader.js', { statusCode: 200, payload: JSON.stringify(data) }, READER_ENV);
    assert.equal(out.payload.energyImportKWh, 5801.567);
});

test('homewizard: missing tariff field sends nothing', () => {
    const data = JSON.parse(HOMEWIZARD);
    delete data.total_power_export_t2_kwh;
    const { out } = run('readers/homewizard-http-reader.js', { statusCode: 200, payload: JSON.stringify(data) }, READER_ENV);
    assert.equal(out, null);
});

test('homewizard: unreachable meter hints at a changed IP address', () => {
    const { out, log } = run('readers/homewizard-http-reader.js', { statusCode: 'EHOSTUNREACH', url: 'http://192.0.2.2/api/v1/data' }, READER_ENV);
    assert.equal(out, null);
    assert.match(log.find(l => l[0] === 'warn')[1], /IP changed/);
});

// ------------------------------------------------------------ writers

test('kinheim-v0 writer: same fields, order and format as the original flows', () => {
    const reading = run('readers/homewizard-http-reader.js', { statusCode: 200, payload: HOMEWIZARD }, { SITE_ID: 'demo0002', METER_ID: 'mtr01' }).out.payload;
    reading.timestamp = '2026-12-08T10:35:00.123Z';
    const { out } = run('writers/mqtt-kinheimv0-writer.js', { payload: reading }, V0_ENV);
    assert.deepEqual(Object.keys(out.payload), ['site_id', 'meter_id', 'imp_low_kwh', 'imp_high_kwh', 'exp_low_kwh', 'exp_high_kwh', 'timestamp']);
    assert.equal(out.payload.site_id, 'demo0002');
    assert.equal(out.payload.imp_low_kwh, 3012.456);
    assert.equal(out.payload.timestamp, String(Date.parse('2026-12-08T10:35:00.123Z')) + '000000');
    assert.equal(out.payload.timestamp.length, 19);
    assert.equal(out.topic, 'energy');
    assert.equal(out.qos, 2);
    assert.equal(out.retain, false);
    assert.ok(out.delay >= 1000 && out.delay <= 5000);
});

test('kinheim-v0 writer: rejects an unknown schema version', () => {
    const { out } = run('writers/mqtt-kinheimv0-writer.js', { payload: { schemaVersion: 2, siteId: 's', meterId: 'm', timestamp: '2026-12-08T10:35:00Z' } }, V0_ENV);
    assert.equal(out, null);
});

test('kinheim-v0 writer: rejects a reading without tariff fields', () => {
    const { out } = run('writers/mqtt-kinheimv0-writer.js', { payload: { schemaVersion: 1, siteId: 's', meterId: 'm', timestamp: '2026-12-08T10:35:00Z', energyImportKWh: 1, energyExportKWh: 1 } }, V0_ENV);
    assert.equal(out, null);
});

test('json writer: publishes the MeterReading unchanged on the right topic', () => {
    const reading = run('readers/youless-http-reader.js', { statusCode: 200, payload: YOULESS }, READER_ENV).out.payload;
    const { out } = run('writers/mqtt-json-writer.js', { payload: reading }, JSON_ENV);
    assert.equal(out.topic, 'energy-v1/demo0001/mtr01/meterreading');
    assert.equal(out.qos, 1);
    assert.equal(out.payload, reading);
});

// ------------------------------------------------------------ home assistant reader

const HA_ENV = {
    ENTITY_IMPORT_T1: 'sensor.import_t1', ENTITY_IMPORT_T2: 'sensor.import_t2',
    ENTITY_EXPORT_T1: 'sensor.export_t1', ENTITY_EXPORT_T2: 'sensor.export_t2',
    ENTITY_POWER_NET: '', ENTITY_POWER_IMPORT: 'sensor.power_in', ENTITY_POWER_EXPORT: 'sensor.power_out',
    ENTITY_GAS: 'sensor.gas', MAX_SILENCE_MIN: 15, SITE_ID: 'demo0003', METER_ID: 'mtr01'
};
const HA = 'readers/homeassistant-ws-reader.js';

// Message as sent by an "events: state" node.
const eventsState = (entity, state, unit) => ({
    topic: entity, payload: state,
    data: { entity_id: entity, old_state: null, new_state: { entity_id: entity, state: String(state), attributes: { unit_of_measurement: unit } } }
});
// Message as sent by a "current state" node.
const currentState = (entity, state, unit) => ({
    payload: state, data: { entity_id: entity, state: String(state), attributes: { unit_of_measurement: unit } }
});

function feedAll(store) {
    run(HA, eventsState('sensor.import_t1', '3012.456', 'kWh'), HA_ENV, store);
    run(HA, currentState('sensor.import_t2', '2789111', 'Wh'), HA_ENV, store);   // Wh → kWh
    run(HA, eventsState('sensor.export_t1', '512.7', 'kWh'), HA_ENV, store);
    run(HA, { topic: 'sensor.export_t2', payload: 1204.3 }, HA_ENV, store);      // plain message
    run(HA, eventsState('sensor.power_in', '0.412', 'kW'), HA_ENV, store);       // kW → W
    run(HA, eventsState('sensor.power_out', '0', 'kW'), HA_ENV, store);
    run(HA, eventsState('sensor.gas', '1532.12', 'm³'), HA_ENV, store);
}

test('homeassistant: state messages produce nothing until a tick', () => {
    const store = new Map();
    const { out } = run(HA, eventsState('sensor.import_t1', '1', 'kWh'), HA_ENV, store);
    assert.equal(out, null);
});

test('homeassistant: tick gives a MeterReading from all three message shapes, units converted', () => {
    const store = new Map();
    feedAll(store);
    const { out } = run(HA, { tick: true }, HA_ENV, store);
    const r = out.payload;
    assert.equal(r.source, 'homeassistant-ws');
    assert.equal(r.siteId, 'demo0003');
    assert.equal(r.energyImportT2KWh, 2789.111);
    assert.equal(r.energyImportKWh, 5801.567);
    assert.equal(r.energyExportKWh, 1717);
    assert.equal(r.powerImportW, 412);
    assert.equal(r.powerExportW, 0);
    assert.deepEqual(r.extra, { gasM3: 1532.12 });
});

test('homeassistant: signed net power entity is split into import and export', () => {
    const store = new Map();
    const env = { ...HA_ENV, ENTITY_POWER_NET: 'sensor.power_net' };
    feedAll(store);
    run(HA, eventsState('sensor.power_net', '-850', 'W'), env, store);
    const r = run(HA, { tick: true }, env, store).out.payload;
    assert.equal(r.powerImportW, 0);
    assert.equal(r.powerExportW, 850);
});

test('homeassistant: unavailable entity blocks the snapshot', () => {
    const store = new Map();
    feedAll(store);
    run(HA, eventsState('sensor.export_t2', 'unavailable', 'kWh'), HA_ENV, store);
    const { out, log } = run(HA, { tick: true }, HA_ENV, store);
    assert.equal(out, null);
    assert.match(log.find(l => l[0] === 'warn')[1], /sensor\.export_t2 \(unavailable\)/);
});

test('homeassistant: unknown unit is rejected, not guessed', () => {
    const store = new Map();
    feedAll(store);
    run(HA, eventsState('sensor.import_t1', '5', 'GJ'), HA_ENV, store);
    const { out, log } = run(HA, { tick: true }, HA_ENV, store);
    assert.equal(out, null);
    assert.match(log.find(l => l[0] === 'warn')[1], /unknown unit/);
});

test('homeassistant: silence from Home Assistant blocks the snapshot', () => {
    const store = new Map();
    feedAll(store);
    store.set('lastMessageAt', Date.now() - 20 * 60000);
    const { out, log } = run(HA, { tick: true }, HA_ENV, store);
    assert.equal(out, null);
    assert.match(log.find(l => l[0] === 'warn')[1], /No data from Home Assistant for over 15 min/);
});

test('homeassistant: other entities are ignored', () => {
    const store = new Map();
    run(HA, eventsState('light.kitchen', 'on'), HA_ENV, store);
    assert.equal(store.get('states'), undefined);
});

test('homeassistant: snapshot works with the shared kinheim-v0 writer', () => {
    const store = new Map();
    feedAll(store);
    const reading = run(HA, { tick: true }, HA_ENV, store).out.payload;
    const { out } = run('writers/mqtt-kinheimv0-writer.js', { payload: reading }, V0_ENV);
    assert.equal(out.payload.site_id, 'demo0003');
    assert.equal(out.payload.imp_high_kwh, 2789.111);
});

// ------------------------------------------------------------ dsmr parser and p1 reader

// Load the shared parser on its own, returning its functions.
const parser = new Function(fs.readFileSync(path.join(SRC, 'parsers/dsmr-telegram-parser.js'), 'utf8')
    + '\nreturn { dsmrCrc16, dsmrExtract, dsmrCrcOk, dsmrParse, dsmrValue, dsmrTime };')();

// The P1 reader runs as parser + reader code, exactly as build.py combines them.
function runP1(msg, envValues, store) {
    const code = fs.readFileSync(path.join(SRC, 'shared/settings.js'), 'utf8') + '\n\n'
        + fs.readFileSync(path.join(SRC, 'parsers/dsmr-telegram-parser.js'), 'utf8') + '\n\n'
        + fs.readFileSync(path.join(SRC, 'readers/p1-telegram-reader.js'), 'utf8');
    const sent = [];
    const log = [];
    const node = {
        warn: t => log.push(['warn', t]), error: t => log.push(['error', t]),
        status: s => log.push(['status', s.text]), send: m => sent.push(m)
    };
    const context = { get: k => store.get(k), set: (k, v) => store.set(k, v) };
    const global = { get() {}, set() {} };
    new Function('msg', 'env', 'context', 'node', 'global', code)(msg, { get: k => envValues[k] }, context, node, global);
    return { readings: sent.filter(m => m[0]).map(m => m[0].payload), diagnostics: sent.filter(m => m[1]), log };
}
const P1_ENV = { INTERVAL_MIN: 5, TOLERANCE_S: 5, SITE_ID: 'demo0004', METER_ID: 'mtr01' };

// Build a DSMR 5 telegram with a correct CRC. Values are made up.
function telegram(meterTime, extraLines = []) {
    const body = [
        '/ISK5\\2M550T-1012', '',
        '1-3:0.2.8(50)',
        `0-0:1.0.0(${meterTime})`,
        '0-0:96.1.1(4530303434303037313331363530363138)',
        '1-0:1.8.1(003012.456*kWh)',
        '1-0:1.8.2(002789.111*kWh)',
        '1-0:2.8.1(000512.700*kWh)',
        '1-0:2.8.2(001204.300*kWh)',
        '0-0:96.14.0(0002)',
        '1-0:1.7.0(00.412*kW)',
        '1-0:2.7.0(00.000*kW)',
        '1-0:32.7.0(231.4*V)',
        '1-0:31.7.0(001*A)',
        '1-0:21.7.0(00.412*kW)',
        '1-0:22.7.0(00.000*kW)',
        '0-1:24.1.0(003)',
        '0-1:24.2.1(251208113000W)(01532.120*m3)',
        ...extraLines,
        '!'
    ].join('\r\n');
    const crc = parser.dsmrCrc16(body).toString(16).toUpperCase().padStart(4, '0');
    return body + crc + '\r\n';
}

test('dsmr: CRC16 matches the standard check value', () => {
    assert.equal(parser.dsmrCrc16('123456789'), 0xBB3D);
});

test('dsmr: time with W and S converts to the right UTC moment', () => {
    assert.equal(new Date(parser.dsmrTime('251208113500W')).toISOString(), '2025-12-08T10:35:00.000Z');
    assert.equal(new Date(parser.dsmrTime('250708113500S')).toISOString(), '2025-07-08T09:35:00.000Z');
});

test('dsmr: telegram split over pieces, CRC arriving with the next piece', () => {
    const t = telegram('251208113500W');
    const cut = t.indexOf('!') + 1;   // like a serial node splitting on "!"
    let r = parser.dsmrExtract(t.slice(0, cut));
    assert.equal(r.telegrams.length, 0);
    r = parser.dsmrExtract(r.rest + t.slice(cut));
    assert.equal(r.telegrams.length, 1);
    assert.ok(parser.dsmrCrcOk(r.telegrams[0]));
});

test('dsmr: old telegram without CRC is accepted', () => {
    const r = parser.dsmrExtract('/XMX5XMXABCE100129872\r\n\r\n1-0:1.8.1(00001.001*kWh)\r\n!\r\n/next');
    assert.equal(r.telegrams.length, 1);
    assert.equal(r.telegrams[0].crc, null);
    assert.ok(parser.dsmrCrcOk(r.telegrams[0]));
    assert.equal(r.rest, '/next');
});

test('p1: telegram on a 5-minute boundary gives a MeterReading', () => {
    const { readings } = runP1({ payload: telegram('251208113500W') }, P1_ENV, new Map());
    assert.equal(readings.length, 1);
    const r = readings[0];
    assert.equal(r.source, 'p1-telegram');
    assert.equal(r.siteId, 'demo0004');
    assert.equal(r.timestamp, '2025-12-08T10:35:00.000Z');
    assert.equal(r.energyImportKWh, 5801.567);
    assert.equal(r.energyExportT2KWh, 1204.3);
    assert.equal(r.powerImportW, 412);
    assert.equal(r.powerExportW, 0);
    assert.deepEqual(r.phases, { L1: { voltageV: 231.4, currentA: 1, powerW: 412 } });
    assert.deepEqual(r.extra, { meterTime: '2025-12-08T10:35:00.000Z', gasM3: 1532.12 });
});

test('p1: telegrams between boundaries only go to diagnostics', () => {
    const { readings, diagnostics } = runP1({ payload: telegram('251208113230W') }, P1_ENV, new Map());
    assert.equal(readings.length, 0);
    assert.equal(diagnostics.length, 1);
    assert.equal(diagnostics[0][1].payload.objects['1-0:1.8.1'][0], '003012.456*kWh');
});

test('p1: each boundary is sent only once, within the tolerance window', () => {
    const store = new Map();
    const a = runP1({ payload: telegram('251208113458W') }, P1_ENV, store);   // 2 s before
    const b = runP1({ payload: telegram('251208113459W') }, P1_ENV, store);
    const c = runP1({ payload: telegram('251208113503W') }, P1_ENV, store);   // 3 s after
    assert.equal(a.readings.length + b.readings.length + c.readings.length, 1);
    assert.equal(a.readings[0].timestamp, '2025-12-08T10:35:00.000Z');
    assert.equal(a.readings[0].extra.meterTime, '2025-12-08T10:34:58.000Z');
});

test('p1: damaged telegram (bad CRC) is dropped with a warning', () => {
    const bad = telegram('251208113500W').replace('003012.456', '003012.457');
    const { readings, diagnostics, log } = runP1({ payload: bad }, P1_ENV, new Map());
    assert.equal(readings.length, 0);
    assert.equal(diagnostics.length, 0);
    assert.match(log.find(l => l[0] === 'warn')[1], /CRC error/);
});

test('p1: works with the shared kinheim-v0 writer', () => {
    const reading = runP1({ payload: telegram('251208113500W') }, P1_ENV, new Map()).readings[0];
    const { out } = run('writers/mqtt-kinheimv0-writer.js', { payload: reading }, V0_ENV);
    assert.equal(out.payload.site_id, 'demo0004');
    assert.equal(out.payload.imp_low_kwh, 3012.456);
    assert.equal(out.payload.timestamp, String(Date.parse('2025-12-08T10:35:00.000Z')) + '000000');
});


// ------------------------------------------------------------ shared fixtures (same data for every platform)

const FIX = path.join(__dirname, '..', '..', 'fixtures');
const fixture = rel => fs.readFileSync(path.join(FIX, rel), 'utf8');
const expected = rel => JSON.parse(fixture(rel));
const FIX_ENV = { SITE_ID: 'demo0001', METER_ID: 'mtr01', INTERVAL_MIN: 5, TOLERANCE_S: 5, MAX_SILENCE_MIN: 15 };
const withoutTimestamp = r => { const c = { ...r }; delete c.timestamp; return c; };

// Check reader output and the kinheim-v0 message against the fixtures.
function checkFixture(name, reading) {
    const want = expected(`meterreading/${name}.json`);
    assert.deepEqual('timestamp' in want ? reading : withoutTimestamp(reading), want);
    const fed = { ...reading, timestamp: want.timestamp || '2025-12-08T10:35:00.000Z' };
    const { out } = run('writers/mqtt-kinheimv0-writer.js', { payload: fed }, { ...V0_ENV, JITTER_MIN_S: 0, JITTER_MAX_S: 0 });
    const msg = expected(`kinheim-v0/${name}.json`);
    assert.equal(out.topic, msg.topic);
    assert.equal(out.qos, msg.qos);
    assert.equal(out.retain, msg.retain);
    assert.deepEqual(out.payload, msg.payload);
    assert.equal(JSON.stringify(out.payload), JSON.stringify(msg.payload), 'field order');
}

test('fixtures: dsmr/dsmr5 through p1-telegram-reader', () => {
    const { readings } = runP1({ payload: fixture('devices/dsmr/dsmr5.txt') + '/' }, FIX_ENV, new Map());
    assert.equal(readings.length, 1);
    checkFixture('dsmr/dsmr5', readings[0]);
});

test('fixtures: dsmr/dsmr5-bad-crc is dropped', () => {
    const { readings, diagnostics } = runP1({ payload: fixture('devices/dsmr/dsmr5-bad-crc.txt') + '/' }, FIX_ENV, new Map());
    assert.equal(readings.length + diagnostics.length, 0);
});

test('fixtures: dsmr/dsmr22-no-crc parses without CRC', () => {
    const r = parser.dsmrExtract(fixture('devices/dsmr/dsmr22-no-crc.txt'));
    assert.equal(r.telegrams.length, 1);
    assert.equal(r.telegrams[0].crc, null);
    const o = parser.dsmrParse(r.telegrams[0].text).objects;
    const want = expected('meterreading/dsmr/dsmr22-no-crc.json');
    assert.equal(parser.dsmrValue(o['1-0:1.8.1'][0]).value, want.energyImportT1KWh);
    assert.equal(parser.dsmrValue(o['1-0:2.8.2'][0]).value, want.energyExportT2KWh);
});

test('fixtures: youless/e through youless-http-reader', () => {
    const { out } = run('readers/youless-http-reader.js', { statusCode: 200, payload: fixture('devices/youless/e.json') }, FIX_ENV);
    checkFixture('youless/e', out.payload);
});

test('fixtures: homewizard/api-v1-data through homewizard-http-reader', () => {
    const { out } = run('readers/homewizard-http-reader.js', { statusCode: 200, payload: fixture('devices/homewizard/api-v1-data.json') }, FIX_ENV);
    checkFixture('homewizard/api-v1-data', out.payload);
});

test('fixtures: homeassistant/events-state through homeassistant-ws-reader', () => {
    const ha = expected('devices/homeassistant/events-state.json');
    const env = { ...FIX_ENV, ...ha.entities };
    const store = new Map();
    for (const m of ha.messages) run('readers/homeassistant-ws-reader.js', m, env, store);
    const { out } = run('readers/homeassistant-ws-reader.js', { tick: true }, env, store);
    checkFixture('homeassistant/events-state', out.payload);
});


// ------------------------------------------------------------ settings page

test('settings: readers use the values from the settings page, else the subflow settings', () => {
    const gs = new Map([['energyAdapters', { adapters: { 'youless-1': { siteId: 'fromPage', deviceUrl: 'http://192.0.2.9' } } }]]);
    const env = { ADAPTER_ID: 'youless-1', SITE_ID: 'fromEnv', METER_ID: 'mtr07', DEVICE_URL: 'http://192.0.2.11' };
    const r = run('readers/youless-http-reader.js', { statusCode: 200, payload: fixture('devices/youless/e.json') }, env, new Map(), {}, gs).out.payload;
    assert.equal(r.siteId, 'fromPage');      // page wins
    assert.equal(r.meterId, 'mtr07');        // empty on the page: subflow setting
    const url = run('shared/reader-schedule-message.js', {}, env, new Map(), { ENDPOINT: '/e', READER: 'youless-http-reader' }, gs).out.url;
    assert.equal(url, 'http://192.0.2.9/e');
});

test('settings: readers register themselves for the page', () => {
    const gs = new Map();
    run('shared/reader-schedule-message.js', {}, { ADAPTER_ID: 'hw-1' }, new Map(), { ENDPOINT: '/api/v1/data', READER: 'homewizard-http-reader' }, gs);
    const reg = gs.get('energyAdapters').registry['hw-1'];
    assert.equal(reg.reader, 'homewizard-http-reader');
    assert.deepEqual(reg.fields, ['deviceUrl', 'siteId', 'meterId']);
});

test('settings: page escapes values and never shows the password', () => {
    const gs = new Map([['energyAdapters', {
        broker: { host: 'b.example', password: 'TopSecret' },
        adapters: { a1: { siteId: '"><script>x</script>' } },
        registry: { a1: { reader: 'youless-http-reader', fields: ['siteId'], lastSeen: 1 } } }]]);
    const html = run('settings/render-page.js', { req: { query: {} } }, {}, new Map(), {}, gs).out.payload;
    assert.ok(!html.includes('TopSecret'));
    assert.ok(!html.includes('<script>x'));
    assert.ok(html.includes('&quot;&gt;&lt;script&gt;'));
    assert.ok(html.includes('saved - leave empty to keep'));
});

test('settings: save keeps the password when left empty and reconnects on broker change', () => {
    const gs = new Map([['energyAdapters', { broker: { host: 'old.example', password: 'keep-me', tls: true },
        registry: { a1: { reader: 'youless-http-reader', fields: ['deviceUrl', 'siteId', 'meterId'] } } }]]);
    const form = { broker_host: 'new.example', broker_port: '8883', broker_tls: '1', broker_username: 'u', broker_password: '',
        a1__deviceUrl: 'http://192.0.2.11', a1__siteId: 'demo0001', a1__meterId: '' };
    const [response, control] = run('settings/save-settings.js', { payload: form, req: {}, res: {} }, {}, new Map(), {}, gs).out;
    assert.equal(response.statusCode, 303);
    assert.match(response.headers.Location, /saved=1/);
    const saved = gs.get('energyAdapters');
    assert.equal(saved.broker.password, 'keep-me');
    assert.deepEqual(saved.adapters.a1, { deviceUrl: 'http://192.0.2.11', siteId: 'demo0001' });
    assert.equal(control.action, 'connect');
    assert.deepEqual(control.broker, { broker: 'new.example', force: true, port: 8883, usetls: true, username: 'u', password: 'keep-me' });
});

test('settings: invalid values are rejected and nothing is saved', () => {
    const before = { broker: { host: 'old.example' }, registry: { a1: { fields: ['deviceUrl'] } } };
    const gs = new Map([['energyAdapters', JSON.parse(JSON.stringify(before))]]);
    for (const form of [{ broker_host: 'bad host!' }, { broker_port: '99999' }, { a1__deviceUrl: 'javascript:alert(1)' }]) {
        const [response, control] = run('settings/save-settings.js', { payload: form, req: {}, res: {} }, {}, new Map(), {}, gs).out;
        assert.match(response.headers.Location, /error=/);
        assert.equal(control, null);      // no reconnect
    }
    assert.deepEqual(gs.get('energyAdapters'), before);
});

test('settings: saved broker settings are applied on start', () => {
    const gs = new Map([['energyAdapters', { broker: { host: 'b.example', port: 8883, tls: true, username: 'u', password: 'p', clientid: 'c' } }]]);
    const { out } = run('settings/apply-broker.js', {}, {}, new Map(), {}, gs);
    assert.deepEqual(out, { action: 'connect', broker: { broker: 'b.example', usetls: true, force: true, port: 8883, username: 'u', password: 'p', clientid: 'c' } });
    assert.equal(run('settings/apply-broker.js', {}, {}, new Map(), {}, new Map()).out, null);
});


// ------------------------------------------------------------ downloads (nodered/dist)

const DIST = path.join(__dirname, '..', 'dist');
const BUNDLE_READERS = {
    'youless-http-to-mqtt-kinheimv0': 'youless-http-reader',
    'homewizard-http-to-mqtt-kinheimv0': 'homewizard-http-reader',
    'homeassistant-ws-to-mqtt-kinheimv0': 'homeassistant-ws-reader',
    'p1-serial-to-mqtt-kinheimv0': 'p1-telegram-reader'
};

for (const [bundle, reader] of Object.entries(BUNDLE_READERS)) {
    test(`download ${bundle}: only its own parts, ready to fill in`, () => {
        const nodes = JSON.parse(fs.readFileSync(path.join(DIST, `${bundle}.json`), 'utf8'));
        const subflows = nodes.filter(n => n.type === 'subflow').map(n => n.name).sort();
        assert.deepEqual(subflows, [reader, 'mqtt-kinheimv0-writer'].sort());
        assert.deepEqual(nodes.filter(n => n.type === 'tab').map(n => n.label), [bundle, 'energy-adapters settings']);
        const instance = nodes.find(n => n.type.startsWith('subflow:') && n.env.some(e => e.name === 'ADAPTER_ID'));
        assert.equal(instance.env.find(e => e.name === 'SITE_ID').value, '');           // filled in on the settings page
        const writer = nodes.find(n => n.name === 'ECO-Kinheim (energy)');
        assert.ok(!writer.d, 'writer enabled; the reader sends nothing until the site ID is set');
        assert.equal(nodes.find(n => n.type === 'mqtt-broker').clientid, '');            // random client ID per installation
        assert.equal(nodes.some(n => n.type === 'serial-port'), bundle.startsWith('p1-'));
        const ids = new Set(nodes.map(n => n.id));
        assert.equal(ids.size, nodes.length);
        for (const n of nodes) for (const out of n.wires || []) for (const id of out) assert.ok(ids.has(id), `${n.name} -> ${id}`);
    });
}

test('download: an empty site ID means nothing is sent', () => {
    const env = { ADAPTER_ID: 'youless-1', SITE_ID: '', METER_ID: 'mtr01' };
    const { out, log } = run('readers/youless-http-reader.js', { statusCode: 200, payload: fixture('devices/youless/e.json') }, env);
    assert.equal(out, null);
    assert.ok(log.some(l => l[0] === 'warn' && /SITE_ID/.test(l[1])));
});
