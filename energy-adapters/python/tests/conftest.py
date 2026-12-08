# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Fred de Borst and contributors
# See NOTICE.md for additional terms.
"""Shared test helpers: paths to the repository-wide fixtures."""

import json
import pathlib

import pytest

FIXTURES = pathlib.Path(__file__).resolve().parents[2] / "fixtures"


@pytest.fixture
def fixture_text():
    # Bytes, not read_text(): keep the \r\n line ends, the DSMR CRC depends on them.
    return lambda rel: (FIXTURES / rel).read_bytes().decode("latin-1")


@pytest.fixture
def fixture_json():
    return lambda rel: json.loads((FIXTURES / rel).read_text(encoding="utf-8"))
