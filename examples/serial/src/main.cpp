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

#ifdef A2E_UDP_LOG
#include <WiFiUdp.h>
#endif
#ifdef A2E_TCP_SINK
#include <lwip/sockets.h>
#endif

using namespace a2e;

#ifdef A2E_UDP_LOG
// Benchmarks: what loop() prints also goes by UDP to whoever last sent a packet
// to port A2E_UDP_LOG, and lines received there are commands. The USB serial
// output has stopped for good mid-download on some runs (docs/ideas-performance.md),
// so a benchmark reads the board over Wi-Fi instead. Off by default: anyone on
// the network could send commands, including removing a torrent and its files.
static WiFiUDP udp;
static IPAddress udp_peer;
static uint16_t udp_port = 0;
static uint32_t udp_failed = 0;  // sends that failed, reported on serial
class Tee : public Print {
  std::string line_;
public:
  size_t write(uint8_t c) override {
    Serial.write(c);
    line_ += (char)c;
    if (c == '\n' || line_.size() >= 1024) {
      if (udp_port) {
        udp.beginPacket(udp_peer, udp_port);
        udp.write((const uint8_t *)line_.data(), line_.size());
        if (!udp.endPacket()) ++udp_failed;
      }
      line_.clear();
    }
    return 1;
  }
};
static Tee out;
#else
static Print &out = Serial;
#endif

#ifdef A2E_TCP_SINK
// Measures the Wi-Fi ceiling (docs/ideas-performance.md, P2): accepts TCP
// connections on port A2E_TCP_SINK, one at a time, and throws away what it
// reads, so a computer can send as fast as the link goes (tools/wifi_sink_send.py).
// loop() reports the rate with each status line. Off by default.
static volatile uint32_t sink_bytes = 0;
static void sink_task(void *) {
  const int ls = socket(AF_INET, SOCK_STREAM, 0);
  sockaddr_in a = {};
  a.sin_family = AF_INET;
  a.sin_port = htons(A2E_TCP_SINK);
  a.sin_addr.s_addr = htonl(INADDR_ANY);
  if (ls < 0 || bind(ls, (sockaddr *)&a, sizeof a) || listen(ls, 1)) {
    Serial.println("[sink] could not listen");
    vTaskDelete(nullptr);
  }
  static uint8_t buf[4096];
  for (;;) {
    const int c = accept(ls, nullptr, nullptr);
    if (c < 0) continue;
    int n;
    while ((n = recv(c, buf, sizeof buf, 0)) > 0) sink_bytes += n;
    close(c);
  }
}
#endif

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
  out.printf("-- down %d KB/s, up %d KB/s, %llu MB free, %u torrents\n", s.down >> 10, s.up >> 10,
                s.sd_free >> 20, (unsigned)s.list.size());
  for (const auto &t : s.list) {
    const int pct = t.total ? (int)(t.done * 100 / t.total) : 0;
    out.printf("   %s %-11s %3d%%  %3d peers  %s", t.gid.c_str(), state_name(t.state), pct, t.peers, t.name.c_str());
    if (t.state == engine::State::Error)  // aria2's exit code: 9 is "disk full"
      out.printf("  (error %d%s)", t.error, t.error == 9 ? ": disk full" : "");
    out.println();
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
    out.println("stopped: safe to power off");
  }
}

void setup() {
  Serial.begin(115200);
  // Never wait on USB serial: on some runs the host stops draining it mid-download
  // (docs/ideas-performance.md), and each write then blocked for up to 2 s,
  // stalling loop() and any task that logs. Output is dropped instead.
  Serial.setTxTimeoutMs(0);
  delay(1500);

  WiFi.mode(WIFI_STA);
  // Modem sleep stays on (Arduino's default); -DA2E_WIFI_NO_SLEEP turns it off,
  // as ESPTorrent has it. With it off the USB serial output stopped in 2 of 2
  // runs, but it also stopped with it on (docs/ideas-performance.md, N8).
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
  // C1: aria2 on core 1, beside loop() and away from Wi-Fi and lwIP on core 0:
  // 754 KB/s against 616 on core 0, same day (docs/ideas-performance.md).
  // The library's default stays 0: ESPTorrent's screen runs on core 1.
#ifdef A2E_TASK_CORE
  cfg.task_core = A2E_TASK_CORE;
#else
  cfg.task_core = 1;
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
#ifdef A2E_TCP_SINK
  xTaskCreatePinnedToCore(sink_task, "sink", 4096, nullptr, 2, nullptr, 1);
  Serial.printf("tcp sink on port %d\n", A2E_TCP_SINK);
#endif
#ifdef A2E_UDP_LOG
  udp.begin(A2E_UDP_LOG);
  Serial.printf("udp log on port %d\n", A2E_UDP_LOG);
#endif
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

#ifdef A2E_UDP_LOG
  while (int len = udp.parsePacket()) {
    udp_peer = udp.remoteIP();
    udp_port = udp.remotePort();
    std::string pkt(len, '\0');
    udp.read((uint8_t *)&pkt[0], len);
    size_t at = 0, nl;
    while ((nl = pkt.find('\n', at)) != std::string::npos) {
      if (nl > at) command(String(pkt.substr(at, nl - at).c_str()));
      at = nl + 1;
    }
    if (at < pkt.size()) command(String(pkt.substr(at).c_str()));
  }
#endif

  engine::Note n;
  while (engine::poll(n)) {
    if (n.event == engine::Event::Finished) out.printf("finished: %s\n", n.gid.c_str());
    if (n.event == engine::Event::AddFailed) out.println("could not add that");
  }
  std::string prof;
  if (engine::profile(prof)) out.print(prof.c_str());  // built with A2E_PROFILE

  static uint32_t last = 0;
  if (!engine::stopped() && millis() - last > 5000) {  // after q, nothing changes any more
#ifdef A2E_TCP_SINK
    static uint32_t sink_last = 0, sink_ms = 0;
    const uint32_t b = sink_bytes, ms = millis();
    if (b != sink_last)
      out.printf("[sink] %u KB/s, RSSI %d dBm\n", (unsigned)((uint64_t)(b - sink_last) * 1000 / (ms - sink_ms) >> 10),
                 (int)WiFi.RSSI());
    sink_last = b;
    sink_ms = ms;
#endif
    last = millis();
    print_snapshot();
#ifdef A2E_UDP_LOG
    static uint32_t reported = 0;
    if (udp_failed != reported) {
      reported = udp_failed;
      Serial.printf("[udp] %u sends failed\n", (unsigned)udp_failed);
    }
#endif
  }
  delay(20);
}
