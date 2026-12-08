# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Fred de Borst and contributors
# See NOTICE.md for additional terms.
"""Energy adapters: readers turn device data into a MeterReading, writers publish it.

Package layout (same as the Node-RED and ESPHome variants):

    contract/   MeterReading
    parsers/    shared device-format parsers (dsmr)
    readers/    device -> MeterReading
    writers/    MeterReading -> target
    adapters/   wiring and the command-line runner
"""

__version__ = "0.2.0"
