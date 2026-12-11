// aria2-embedded, the smallest useful program: joins Wi-Fi, mounts the SD card
// (or a RAM disk), starts the engine, and takes torrents from the serial port.
//
//   magnet:?xt=...     adds a magnet link (downloads every file)
//   /sd/x.torrent      adds a .torrent file from the card
//   p <gid> / r <gid>  pauses / resumes
//   x <gid>            removes it, and deletes its files
//   q                  stops the engine cleanly (do it before pulling the power)
#include <Arduino.h>
#include <WiFi.h>

#include "a2e/engine.h"
#include "a2e/ramfs.h"
#include "a2e/sdcard.h"
#include "secrets.h"

using namespace a2e;

static const char *state_name(engine::State s) {
  switch (s) {
    case engine::State::Metadata: return "metadata";
    case engine::State::Downloading: return "downloading";
    case engine::State::Waiting: return "waiting";
    case engine::State::Paused: return "paused";
    case engine::State::Seeding: return "seeding";
    case engine::State::Done: return "done";
    default: return "error";
  }
}

static void print_snapshot() {
  engine::Snapshot s;
  engine::snapshot(s);
  Serial.printf("-- down %d KB/s, up %d KB/s, %llu MB free, %u torrents\n", s.down >> 10, s.up >> 10,
                s.sd_free >> 20, (unsigned)s.list.size());
  for (const auto &t : s.list) {
    const int pct = t.total ? (int)(t.done * 100 / t.total) : 0;
    Serial.printf("   %s %-11s %3d%%  %3d peers  %s", t.gid.c_str(), state_name(t.state), pct, t.peers, t.name.c_str());
    if (t.state == engine::State::Error)  // aria2's exit code: 9 is "disk full"
      Serial.printf("  (error %d%s)", t.error, t.error == 9 ? ": disk full" : "");
    Serial.println();
  }
}

static void command(String line) {
  line.trim();
  if (line.startsWith("magnet:")) engine::add_magnet(line.c_str(), false, false);
  else if (line.startsWith("/")) engine::add_torrent(line.c_str(), false);
  else if (line.startsWith("p ")) engine::pause(line.substring(2).c_str());
  else if (line.startsWith("r ")) engine::resume(line.substring(2).c_str());
  else if (line.startsWith("x ")) engine::remove(line.substring(2).c_str(), true);  // and its files
  else if (line == "q") {
    engine::stop();
    while (!engine::stopped()) delay(50);
    Serial.println("stopped: safe to power off");
  }
}

void setup() {
  Serial.begin(115200);
  delay(1500);

  WiFi.mode(WIFI_STA);
  // Modem sleep stays on (Arduino's default). With it off (-DA2E_WIFI_NO_SLEEP,
  // as ESPTorrent has it), the USB serial output stopped for good once a
  // download got going, in both runs on 2026-12-11, while the download itself
  // carried on (docs/ideas-performance.md, N8). With it on: 593 KB/s.
#ifdef A2E_WIFI_NO_SLEEP
  WiFi.setSleep(false);
#endif
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  Serial.printf("joining %s", WIFI_SSID);
  while (WiFi.status() != WL_CONNECTED) {
    delay(250);
    Serial.print('.');
  }
  Serial.printf(" %s\n", WiFi.localIP().toString().c_str());
  configTime(0, 0, "pool.ntp.org");

  engine::Config cfg;
#ifdef RAM_DISK
  if (ramfs::begin("/sd", RAM_DISK)) {
    cfg.storage.root = "/sd";
    cfg.storage.ram = true;
    cfg.storage.total = [] { return (uint64_t)ramfs::bytes_cap(); };
    cfg.storage.used = [] { return (uint64_t)ramfs::bytes_used(); };
  }
#else
  sdcard::Pins pins{SD_CLK, SD_CMD, SD_D0};
  if (sdcard::mount("/sd", pins)) {
    cfg.storage.root = "/sd";
    cfg.storage.total = sdcard::total;
    cfg.storage.used = sdcard::used;
    cfg.storage.fatfs_drive = sdcard::drive();
  }
#endif
  // Knobs for measuring the ideas in docs/ideas-performance.md, one at a time:
  // PLATFORMIO_BUILD_FLAGS="-DA2E_TASK_CORE=1" pio run -e ... (also A2E_PROFILE,
  // A2_SHA1_MBEDTLS, which the libraries read themselves).
#ifdef A2E_TASK_CORE
  cfg.task_core = A2E_TASK_CORE;  // C1: 1 puts aria2 beside loop(), away from Wi-Fi and lwIP
#endif
#ifdef A2E_MAX_PEERS
  cfg.max_peers = A2E_MAX_PEERS;  // N3
#endif
#ifdef A2E_PEER_SPEED_LIMIT
  cfg.peer_speed_limit = A2E_PEER_SPEED_LIMIT;  // N4, bytes a second
#endif
#ifdef A2E_YIELD_MS
  cfg.yield_ms = A2E_YIELD_MS;  // C2
#endif
  engine::begin(cfg);
  Serial.println("type a magnet link and Enter");
}

void loop() {
  static String line;
  while (Serial.available()) {
    const char c = Serial.read();
    if (c == '\n' || c == '\r') {
      if (line.length()) command(line);
      line = "";
    } else {
      line += c;
    }
  }

  engine::Note n;
  while (engine::poll(n)) {
    if (n.event == engine::Event::Finished) Serial.printf("finished: %s\n", n.gid.c_str());
    if (n.event == engine::Event::AddFailed) Serial.println("could not add that");
  }
  std::string prof;
  if (engine::profile(prof)) Serial.print(prof.c_str());  // built with A2E_PROFILE

  static uint32_t last = 0;
  if (!engine::stopped() && millis() - last > 5000) {  // after q, nothing changes any more
    last = millis();
    print_snapshot();
  }
  delay(20);
}
