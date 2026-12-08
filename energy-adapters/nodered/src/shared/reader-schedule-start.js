// SPDX-License-Identifier: AGPL-3.0-only
// SPDX-FileCopyrightText: 2026 Fred de Borst and contributors
// See NOTICE.md for additional terms.
// ============================================================
// __READER__ · Schedule (runs once when the flow starts)
// ------------------------------------------------------------
// Starts the automatic polling clock.
//
// - INTERVAL_MIN sets how many minutes there are between readings.
//   The clock is aligned to wall-clock time: with 5 minutes it fires
//   at :00, :05, :10 and so on. This matches the cron setting
//   "*/5 0-23 * * *" used by the original flows.
// - READ_ON_START = true reads once right after a deploy, like
//   "inject once" did in the original flows.
//
// Note: alignment is calculated from midnight UTC. For intervals that
// divide an hour evenly (1, 2, 5, 10, 15, 30, 60) this is identical
// to local clock time in the Netherlands.
// ============================================================

const intervalMin = Number(env.get('INTERVAL_MIN'));
const readOnStart = env.get('READ_ON_START') === true || env.get('READ_ON_START') === 'true';

if (!Number.isFinite(intervalMin) || intervalMin <= 0) {
    node.error('INTERVAL_MIN must be a positive number, got: ' + env.get('INTERVAL_MIN'));
    node.status({ fill: 'red', shape: 'ring', text: 'invalid interval' });
    return;
}

const intervalMs = intervalMin * 60 * 1000;

// Send a "start reading" message to the next node.
// The "On Message" code of this node then fills in msg.url.
function startReading() {
    node.send({ payload: 'schedule', tick: true });
}

// Schedule the next reading exactly on the next multiple of the interval.
function scheduleNext() {
    const now = Date.now();
    const waitMs = intervalMs - (now % intervalMs);
    const timer = setTimeout(() => {
        startReading();
        scheduleNext();
    }, waitMs);
    context.set('timer', timer);
}

if (readOnStart) {
    // Short delay so the rest of the flow is ready first.
    context.set('startTimer', setTimeout(startReading, 100));
}
scheduleNext();
