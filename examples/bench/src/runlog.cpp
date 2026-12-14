#include "runlog.h"

#include <Arduino.h>
#include <WiFi.h>
#include <esp_heap_caps.h>
#include <stdarg.h>

#include <mutex>

namespace runlog {

using a2e::engine::Snapshot;
using a2e::engine::State;

static constexpr size_t CAP = 1024 * 1024;
static constexpr uint32_t IDLE_STOP_MS = 60000;

static std::recursive_mutex mu;
static char *buf = nullptr;
static size_t cap = 0, len = 0;
static bool on = false, full = false;
static int run_n = 0;
static uint32_t started = 0, max_ms = 0, sampled_at = 0, printed_at = 0, idle_since = 0;
static bool seen_busy = false;

static void put(const char *s, size_t n) {
  if (!buf) return;
  if (len + n > cap) {
    if (!full) {
      full = true;
      char m[40];
      const int k = snprintf(m, sizeof m, "E,%lu,log full\n", (unsigned long)millis());
      if (len + k <= cap) {
        memcpy(buf + len, m, k);
        len += k;
      }
    }
    return;
  }
  memcpy(buf + len, s, n);
  len += n;
}

static void putf(const char *fmt, ...) __attribute__((format(printf, 1, 2)));
static void putf(const char *fmt, ...) {
  char line[200];
  va_list ap;
  va_start(ap, fmt);
  int n = vsnprintf(line, sizeof line, fmt, ap);
  va_end(ap);
  if (n < 0) return;
  if (n >= (int)sizeof line) {
    n = sizeof line - 1;
    line[n - 1] = '\n';
  }
  put(line, n);
}

static void finish(const char *why) {
  putf("E,%lu,stop %s\n", (unsigned long)millis(), why);
  on = false;
  Serial.printf("[run] #%d stopped (%s)\n", run_n, why);
}

int start(const std::string &tag, uint32_t max_s) {
  std::lock_guard<std::recursive_mutex> g(mu);
  if (on) finish("new run");
  if (!buf) {
    cap = CAP;
    buf = (char *)heap_caps_malloc(cap, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    if (!buf) {
      cap = 16 * 1024;
      buf = (char *)malloc(cap);
    }
    if (!buf) cap = 0;
  }
  len = 0;
  full = false;
  run_n++;
  started = millis();
  sampled_at = printed_at = 0;
  max_ms = (max_s ? max_s : 7200) * 1000u;
  seen_busy = false;
  idle_since = 0;
  on = true;
  std::string t = tag.substr(0, 60);
  for (char &c : t)
    if (c == ',' || c == '\n' || c == '\r') c = ' ';
  putf("# a2e bench run %d tag=%s start_ms=%lu\n", run_n, t.c_str(), (unsigned long)started);
  putf("# S,ms,down,up,heap_free,heap_min,psram_free,rssi,wifi\n# T,ms,gid,state,done,total,peers,down,up\n# E,ms,text\n");
  Serial.printf("[run] #%d started\n", run_n);
  return run_n;
}

void stop() {
  std::lock_guard<std::recursive_mutex> g(mu);
  if (on) finish("asked");
}

bool active() { return on; }

static const char *state_of(State s) {
  switch (s) {
    case State::Metadata: return "metadata";
    case State::Downloading: return "downloading";
    case State::Waiting: return "waiting";
    case State::Paused: return "paused";
    case State::Seeding: return "seeding";
    case State::Done: return "done";
    case State::Error: return "error";
  }
  return "?";
}

void sample(const Snapshot &s) {
  if (!on) return;
  const uint32_t now = millis();
  if (sampled_at && now - sampled_at < 950) return;
  // Read outside the lock: RSSI asks the Wi-Fi driver.
  const bool up = WiFi.isConnected();
  const int rssi = up ? WiFi.RSSI() : 0;
  const size_t hf = heap_caps_get_free_size(MALLOC_CAP_INTERNAL), hm = heap_caps_get_minimum_free_size(MALLOC_CAP_INTERNAL),
               pf = heap_caps_get_free_size(MALLOC_CAP_SPIRAM);
  std::lock_guard<std::recursive_mutex> g(mu);
  if (!on) return;
  sampled_at = now;
  putf("S,%lu,%d,%d,%u,%u,%u,%d,%d\n", (unsigned long)now, s.down, s.up, (unsigned)hf, (unsigned)hm, (unsigned)pf, rssi, (int)up);
  bool busy = false;
  int peers = 0;
  for (const auto &t : s.list) {
    if (t.state == State::Done || t.state == State::Error || t.state == State::Paused) continue;
    if (t.state == State::Metadata || t.state == State::Downloading) busy = true;
    peers += t.peers;
    putf("T,%lu,%s,%s,%lld,%lld,%d,%d,%d\n", (unsigned long)now, t.gid.c_str(), state_of(t.state), (long long)t.done,
         (long long)t.total, t.peers, t.down, t.up);
  }
  if (now - printed_at >= 2000) {
    printed_at = now;
    Serial.printf("[run] t=%lus down %d KB/s up %d KB/s peers %d rssi %d heap %u/%u\n", (unsigned long)((now - started) / 1000),
                  s.down >> 10, s.up >> 10, peers, rssi, (unsigned)hf, (unsigned)hm);
  }
  if (busy) {
    seen_busy = true;
    idle_since = 0;
  } else if (seen_busy && !idle_since) {
    idle_since = now;
  }
  if (now - started >= max_ms) finish("time limit");
  else if (idle_since && now - idle_since >= IDLE_STOP_MS) finish("idle");
}

void event(const char *fmt, ...) {
  if (!on) return;
  char text[160];
  va_list ap;
  va_start(ap, fmt);
  vsnprintf(text, sizeof text, fmt, ap);
  va_end(ap);
  for (char *p = text; *p; p++)
    if (*p == '\n' || *p == '\r') *p = ' ';
  std::lock_guard<std::recursive_mutex> g(mu);
  if (on) putf("E,%lu,%s\n", (unsigned long)millis(), text);
}

bool read(int n, std::string &out) {
  std::lock_guard<std::recursive_mutex> g(mu);
  if (!buf || n != run_n || n <= 0) return false;
  out.assign(buf, len);
  return true;
}

}  // namespace runlog

// aria2's notes (patch 0009): why a peer was dropped, a bad piece, a ban.
// port/stubs.cc has a weak default that does nothing; this one replaces it.
extern "C" void a2_note(const char *fmt, ...) {
  char text[160];
  va_list ap;
  va_start(ap, fmt);
  vsnprintf(text, sizeof text, fmt, ap);
  va_end(ap);
  Serial.printf("[aria2] %s\n", text);
  runlog::event("%s", text);
}
