// SPDX-License-Identifier: AGPL-3.0-only
// SPDX-FileCopyrightText: 2026 Fred de Borst and contributors
// See NOTICE.md for additional terms.
// ============================================================
// kinheim.h · shared C++ helpers for the ESPHome energy adapters
// ------------------------------------------------------------
// Plain C++ with no ESPHome types, so it can also be compiled and
// tested on a PC (see esphome/test/kinheim_test.cpp).
//
// Contents:
//   - DSMR / P1 helpers: read one OBIS value from a telegram
//   - interval helper: detect a new interval boundary
//   - small formatting helpers
// ============================================================
#pragma once

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <string>

namespace kh {

// ---------------- DSMR / P1 ----------------

// Read value number `index` of an OBIS object in a DSMR telegram and
// convert it to the wanted unit. Returns NAN if the object is missing,
// not a number, or in a unit that cannot be converted.
//
//   obis(t, "1-0:1.8.1", "kWh")      line 1-0:1.8.1(003012.456*kWh)  -> 3012.456
//   obis(t, "1-0:1.7.0", "W")        line 1-0:1.7.0(00.412*kW)       -> 412
//   obis(t, "0-1:24.2.1", "m3", 1)   line 0-1:24.2.1(...)(01532.120*m3) -> 1532.12
//
// wanted_unit: "kWh", "W", "V", "A", "m3", or "" for a plain number.
inline double obis(const std::string &telegram, const char *code, const char *wanted_unit, int index = 0) {
  // Every data line starts right after a line break.
  const std::string key = std::string("\n") + code + "(";
  size_t pos = telegram.find(key);
  if (pos == std::string::npos) return NAN;
  pos += key.size() - 1;  // points at the first "("

  for (int i = 0; i < index; i++) {
    pos = telegram.find('(', pos + 1);
    if (pos == std::string::npos) return NAN;
  }

  const char *start = telegram.c_str() + pos + 1;
  char *end = nullptr;
  const double value = std::strtod(start, &end);
  if (end == start) return NAN;

  // Unit between "*" and ")"; no unit means a plain number.
  std::string unit;
  if (*end == '*') {
    const char *close = std::strchr(end + 1, ')');
    if (close == nullptr) return NAN;
    unit.assign(end + 1, close - end - 1);
  } else if (*end != ')') {
    return NAN;
  }

  const std::string want(wanted_unit);
  if (unit == want) return value;
  if (want == "kWh" && unit == "Wh") return value / 1000.0;
  if (want == "W" && unit == "kW") return value * 1000.0;
  if (want == "m3" && unit == "m\xC2\xB3") return value;  // "m³" in UTF-8
  if (want.empty() && unit.empty()) return value;
  return NAN;  // unknown unit: never guess
}

// Gas meter reading: the M-Bus channel (1..4) whose device type
// (0-n:24.1.0) is 3 = gas. Returns NAN if there is no gas meter.
inline double gas_m3(const std::string &telegram) {
  for (int ch = 1; ch <= 4; ch++) {
    const std::string type_code = "0-" + std::to_string(ch) + ":24.1.0";
    if (obis(telegram, type_code.c_str(), "") == 3) {
      const std::string value_code = "0-" + std::to_string(ch) + ":24.2.1";
      return obis(telegram, value_code.c_str(), "m3", 1);  // value 0 = time, 1 = reading
    }
  }
  return NAN;
}

// ---------------- Readings ----------------

inline bool valid_reading(double v) { return !std::isnan(v) && v >= 0; }

inline double round3(double v) { return std::round(v * 1000.0) / 1000.0; }

// ---------------- Interval boundaries ----------------

// Call this often (e.g. every second) with the current UTC time.
// Returns the boundary time (UTC seconds) once, right after a new
// interval boundary (:00, :05, ...) has passed; otherwise 0.
// `last` remembers the last boundary handled.
//
// A boundary is only returned within `grace_s` seconds after it passed,
// so a device that starts halfway an interval waits for the next one.
inline uint32_t new_boundary(uint32_t now_utc, uint32_t interval_min, uint32_t &last, uint32_t grace_s = 30) {
  if (interval_min == 0 || now_utc < 1600000000u) return 0;  // no valid clock yet
  const uint32_t step = interval_min * 60u;
  const uint32_t boundary = now_utc - (now_utc % step);
  if (boundary == last) return 0;
  last = boundary;
  return (now_utc - boundary) <= grace_s ? boundary : 0;
}

// Nanoseconds since 1970 as a string (19 digits), as the ECO-Kinheim
// production format expects. Exact: seconds followed by nine zeros.
inline std::string epoch_ns_string(uint32_t epoch_s) { return std::to_string(epoch_s) + "000000000"; }

}  // namespace kh
