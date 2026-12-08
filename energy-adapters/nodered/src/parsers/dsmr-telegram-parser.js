// SPDX-License-Identifier: AGPL-3.0-only
// SPDX-FileCopyrightText: 2026 Fred de Borst and contributors
// See NOTICE.md for additional terms.
// ============================================================
// dsmr-telegram-parser · shared P1 / DSMR telegram functions
// ------------------------------------------------------------
// Pure functions, no Node-RED objects. build.py places this file in
// front of every reader that handles P1 telegrams, so the serial
// reader, a future TCP reader and the tests all use the same code.
//
// A DSMR telegram looks like this:
//
//   /ISK5\2M550T-1012                  header, starts with "/"
//
//   1-3:0.2.8(50)                      DSMR version
//   0-0:1.0.0(251208113500W)           meter time, W = winter, S = summer
//   1-0:1.8.1(003012.456*kWh)          import tariff 1
//   ...
//   !EF2F                              end "!" + CRC16 (DSMR 4 and newer)
//
// Every data line is an OBIS code followed by one or more values in
// brackets.
// ============================================================

// CRC16 as used by DSMR 4 and newer (CRC-16/ARC: polynomial 0xA001
// reflected, start value 0). Calculated over everything from "/" up to
// and including "!". Check value: dsmrCrc16('123456789') === 0xBB3D.
function dsmrCrc16(text) {
    let crc = 0;
    for (let i = 0; i < text.length; i++) {
        crc ^= text.charCodeAt(i) & 0xff;
        for (let bit = 0; bit < 8; bit++) {
            crc = (crc & 1) ? (crc >>> 1) ^ 0xA001 : crc >>> 1;
        }
    }
    return crc;
}

// Find complete telegrams in a text buffer.
// Data from a serial port or TCP socket arrives in pieces of any size:
// a telegram can be split anywhere, and the 4 CRC characters after "!"
// often arrive with the NEXT piece. This function returns the complete
// telegrams and the rest of the buffer, which must be kept for the next
// call.
//
// Returns { telegrams: [ { text, crc } ], rest }
//   text = "/" up to and including "!"
//   crc  = the 4 hex characters after "!", or null (DSMR 2.2 / 3.0)
function dsmrExtract(buffer) {
    const telegrams = [];
    let rest = buffer;

    while (true) {
        const start = rest.indexOf('/');
        if (start === -1) {
            rest = '';                        // nothing that looks like a telegram: drop
            break;
        }
        const end = rest.indexOf('!', start);
        if (end === -1) {
            rest = rest.slice(start);          // telegram not complete yet: wait
            break;
        }

        const after = rest.slice(end + 1);
        const crc = /^([0-9A-Fa-f]{4})/.exec(after);

        if (crc) {
            telegrams.push({ text: rest.slice(start, end + 1), crc: crc[1].toUpperCase() });
            rest = after.slice(4);
        } else if (after.length < 4 && /^[0-9A-Fa-f]*$/.test(after)) {
            rest = rest.slice(start);          // CRC not (fully) arrived yet: wait
            break;
        } else {
            telegrams.push({ text: rest.slice(start, end + 1), crc: null });   // old DSMR without CRC
            rest = after;
        }
    }
    return { telegrams, rest };
}

// Check the CRC. A telegram without CRC (old DSMR) counts as valid.
function dsmrCrcOk(telegram) {
    return telegram.crc === null || dsmrCrc16(telegram.text) === parseInt(telegram.crc, 16);
}

// Split a telegram into header and OBIS objects.
// Returns { header, objects: { '1-0:1.8.1': ['003012.456*kWh'], ... } }
function dsmrParse(text) {
    const lines = text.split(/\r?\n/);
    const result = { header: lines[0].replace(/^\//, '').trim(), objects: {} };
    for (const raw of lines) {
        const m = /^(\d+-\d+:\d+\.\d+\.\d+)((?:\([^)]*\))+)$/.exec(raw.trim());
        if (!m) continue;
        result.objects[m[1]] = [...m[2].matchAll(/\(([^)]*)\)/g)].map(x => x[1]);
    }
    return result;
}

// "003012.456*kWh" -> { value: 3012.456, unit: 'kWh' }; "0002" -> { value: 2, unit: '' }
function dsmrValue(raw) {
    const m = /^(-?\d+(?:\.\d+)?)(?:\*(.+))?$/.exec(raw || '');
    return m ? { value: parseFloat(m[1]), unit: m[2] || '' } : undefined;
}

// "251208113500W" -> milliseconds since 1970 (UTC).
// W = winter time (UTC+1), S = summer time (UTC+2). Independent of the
// time zone of the machine Node-RED runs on.
function dsmrTime(raw) {
    const m = /^(\d{2})(\d{2})(\d{2})(\d{2})(\d{2})(\d{2})([SW])$/.exec(raw || '');
    if (!m) return undefined;
    const offset = m[7] === 'S' ? '+02:00' : '+01:00';
    return Date.parse(`20${m[1]}-${m[2]}-${m[3]}T${m[4]}:${m[5]}:${m[6]}${offset}`);
}
