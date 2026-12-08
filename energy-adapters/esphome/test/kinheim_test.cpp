// SPDX-License-Identifier: AGPL-3.0-only
// SPDX-FileCopyrightText: 2026 Fred de Borst and contributors
// See NOTICE.md for additional terms.
// Unit tests for esphome/packages/common/kinheim.h, run on a PC from the repository root:
//   g++ -std=c++17 -Wall -I esphome/packages/common esphome/test/kinheim_test.cpp -o /tmp/kh && /tmp/kh fixtures
// The first argument is the shared fixtures folder (default: fixtures).
#include <cassert>
#include <cstdio>
#include <fstream>
#include <regex>
#include <sstream>
#include "kinheim.h"

static std::string read_file(const std::string &path) {
  std::ifstream f(path, std::ios::binary);
  if (!f) {
    std::fprintf(stderr, "cannot read %s\n", path.c_str());
    std::exit(1);
  }
  std::stringstream ss;
  ss << f.rdbuf();
  return ss.str();
}

// Number of a top-level field in an expected-fixture JSON file.
static double json_number(const std::string &json, const std::string &field) {
  const std::regex re("\"" + field + "\"\\s*:\\s*(-?[0-9.]+)");
  std::smatch m;
  if (!std::regex_search(json, m, re)) {
    std::fprintf(stderr, "field %s not in fixture\n", field.c_str());
    std::exit(1);
  }
  return std::stod(m[1]);
}

static const std::string TELEGRAM =
    "/ISK5\\2M550T-1012\r\n\r\n"
    "1-3:0.2.8(50)\r\n"
    "0-0:1.0.0(251208113500W)\r\n"
    "1-0:1.8.1(003012.456*kWh)\r\n"
    "1-0:1.8.2(002789.111*kWh)\r\n"
    "1-0:2.8.1(000512.700*kWh)\r\n"
    "1-0:2.8.2(001204.300*kWh)\r\n"
    "0-0:96.14.0(0002)\r\n"
    "1-0:1.7.0(00.412*kW)\r\n"
    "1-0:2.7.0(00.000*kW)\r\n"
    "1-0:32.7.0(231.4*V)\r\n"
    "1-0:31.7.0(001*A)\r\n"
    "0-1:24.1.0(003)\r\n"
    "0-1:24.2.1(251208113000W)(01532.120*m3)\r\n"
    "!";

static bool near(double a, double b) { return std::fabs(a - b) < 1e-9; }

static bool near(double a, double b);

// The shared DSMR fixtures must give the same values as in every other platform.
static void test_fixtures(const std::string &dir) {
  for (const char *name : {"dsmr5", "dsmr22-no-crc"}) {
    const std::string t = read_file(dir + "/devices/dsmr/" + name + ".txt");
    const std::string want = read_file(dir + "/meterreading/dsmr/" + name + ".json");
    assert(near(kh::obis(t, "1-0:1.8.1", "kWh"), json_number(want, "energyImportT1KWh")));
    assert(near(kh::obis(t, "1-0:1.8.2", "kWh"), json_number(want, "energyImportT2KWh")));
    assert(near(kh::obis(t, "1-0:2.8.1", "kWh"), json_number(want, "energyExportT1KWh")));
    assert(near(kh::obis(t, "1-0:2.8.2", "kWh"), json_number(want, "energyExportT2KWh")));
    assert(near(std::round(kh::obis(t, "1-0:1.7.0", "W")), json_number(want, "powerImportW")));
    assert(near(std::round(kh::obis(t, "1-0:2.7.0", "W")), json_number(want, "powerExportW")));
  }
  const std::string dsmr5 = read_file(dir + "/devices/dsmr/dsmr5.txt");
  assert(near(kh::gas_m3(dsmr5), 1532.12));
  // kinheim-v0 timestamp format for the fixture's boundary
  const std::string msg = read_file(dir + "/kinheim-v0/dsmr/dsmr5.json");
  assert(msg.find("\"" + kh::epoch_ns_string(1765190100) + "\"") != std::string::npos);
  std::puts("kinheim.h: shared fixtures passed");
}

int main(int argc, char **argv) {
  test_fixtures(argc > 1 ? argv[1] : "fixtures");

  // Meter readings keep full precision (double, not float).
  assert(near(kh::obis(TELEGRAM, "1-0:1.8.1", "kWh"), 3012.456));
  assert(near(kh::obis(TELEGRAM, "1-0:2.8.2", "kWh"), 1204.3));
  // kW -> W
  assert(near(kh::obis(TELEGRAM, "1-0:1.7.0", "W"), 412));
  assert(near(kh::obis(TELEGRAM, "1-0:32.7.0", "V"), 231.4));
  assert(near(kh::obis(TELEGRAM, "1-0:31.7.0", "A"), 1));
  // plain number
  assert(near(kh::obis(TELEGRAM, "0-0:96.14.0", ""), 2));
  // missing object and wrong unit give NAN
  assert(std::isnan(kh::obis(TELEGRAM, "1-0:1.8.3", "kWh")));
  assert(std::isnan(kh::obis(TELEGRAM, "1-0:32.7.0", "kWh")));
  // "1-0:1.8.1" must not match inside "1-0:1.8.10" or similar: lines are matched from the line start
  assert(std::isnan(kh::obis("/X\r\n\r\n11-0:1.8.1(5*kWh)\r\n!", "1-0:1.8.1", "kWh")));
  // gas from the M-Bus channel with device type 3
  assert(near(kh::gas_m3(TELEGRAM), 1532.12));
  assert(std::isnan(kh::gas_m3("/X\r\n\r\n1-0:1.8.1(1*kWh)\r\n!")));
  // large meter reading keeps its last decimal
  assert(near(kh::round3(kh::obis("/X\r\n\r\n1-0:1.8.1(123456.789*kWh)\r\n!", "1-0:1.8.1", "kWh")), 123456.789));

  // interval boundaries (5 min = 300 s); 1765190100 = 2025-12-08 10:35:00 UTC
  uint32_t last = 0;
  assert(kh::new_boundary(1765190050, 5, last) == 0);           // halfway an interval at start: wait
  assert(kh::new_boundary(1765190100, 5, last) == 1765190100);  // boundary reached
  assert(kh::new_boundary(1765190101, 5, last) == 0);           // only once
  assert(kh::new_boundary(1765190400 + 10, 5, last) == 1765190400);  // next one, 10 s late is fine
  assert(kh::new_boundary(100, 5, last) == 0);                  // clock not set yet

  assert(kh::epoch_ns_string(1765190100) == "1765190100000000000");
  assert(kh::epoch_ns_string(1765190100).size() == 19);

  std::puts("kinheim.h: all tests passed");
  return 0;
}
