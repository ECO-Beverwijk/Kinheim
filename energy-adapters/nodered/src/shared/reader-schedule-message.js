// SPDX-License-Identifier: AGPL-3.0-only
// SPDX-FileCopyrightText: 2026 Fred de Borst and contributors
// See NOTICE.md for additional terms.
// ============================================================
// __READER__ · Step 1: prepare the request
// ------------------------------------------------------------
// A message arrives here in one of two ways:
//   1. automatically from the clock (see the "On Start" tab);
//   2. manually through the subflow input, e.g. an inject node
//      for testing.
// Either way this node only sets the URL. The HTTP request itself
// is done by the next node.
//
// Endpoint: __ENDPOINT__
// ============================================================

// Show this adapter on the settings page, also before it has an address.
registerAdapter('__READER__', ['deviceUrl', 'siteId', 'meterId']);

// Device address: from the settings page, else the subflow setting DEVICE_URL.
// (adapterSetting comes from shared/settings.js, placed above by build.py.)
const baseUrl = adapterSetting('deviceUrl', 'DEVICE_URL').replace(/\/+$/, '');

if (!baseUrl) {
    node.error('No device address: set it on the settings page or in DEVICE_URL');
    node.status({ fill: 'red', shape: 'ring', text: 'no device address' });
    return null;
}

// Pass on only what the http request node needs.
return { url: baseUrl + '__ENDPOINT__' };
