// SPDX-License-Identifier: AGPL-3.0-only
// SPDX-FileCopyrightText: 2026 Fred de Borst and contributors
// See NOTICE.md for additional terms.
// ============================================================
// Settings from the web page (shared by all readers)
// ------------------------------------------------------------
// build.py places this code in front of every reader. It lets a reader
// use the values entered on the settings page
// (http://<node-red>:1880/energy-adapters), and fall back to the
// subflow setting when the page has no value.
//
// Saved settings live in global context under "energyAdapters":
//   { broker: {...}, adapters: { <ADAPTER_ID>: { siteId, meterId, deviceUrl } },
//     registry: { <ADAPTER_ID>: { reader, fields, lastSeen } } }
//
// ADAPTER_ID is a subflow setting that names this adapter instance, e.g.
// "youless-demo0001". Copies of an adapter tab need their own ADAPTER_ID.
// ============================================================

// Value for this adapter: the settings page first, then the subflow setting.
function adapterSetting(key, envName) {
    const all = global.get('energyAdapters') || {};
    const own = (all.adapters || {})[String(env.get('ADAPTER_ID') || '')] || {};
    const fromPage = own[key];
    if (fromPage !== undefined && fromPage !== null && String(fromPage).trim() !== '') {
        return String(fromPage).trim();
    }
    return String(env.get(envName) || '').trim();
}

// Tell the settings page that this adapter exists and which fields it has.
// Called on every run; writes at most once a minute.
function registerAdapter(reader, fields) {
    const id = String(env.get('ADAPTER_ID') || '').trim();
    if (!id) return;
    const all = global.get('energyAdapters') || {};
    const registry = all.registry || {};
    const now = Date.now();
    const known = registry[id];
    if (known && known.reader === reader && now - (known.lastSeen || 0) < 60000) return;
    registry[id] = {
        reader: reader,
        fields: fields,
        lastSeen: now,
        defaults: { siteId: String(env.get('SITE_ID') || ''), meterId: String(env.get('METER_ID') || ''), deviceUrl: String(env.get('DEVICE_URL') || '') }
    };
    all.registry = registry;
    global.set('energyAdapters', all);
}
