#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Fred de Borst and contributors
# See NOTICE.md for additional terms.
"""Validate all expected fixtures against their schemas.

  fixtures/meterreading/**/*.json  against contracts/meterreading/v1.schema.json
  fixtures/kinheim-v0/**/*.json    (payload) against targets/kinheim-v0/schema.json

Expected MeterReading fixtures may leave out "timestamp" when the reader
uses the time of reading; it is filled in before validation.

Usage: python3 scripts/validate_fixtures.py   (needs: pip install jsonschema)
"""
import json
import pathlib
import sys

import jsonschema

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKS = [
    ("fixtures/meterreading", "contracts/meterreading/v1.schema.json", lambda d: {"timestamp": "2025-12-08T10:35:00Z", **d}),
    ("fixtures/kinheim-v0", "targets/kinheim-v0/schema.json", lambda d: d["payload"]),
]

failed = 0
for folder, schema_path, select in CHECKS:
    schema = json.loads((ROOT / schema_path).read_text())
    files = sorted((ROOT / folder).rglob("*.json"))
    if not files:
        print(f"no fixtures in {folder}")
        failed += 1
    for f in files:
        try:
            jsonschema.validate(select(json.loads(f.read_text())), schema)
            print(f"ok    {f.relative_to(ROOT)}")
        except jsonschema.ValidationError as err:
            print(f"FAIL  {f.relative_to(ROOT)}: {err.message}")
            failed += 1

sys.exit(1 if failed else 0)
