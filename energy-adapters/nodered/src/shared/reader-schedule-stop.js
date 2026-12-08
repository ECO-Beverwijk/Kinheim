// SPDX-License-Identifier: AGPL-3.0-only
// SPDX-FileCopyrightText: 2026 Fred de Borst and contributors
// See NOTICE.md for additional terms.
// ============================================================
// __READER__ · Stop the schedule
// ------------------------------------------------------------
// Runs on redeploy or when Node-RED stops. Clears the clock so
// two clocks can never run at the same time.
// ============================================================
clearTimeout(context.get('timer'));
clearTimeout(context.get('startTimer'));
