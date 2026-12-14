// The run log: the board's own record of a test run, one line a second, so a
// dropped Wi-Fi link or a slow poll from the Mac leaves no gap in it.
// tools/swarm/swarm.py `bench` starts and stops it (serial R1/R0) and fetches
// it at the end (L<n>).
//
// CSV, one record type per line:
//   S,ms,down,up,heap_free,heap_min,psram_free,rssi,wifi   every second
//   T,ms,gid,state,done,total,peers,down,up                 every second, each active torrent
//   E,ms,text                                               an event (Wi-Fi, a command, an aria2 event or note)
// ms is millis(). The lines stay in PSRAM, up to 1 MB (over two hours); only
// the latest run is kept.
#pragma once

#include <stdint.h>

#include <string>

#include "a2e/engine.h"

namespace runlog {

// Starts a new run; gives its number. It stops by itself after max_s seconds, or
// 60 s after the last torrent stopped downloading.
int start(const std::string &tag, uint32_t max_s);
void stop();
bool active();

// Config::on_snapshot (the aria2 task); samples at most once a second.
void sample(const a2e::engine::Snapshot &s);
// From any task. Only logged while a run is on.
void event(const char *fmt, ...) __attribute__((format(printf, 1, 2)));

// Run n's lines so far. False if run n is not the latest one.
bool read(int n, std::string &out);

}  // namespace runlog
