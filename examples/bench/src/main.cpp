// aria2-embedded under test: the firmware tools/swarm/swarm.py `bench` drives
// over USB serial, to measure the engine against the local swarm on the LAN.
//
// It is examples/serial plus:
//   - a run log (runlog.h) fed by the engine's hooks (Config::on_event,
//     on_snapshot) and by aria2's own notes (a2_note, patch 0009)
//   - a link watchdog (net.h): pings the gateway, rejoins a link that went
//     quiet, and bumps a2_net_epoch() so aria2 announces at once (patch 0010)
//   - the commands bench sends, one per line:
//       j                  the snapshot as JSON: "[state] {...}"
//       A<do> <gid>        do = skip (the file picker), delete, pause, resume: "[act] ..."
//       R1 <max s> <tag>   starts the run log: "[runlog] n=<n> ms=<millis>"
//       R0                 stops it: "[runlog] stopped"
//       L<n>               run n's lines, between "[runlog-begin n]" and "[runlog-end n]"
//       w                  drops the Wi-Fi link, as a bad access point would; it rejoins by itself
// The examples/serial commands work too: a magnet link, a .torrent path on the
// card, p/r/x <gid>, q.
#include <Arduino.h>
#include <WiFi.h>

#include <algorithm>
#include <string>

#include "a2e/engine.h"
#include "a2e/ramfs.h"
#include "a2e/sdcard.h"
#include "net.h"
#include "runlog.h"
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

// Long output over USB serial: Serial.setTxTimeoutMs(0) below drops what does
// not fit in the transmit buffer, so wait for room (up to a second) between pieces.
static void serial_put(const char *p, size_t n) {
  const uint32_t t0 = millis();
  while (n && millis() - t0 < 1000) {
    const int room = Serial.availableForWrite();
    if (room <= 0) {
      delay(1);
      continue;
    }
    const size_t k = Serial.write((const uint8_t *)p, std::min<size_t>(n, room));
    p += k;
    n -= k;
  }
}

static void json_str(std::string &o, const std::string &s) {
  o += '"';
  for (const char c : s) {
    if (c == '"' || c == '\\') {
      o += '\\';
      o += c;
    } else if ((unsigned char)c < 0x20) {
      char b[8];
      snprintf(b, sizeof b, "\\u%04x", c);
      o += b;
    } else {
      o += c;
    }
  }
  o += '"';
}

// What bench reads: {"down":..,"up":..,"sd":..,"ram":..,"ip":"..","list":[{"gid","name","state",
// "done","total","peers","down","up","choosing"},...]}
static void state_json(std::string &o) {
  engine::Snapshot s;
  engine::snapshot(s);
  char b[160];
  snprintf(b, sizeof b, "{\"down\":%d,\"up\":%d,\"sd\":%s,\"ram\":%s,\"ip\":\"%s\",\"list\":[", s.down, s.up,
           s.sd ? "true" : "false", s.ram ? "true" : "false", WiFi.localIP().toString().c_str());
  o = b;
  bool first = true;
  for (const auto &t : s.list) {
    if (!first) o += ',';
    first = false;
    o += "{\"gid\":";
    json_str(o, t.gid);
    o += ",\"name\":";
    json_str(o, t.name);
    snprintf(b, sizeof b, ",\"state\":\"%s\",\"done\":%lld,\"total\":%lld,\"peers\":%d,\"down\":%d,\"up\":%d,\"choosing\":%s}",
             state_name(t.state), (long long)t.done, (long long)t.total, t.peers, t.down, t.up, t.choosing ? "true" : "false");
    o += b;
  }
  o += "]}";
}

static void print_snapshot() {
  engine::Snapshot s;
  engine::snapshot(s);
  Serial.printf("-- down %d KB/s, up %d KB/s, %llu MB free, %u torrents\n", s.down >> 10, s.up >> 10,
                s.sd_free >> 20, (unsigned)s.list.size());
  for (const auto &t : s.list) {
    const int pct = t.total ? (int)(t.done * 100 / t.total) : 0;
    Serial.printf("   %s %-11s %3d%%  %3d peers  %s\n", t.gid.c_str(), state_name(t.state), pct, t.peers, t.name.c_str());
  }
}

static void command(String line) {
  line.trim();
  const char *l = line.c_str();
  const size_t n = line.length();
  if (line.startsWith("magnet:")) engine::add_magnet(l, false, false);
  else if (line.startsWith("/")) engine::add_torrent(l, false);
  else if (line == "j") {
    std::string o;
    state_json(o);
    o.insert(0, "[state] ");
    o += '\n';
    serial_put(o.data(), o.size());
  } else if (n > 2 && l[0] == 'A') {
    char what[12] = "", gid[20] = "";
    if (sscanf(l + 1, "%11s %19s", what, gid) == 2) {
      if (!strcmp(what, "skip")) engine::skip_picking(gid);
      else if (!strcmp(what, "delete")) engine::remove(gid, true);
      else if (!strcmp(what, "pause")) engine::pause(gid);
      else if (!strcmp(what, "resume")) engine::resume(gid);
      Serial.printf("[act] %s %s\n", what, gid);
    }
  } else if (n >= 2 && l[0] == 'R') {
    if (l[1] == '1') {
      unsigned max_s = 7200;
      char tag[64] = "";
      sscanf(l + 2, "%u %63[^\n]", &max_s, tag);
      const int k = runlog::start(tag, max_s);
      Serial.printf("[runlog] n=%d ms=%lu\n", k, (unsigned long)millis());
    } else {
      runlog::stop();
      Serial.println("[runlog] stopped");
    }
  } else if (n > 1 && l[0] == 'L') {
    const int k = atoi(l + 1);
    std::string text;
    if (!runlog::read(k, text)) Serial.printf("[runlog-none %d]\n", k);
    else {
      Serial.printf("[runlog-begin %d]\n", k);
      serial_put(text.data(), text.size());
      Serial.printf("[runlog-end %d]\n", k);
    }
  } else if (line == "w") {
    Serial.println("[net] dropping the link");
    net::drop();
  } else if (line.startsWith("p ")) engine::pause(l + 2);
  else if (line.startsWith("r ")) engine::resume(l + 2);
  else if (line.startsWith("x ")) engine::remove(l + 2, true);
  else if (line == "q") {
    engine::stop();
    while (!engine::stopped()) delay(50);
    Serial.println("stopped: safe to power off");
  }
}

void setup() {
  Serial.begin(115200);
  // Never wait on USB serial (see examples/serial): output that does not fit
  // is dropped, except the long answers, which go through serial_put().
  Serial.setTxTimeoutMs(0);
  delay(1500);

  net::begin(WIFI_SSID, WIFI_PASSWORD);
  configTime(0, 0, "pool.ntp.org");

  engine::Config cfg;
  cfg.task_core = 1;  // as examples/serial: ~20% faster (docs/optimisations.md)
  cfg.on_event = [](const char *text) { runlog::event("%s", text); };
  cfg.on_snapshot = runlog::sample;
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
  engine::begin(cfg);
  Serial.println("ready for swarm.py bench (or type a magnet link and Enter)");
}

void loop() {
  static String line;
  while (Serial.available()) {
    const char c = Serial.read();
    if (c == '\n' || c == '\r') {
      if (line.length()) command(line);
      line = "";
    } else if (line.length() < 2048) {
      line += c;
    }
  }

  net::tick();

  engine::Note n;
  while (engine::poll(n)) {
    if (n.event == engine::Event::Finished) Serial.printf("finished: %s\n", n.gid.c_str());
    if (n.event == engine::Event::AddFailed) Serial.println("could not add that");
  }

  // The run log prints its own line every 2 s while it is on.
  static uint32_t last = 0;
  if (!engine::stopped() && !runlog::active() && millis() - last > 5000) {
    last = millis();
    print_snapshot();
  }
  delay(20);
}
