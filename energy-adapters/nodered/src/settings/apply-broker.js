// SPDX-License-Identifier: AGPL-3.0-only
// SPDX-FileCopyrightText: 2026 Fred de Borst and contributors
// See NOTICE.md for additional terms.
// ============================================================
// Settings · apply the saved broker settings after (re)start
// ------------------------------------------------------------
// Triggered once, a few seconds after deploy or Node-RED start. If
// broker settings were saved on the settings page, the shared broker
// node "HiveMQ-Kinheim" is reconnected with them. Without saved
// settings, nothing happens and the broker node's own settings apply.
// ============================================================

const broker = (global.get('energyAdapters') || {}).broker || {};
if (!broker.host) {
    node.status({ fill: 'grey', shape: 'ring', text: 'using the broker node settings' });
    return null;
}

const control = { action: 'connect', broker: { broker: broker.host, usetls: broker.tls !== false, force: true } };
if (broker.port) control.broker.port = broker.port;
if (broker.username) control.broker.username = broker.username;
if (broker.password) control.broker.password = broker.password;
if (broker.clientid) control.broker.clientid = broker.clientid;

node.status({ fill: 'green', shape: 'dot', text: 'connecting to ' + broker.host });
return control;
