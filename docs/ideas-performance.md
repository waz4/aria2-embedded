# Performance ideas: what to try next

Ranked ideas for making aria2-embedded faster, smaller and quicker to start,
after the optimisation pass in [optimisations.md](optimisations.md) (226 → 454
KB/s). They come from reading this library, aria2's sources, ESP-IDF 5.5 and
what others publish about ESP32 networking and small BitTorrent clients.

**Mostly not measured yet.** The figures under "Expected gain" are estimates
with their reasoning, so they can be checked. P1, the profile of a 15-minute
run on the board, C1 (aria2 on core 1) and C3 (hardware SHA-1) are the
exceptions: [Measured](#measured-where-the-time-goes-p1-2026-12-11) has P1,
[C1 measured](#measured-aria2-on-core-1-c1-2026-12-11) has C1,
[C3 measured](#measured-sha-1-on-the-accelerator-c3-2026-12-11) has C3,
[N3 measured](#measured-16-peers-n3-2026-12-11) has N3 (16 peers),
[P2 measured](#measured-the-wi-fi-ceiling-p2-2026-12-11) has the Wi-Fi
ceiling, [N7 measured](#measured-64-kb-tcp-window-n7-2026-12-11) has the 64 KB
window, and the [top 10](#top-10) is ranked on them.

**Updated after PR #1 was merged (2026-12-10).** It found and fixed the
connection stalls with `CONFIG_LWIP_L2_TO_L3_COPY=y`, measured on the board.
That was N1 here, so N1 is now done and out of the top 10. N6 (more Wi-Fi RX
buffers) lost its reason and is dropped. PR #1's logging also showed lwIP's 16 TCP
connections all in use in 30 of 146 samples, which moves N2 up. N3, N4 and N7
are less risky now that queued segments no longer hold Wi-Fi buffers. Each
change is marked *After PR #1* below. Code for ten of them is in place, most of it
behind build flags ([In the code](#in-the-code)).

Each idea has:

- **Gain:** what it should change, and roughly how much.
- **Effort:** S (a setting or a few lines), M (a day or less, a small patch), L (several days, a real patch to aria2).
- **Risk:** what could go wrong.
- **Evidence:** the code or source behind it.
- **Measure:** how to check it with the method in [optimisations.md](optimisations.md#how-it-was-measured).

The [top 10](#top-10) is at the end.

## Measured: where the time goes (P1, 2026-12-11)

One 15-minute run of the method below, with `-DA2E_PROFILE` and Wi-Fi modem
sleep on. The build is `examples/serial`, `waveshare_amoled_18_fast`, with
everything in [In the code](#in-the-code) at its default: 32 TCP connections,
no PSRAM test, 64 KB check reads, aria2 on core 0. The network was
`Vodafone-FB5FD1_EXT`, about 6 peers, with Cosmos Laundromat seeding alongside.

**Speed: 593 KB/s over the whole run, 649 over the last 5 minutes** (median
654, lowest 584, highest 688). That's above the 440–507 of 2026-12-09, but on a
different network on a different day, so no single change gets the credit.

Medians over the 55 samples once downloading (lowest–highest in brackets):

| | Median | Range |
|---|---|---|
| aria2 task | **51%** of a core | 22–53 |
| Wi-Fi task | 21% | 7–22 |
| lwIP (`tiT`) | 13% | 4–14 |
| Idle, core 0 | **13%** | 10–65 |
| Idle, core 1 | **99%** | 99 |
| Data received, not yet read by aria2 | 36 KB | 0–189 |
| Out-of-order pbufs | 0 | 0–8 |
| TCP connections (active + TIME_WAIT) | 13 + 3 | up to **25** together |
| Internal heap free, lowest | 194 KB | |
| aria2 passes a second (each with a 1 ms sleep) | 31 | 19–42 |

What it says:

- **Core 0 is nearly full, and core 1 does nothing.** aria2, Wi-Fi and lwIP
  share core 0 and leave it 13% idle, while core 1 sits at 99% idle. Moving
  aria2 to core 1 (C1) is now the most promising single change.
- **The board is now a limit, not just the swarm.** aria2 usually has 36 KB,
  and at times up to 189 KB, received but not yet read. PR #1's evening runs
  had under 1 KB. So peers send faster than aria2 takes the data in, and the
  CPU ideas (C1, C3, then N5 and C4) can pay off.
- **SHA-1 is a large share of aria2's half core.** At 626 KB/s, software
  SHA-1 at ~2.8 MB/s is ~22% of a core, which is close to half of what aria2
  uses. C3 moves that to the hardware engine.
- **C2 is small.** At 31 passes a second, the 1 ms sleeps cost ~3% of the
  time at most.
- **N2 is used.** Up to 25 TCP connections were open at once, active and
  TIME_WAIT together, against the old limit of 16.
- **Memory is not tight.** Internal heap never fell below 194 KB, so the 44 KB
  N5 needs is affordable in `examples/serial`. ESPTorrent's screen leaves
  less.
- No stall, and out-of-order queues stayed at 8 pbufs or fewer: PR #1's fix
  holds at this speed.

**The USB serial output sometimes stops for good during a download.** The
board keeps answering ping; only the serial log goes silent. On 2026-12-11 it
happened in 5 of 11 runs: with modem sleep off (2 of 2) and on, with aria2 on
core 0 and on core 1, with hardware SHA-1 and without, once before the
download had started. Every run on 2026-12-09 (no profiling) finished. So
modem sleep off isn't the cause, and the cause isn't known.

What it does is known: the host stops draining the USB serial, and Arduino's
`HWCDC::write` then waits up to 20 × 100 ms per call before giving up. That
blocked `loop()` (and would block any task that logs). `examples/serial` now
calls `Serial.setTxTimeoutMs(0)`, so output is dropped instead; the two runs
since then didn't freeze, which is too few to say it's gone. For benchmarks,
`-DA2E_UDP_LOG=4950` copies what `loop()` prints to UDP and takes commands from
it, and `tools/bench_serial.py` reads the board that way after boot.
`examples/serial` keeps modem sleep on (Arduino's default);
`-DA2E_WIFI_NO_SLEEP` turns it off.

## Measured: aria2 on core 1 (C1, 2026-12-11)

Two 15-minute runs of the same benchmark on the same day, same network and
swarm (Debian's netinst, ~6 peers), both with `-DA2E_PROFILE`: aria2 on core 1
(`-DA2E_TASK_CORE=1`) first, then on core 0. A core 0 run between them was
lost to the serial freeze above.

| Median over the run | aria2 on core 0 | aria2 on core 1 |
|---|---|---|
| Download, 15-minute mean | 616 KB/s | **754 KB/s** (+22%) |
| Download, last 5 minutes | 705 KB/s | **833 KB/s** (+18%) |
| aria2 task | 47% of core 0 | 74% of core 1 |
| Wi-Fi task / lwIP | 23% / 15% | 33% / 22% |
| Idle, core 0 / core 1 | 12% / 99% | 43% / 24% |
| aria2's time in `run()` | 99% | 97% |
| Received but not yet read by aria2 | 50 KB (max 191) | 52 KB (max 141) |
| Lowest internal heap | 194 KB | 194 KB |

- **C1 works:** about +20%, so `examples/serial` now runs aria2 on core 1 by
  default (`-DA2E_TASK_CORE=0` for the old behaviour). The library's default
  stays core 0, because ESPTorrent's screen runs on core 1.
- **aria2 is still the limit.** It's in `run()` nearly all the time and data
  still waits for it, while core 0 has 43% to spare. C3 (hardware SHA-1) is
  now first.
- Wi-Fi and lwIP use more CPU in the core 1 run (55% against 38%), mostly
  because they carry 22% more data.
- One run each, in one swarm: the gain is clear but its size isn't exact.

## Measured: SHA-1 on the accelerator (C3, 2026-12-11)

Two 15-minute runs, same day and swarm, aria2 on core 1, both with
`-DA2E_PROFILE -DA2E_UDP_LOG=4950`: with `-DA2_SHA1_MBEDTLS` first, then
without. (Three earlier attempts were lost to the serial freeze above.)

| | Software SHA-1 | Hardware SHA-1 |
|---|---|---|
| Download, 15-minute mean | 708 KB/s | 784 KB/s |
| Download, last 5 minutes | 929 KB/s | 950 KB/s |
| aria2 task, median of 15 s windows over 200 KB/s | 72% at 921 KB/s | 71% at 875 KB/s |
| **aria2's CPU per 100 KB/s** | **7.9%** | **8.1%** |

- **No gain.** aria2 uses as much CPU per KB with the accelerator as without,
  so the speed difference is the swarm (another software run the same day sat at
  ~330 KB/s for 7 minutes before jumping to ~900). The build did use it: aria2's
  digest object calls `mbedtls_sha1_*`, and `CONFIG_MBEDTLS_HARDWARE_SHA=y`.
- So SHA-1 isn't the ~22% of a core estimated: either aria2's own SHA-1 is much
  faster than the 2.8 MB/s assumed, or ESP-IDF's hardware path (a lock per
  call, PSRAM input copied for DMA) costs as much as it saves. A timing of both
  on the board would say which; it isn't worth it for downloads.
- `-DA2_SHA1_MBEDTLS` stays opt-in. It may still shorten the integrity check
  when a torrent is seeded again (not measured).
- **CPU per KB** is the better yardstick for CPU ideas: the swarm moves the
  speed by ±50% within a run, but not aria2's cost per KB.

## Measured: 16 peers (N3, 2026-12-11)

Two runs, same day, aria2 on core 1, `-DA2E_PROFILE -DA2E_UDP_LOG=4950`:
`-DA2E_MAX_PEERS=16` first, then the default 8. The 16-peer run's UDP copy
stopped after 4 minutes (the board kept running and the download finished);
its numbers come from the same lines on USB serial, which didn't freeze.

| | 8 peers | 16 peers |
|---|---|---|
| Peers, median | 6 | 12 |
| Download, first 15 minutes | 580 KB/s | **750 KB/s** |
| Download, last 5 of those | 865 KB/s | 869 KB/s |
| Time to full speed | ~7 minutes (330 KB/s for 4 of them) | ~3 minutes |
| aria2's CPU per 100 KB/s | 9.0% | 8.5% |
| TCP connections, median (max), with a second torrent seeding | 13 (19) | 25 (29 of 32) |
| Lowest internal heap | 193 KB | 191 KB |

- **More peers get to full speed sooner, but not higher.** With 16, the run
  didn't sit at ~330 KB/s waiting for fast peers, as 8-peer runs did twice
  today; the whole 750 MB finished in 17 minutes. Once there, both level off
  at ~870 KB/s.
- **Every run today levels off at 870–950 KB/s**, whatever changed: core,
  SHA-1, peers. The aria2 task isn't the limit at that point (core 1 is ~24%
  idle, unread data is low in the 16-peer run: 2 KB median). The limit is
  likely the Wi-Fi link (the board joins through a Vodafone extender) or the
  swarm. [P2](#p2-measure-the-wi-fi-ceiling) would tell. *It did: not the
  link* ([P2 measured](#measured-the-wi-fi-ceiling-p2-2026-12-11)).
- **Sockets are the cost.** 16 peers on two torrents used up to 29 of lwIP's
  32 TCP connections. A third active torrent would run out, so 16 isn't the
  library's default; `examples/serial` keeps 8 for now.

## Measured: the Wi-Fi ceiling (P2, 2026-12-11)

`examples/serial` built with `-DA2E_TCP_SINK=5001` (and the UDP log,
profiling, aria2 on core 1); `tools/wifi_sink_send.py` on the Mac sent for 30
s at a time. The Mac is on Wi-Fi too, through the same network, so each byte
crossed the air at least twice. RSSI at the board: −66 to −70 dBm.

| | From the Mac (one TCP connection) | BitTorrent at the same time | Idle, core 0 / core 1 |
|---|---|---|---|
| Torrents paused, 3 runs | 1249, 1264, 1292 KB/s | – | ~45% / ~73% |
| During a download, 2 runs | 1009, 920 KB/s | ~600 → ~500 KB/s | ~20% / ~28% |

- **The link isn't what stops downloads at ~900 KB/s.** During the download
  the board took ~1.5 MB/s in all, and core 0 still had ~20% to spare.
- **One connection tops out near 1.3 MB/s** with lwIP's 32 KB receive window:
  32 KB per round trip at ~25 ms is ~1.3 MB/s. The window, not the link, set
  the paused figure, so the link does more.
- **So the swarm sets the speed**: how many peers, how fast each one sends,
  and how far away they are. A peer 150 ms away can't send more than ~220 KB/s
  into a 32 KB window. That puts N3 (more peers) and N7 (a 64 KB window) first.
- Wi-Fi and lwIP took ~80% of core 0 at ~1.5 MB/s, so core 0 fills somewhere
  near 1.8 MB/s. N5 and C4 matter from there, not before.
- This run's download got ~600 KB/s from the same Debian swarm that gave
  870–950 earlier: another sign the peers, not the board, set the speed.

## Measured: 64 KB TCP window (N7, 2026-12-11)

Four 15-minute runs, alternating so the swarm's drift hits both sides: 64,
32, 64, 32. Both builds are `examples/serial` with aria2 on core 1, 8 peers,
`-DA2E_PROFILE -DA2E_UDP_LOG=4950`; the 64 KB one is the
`waveshare_amoled_18_fast_wnd64` environment (`idf/sdkconfig.wnd64`: window
65535, receive mailbox 64). No run broke (180 samples each).

| | 64 KB, run 1 | 32 KB, run 1 | 64 KB, run 2 | 32 KB, run 2 |
|---|---|---|---|---|
| Download, 15 minutes | **901 KB/s** | 726 KB/s | **666 KB/s** | 594 KB/s |
| Download, last 5 of those | **923 KB/s** | 791 KB/s | **928 KB/s** | 639 KB/s |
| Download, median over 200 KB/s | **924 KB/s** | 763 KB/s | **908 KB/s** | 628 KB/s |
| aria2's CPU per 100 KB/s | **8.1%** | 9.6% | **8.2%** | 9.9% |
| Core 0 idle, median | 41% | 47% | 42% | 57% |
| Unread data, highest | 233 KB | 111 KB | 271 KB | 104 KB |
| Out-of-order pbufs, highest | 8 | 4 | 8 | 16 |
| Lowest internal heap | 187 KB | 190 KB | 187 KB | 189 KB |
| Peers, median | 6 | 6 | 6 | 6 |

- **64 KB won both pairs**: +21% and +45% at full speed, with the same number
  of peers. Both 64 KB runs levelled off at ~925 KB/s; the 32 KB runs at 790
  and 640. The 32 KB runs today sat below the 870 KB/s of the N3 runs, so
  part of the gap is the swarm, but it went the same way twice.
- **Less CPU per KB**: ~15% less of aria2's time per byte. Fuller windows
  mean fewer, larger reads.
- **It costs little**: 2–3 KB less internal heap at the lowest, and up to
  ~270 KB of data waiting in lwIP (in PSRAM) at peaks, against ~110 KB.
  Out-of-order segments stayed far from PR #1's stall level of 32.
- So N7 is now the default in the fast builds (`idf/sdkconfig.fast`), and
  the `wnd64` environment used for the comparison is gone.

## Where the time goes now (estimates, before P1)

Speed was 440–507 KB/s on two different Wi-Fi networks, in ESPTorrent and in
`examples/serial`. A ceiling that stays put across networks suggests a limit on
the board, not the swarm. Nothing has measured it yet. From the code, at 450
KB/s these use a share of the aria2 task's time:

| Work | Where | Rough cost at 450 KB/s |
|---|---|---|
| SHA-1 of every piece, in software | aria2's own `crypto_hash.cc` (`USE_INTERNAL_MD`) | ~2.8 MB/s on an S3 in software ([Oryx benchmark](https://oryx-embedded.com/benchmark/espressif/crypto-esp32-s3.html)): ~15% of one core |
| SD writes, 16 KB per command, 1-bit bus | `WrDiskCacheEntry::writeToDisk`, in the aria2 task | ~28 commands a second at a few ms each: 10–20% of the task's time blocked |
| Peer pieces landing out of order | `BtPieceMessage::checkPieceHash` reads the piece back to hash it | rare while one peer fills one piece |
| Copies: Wi-Fi buffer → lwIP pbuf → `resbuf_` → message → disk-cache cell → DMA bounce buffer | `L2_TO_L3_COPY` (PR #1), `PeerConnection.cc`, `BtPieceMessage.cc`, SDMMC driver | five copies of 450 KB/s through PSRAM: a few % of a core. PR #1 measured no speed cost from the first one |
| ARC4 when MSE is negotiated | `InternalARC4Encryptor` | ~2% of a core |

The aria2 task also runs on core 0 at priority 2, beside the Wi-Fi task
(priority 23) and lwIP's tcpip task (18), which preempt it. Core 1 only runs
Arduino's `loop()` (`examples/serial`) or the screen (ESPTorrent).

So the first thing worth doing is measuring where the time goes (idea
[P1](#p1-measure-before-tuning)). The rest are ranked on these estimates.

*After PR #1:* its evening runs give one data point. At 125–140 KB/s, aria2
had under 1 KB of unread data on average, so the board was waiting for the
network, not the other way round. That run was limited upstream (weak signal),
so it says nothing about the 450 KB/s ceiling. A morning run with the fix
hasn't been done yet, and that's where P1's numbers matter.

## How to measure

The method in [optimisations.md](optimisations.md#how-it-was-measured) stays:
Debian's netinst magnet, deleted and added again, 15 minutes, polled every 15
s, "last 5 min" and "whole run" in KB/s. Runs vary by about ±30%, so:

- **Alternate A and B** (A, B, A, B) on the same evening, at least two runs each,
  rather than all of A then all of B.
- **Write down the peer count** with each poll: half the ideas below change it,
  and a run with 4 peers can't be compared with one with 12.
- **Add three numbers** to the 15-second poll, where an idea needs them:
  - the internal heap's minimum free (`heap_caps_get_minimum_free_size(MALLOC_CAP_INTERNAL)`);
  - CPU use per task (`vTaskGetRunTimeStats`, needs `CONFIG_FREERTOS_GENERATE_RUN_TIME_STATS`, fast builds only);
  - for ideas about starting, the time from reset to "aria2 up" and to the first 100 KB.
- **Seeding** has no benchmark yet. Idea [U1](#u1-a-seeding-benchmark) adds one.
- **For CPU ideas, compare aria2's CPU per KB** (the `[prof] cpu` line against
  the download speed over the same 15 s), not only the speed: the swarm moves
  the speed by ±50% within one run.

`tools/bench_serial.py` runs the benchmark on `examples/serial` built with
`-DA2E_UDP_LOG=4950` (and `-DA2E_PROFILE`): it resets the board, removes
Debian's netinst and its file, adds the magnet again, and logs every poll.

## P. Profiling

### P1. Measure before tuning

- **What:** a fast-build variant with FreeRTOS run-time stats on, printing CPU
  per task every 15 s, plus timers around four things in the aria2 task: the
  `select()` wait, piece hashing, disk-cache flushes, and the whole `run()` pass.
- **Gain:** none by itself. It says which of the ideas below can pay off. If
  the aria2 task is idle half the time, CPU ideas (C1–C4) won't help and the
  swarm or the network is the limit (N2–N4). If it is busy, they will.
- **Effort:** S–M. Run-time stats are a setting; the timers are a few lines
  in `engine.cpp` and two aria2 call sites, behind a build flag.
- **Risk:** none for normal builds (behind a flag).
- **Evidence:** [ESP-IDF FreeRTOS run-time stats](https://docs.espressif.com/projects/esp-idf/en/latest/esp32s3/api-reference/system/freertos_idf.html).
  *After PR #1:* the stall investigation logged per-second lwIP counters
  (out-of-order pbufs, TCP segments received, unread bytes per socket). That
  logging was temporary and isn't in the repo. Adding it back behind the same
  flag is the cheapest way to tell "board waits on network" from "network
  waits on board".
- **Measure:** one 15-minute run of the current fast build, with the numbers.

### P2. Measure the Wi-Fi ceiling

*Added 2026-12-11*, after every run that day levelled off at 870–950 KB/s.

- **What:** how fast the board can receive over TCP with no BitTorrent in the
  way: a sink on the board (a build flag in `examples/serial` that accepts a
  TCP connection and discards what it reads), fed from a computer on the same
  network (`iperf`-style), with aria2 idle. Then once more during a download.
- **Gain:** none by itself. If the link tops out near 900 KB/s, the download is
  at the ceiling and the ideas left are about getting there sooner (N3) and
  staying there; if it does several MB/s, the swarm or aria2 is the limit.
- **Effort:** S. **Risk:** none (behind a flag).
- **Measure:** KB/s over 30 s, three times, next to the board and where it
  usually sits; RSSI with each.
- *Measured 2026-12-11:* ~1.27 MB/s on one connection with torrents paused
  (the 32 KB window's limit), ~1.5 MB/s in all during a download. Not the link
  ([P2 measured](#measured-the-wi-fi-ceiling-p2-2026-12-11)).

## N. Network: lwIP and Wi-Fi

These need the `*_fast` environments (ESP-IDF built from source), and changes go
in `examples/serial/idf/sdkconfig.fast`.

### N1. Let lwIP free Wi-Fi receive buffers at once (`CONFIG_LWIP_L2_TO_L3_COPY=y`): done in PR #1

*After PR #1:* done and measured. It is in `sdkconfig.fast`, and
[optimisations.md](optimisations.md#fixed-connection-stalls) has the cause and
the runs: no stall in 45 min with it, 3 in 20 min without, and no measurable
speed cost. The mechanism was the one guessed here, but narrower: the Wi-Fi
buffers were held by segments waiting in **out-of-order** queues (32 of them in
every stall), not by data waiting for aria2 to read.

Left to check: a morning run on a quiet network, to see that the fix keeps the
440–507 KB/s. PR #1's runs were at 125–140 KB/s, limited upstream.

### N2. As many TCP connections as sockets (`CONFIG_LWIP_MAX_ACTIVE_TCP=32`)

- **What:** `sdkconfig.fast` raised sockets to 32, but lwIP still allows only
  16 active TCP connections, TIME_WAIT included. lwIP doesn't kill a connection
  of the same priority to make room, so new connections just fail.
- **Gain:** more peers in practice, mostly with two torrents or after a burst
  of reconnects. No gain on the one-torrent benchmark unless peers churn.
  *After PR #1:* its logging found all 16 in use in 30 of 146 samples, with
  one torrent downloading and one seeding. So the limit is reached, not just
  possible.
- **Effort:** S.
- **Risk:** low: a TCP PCB is ~200 bytes.
- **Evidence:** `sdkconfig.waveshare_amoled_18_fast` has `CONFIG_LWIP_MAX_ACTIVE_TCP=16`;
  ESP-IDF's `memp.c`; [optimisations.md, "Also seen"](optimisations.md#fixed-connection-stalls).
- **Measure:** the two-torrent case (one seeding, one downloading): peer count of each.

### N3. More peers per torrent (`bt-max-peers` 8 → 16–24)

- **What:** the engine connects to at most 8 peers per torrent
  (`Config::max_peers`); in the benchmark it had about 6. Desktop clients use
  50–200. Each peer's upload is shared among its own downloaders, so speed
  grows with the number of peers until something on the board runs out.
- **Gain:** possibly the largest of all, if the board is waiting on peers
  rather than on its CPU (P1 says which). 25–50% is plausible on a large swarm;
  none if the board is the limit.
- **Effort:** S: `Config::max_peers`. After N2.
- **Risk:** medium. Each peer costs ~65 KB of PSRAM (`PeerConnection`'s
  receive buffer). 24 peers is ~1.6 MB of PSRAM. *After PR #1:* the Wi-Fi
  buffer risk is gone. Received data is now in lwIP pbufs (PSRAM, at most 8
  out-of-order per connection) and no longer in the 32 Wi-Fi buffers, so more
  peers can't starve the driver the way the stalls did. Socket budget: 32 sockets, minus DHT,
  listening, trackers, the firmware's own.
- **Evidence:** aria2's default is 55 ([aria2c manual](https://aria2.github.io/manual/en/html/aria2c.html#cmdoption-bt-max-peers));
  [Transmission on low-memory routers](https://openwrt.org/docs/guide-user/services/downloading_and_filesharing/transmission)
  settled around 24 peers for full speed with a 2 MB cache.
- **Measure:** the benchmark with 8, 16, 24: speed, peer count, internal heap
  minimum, stalls.
- *Measured 2026-12-11 (16 against 8):* 12 peers instead of 6; full speed
  after ~3 minutes instead of ~7, so 750 KB/s against 580 over 15 minutes; the
  same ~870 KB/s once there. Up to 29 of 32 TCP connections with a second
  torrent seeding ([N3 measured](#measured-16-peers-n3-2026-12-11)).

### N4. Know what `bt-request-peer-speed-limit` does

- **What:** while a torrent downloads slower than this (aria2's default: 50
  KB/s), aria2 opens 5 more connections every 10 seconds **without regard to
  `bt-max-peers`** (`ActivePeerConnectionCommand.cc:98–117`). That happens at
  every start and during every stall: the peer count going from 6 to 8–13 in
  the stalls is probably this. *After PR #1:* confirmed in
  [optimisations.md](optimisations.md#fixed-connection-stalls), where it filled
  lwIP's 16 TCP connections. With the stalls fixed it matters mostly at start
  and on slow swarms.
- **Gain:** setting it on purpose. Two choices:
  - **Lower** (say 10K): fewer connections at start and in a stall, so the
    socket and Wi-Fi buffer budget isn't blown in the moment it is shortest.
  - **Higher** (say 300K): aria2 adds peers whenever speed is below that,
    an automatic version of N3. Needs N2 first.
- **Effort:** S: one option in `engine.cpp`. A cap on total connections
  (`getConnections() < 2 * max_peers`) would be a small aria2 patch.
- **Risk:** low for the lower value; the higher one has N3's risks.
- **Evidence:** aria2's source, above; the [manual](https://aria2.github.io/manual/en/html/aria2c.html#cmdoption-bt-request-peer-speed-limit).
- **Measure:** time to first 250 KB/s, and peer count during the first 5
  minutes.

### N5. Wi-Fi and lwIP code in IRAM (`CONFIG_ESP_WIFI_IRAM_OPT`, `CONFIG_ESP_WIFI_RX_IRAM_OPT`, `CONFIG_LWIP_IRAM_OPTIMIZATION`)

- **What:** Espressif's iperf configuration puts the Wi-Fi and lwIP hot paths
  in IRAM so they don't run from flash through the cache. All three are off in
  the fast build.
- **Gain:** fewer cycles per packet on core 0. It matters only if core 0 is
  busy (P1). 450 KB/s is 3.6 Mbit/s, far below what the radio does, so no gain
  if the CPU is idle. Maybe 5–10% if it isn't.
- **Effort:** S.
- **Risk:** medium: ~44 KB of internal RAM (15 + 16 + 13 KB), the scarcest
  thing on the board; ESPTorrent's screen buffers compete for it.
- **Evidence:** [Wi-Fi performance and power save, "How to improve Wi-Fi performance"](https://docs.espressif.com/projects/esp-idf/en/latest/esp32/api-guides/wifi-driver/wifi-performance-and-power-save.html).
- **Measure:** the benchmark, plus the internal heap minimum and core 0's idle time.

### N6. Try the Wi-Fi RX buffers again: dropped after PR #1

*After PR #1:* the new reason given here was that the stalls pointed at
running out of RX buffers. PR #1 confirmed that and fixed it with
`L2_TO_L3_COPY`, which gives each buffer back as soon as its frame is copied.
The earlier measurement (370 against 372 KB/s) stands, so this goes back to
"not again" unless P1 shows the driver dropping frames with the copy on.

### N7. 64 KB TCP window: done, the default in fast builds

- **What:** 32 KB lets a peer send ~650 KB/s at 50 ms round trip, ~220 KB/s at
  150 ms. lwIP takes up to 65535 without window scaling.
- **Gain:** only for peers far away; nothing for close ones. *After P2:* the
  swarm, not the board or the link, sets the speed now, so far peers may be
  where speed is left. One connection from 25 ms away already hits the 32 KB
  window's ~1.3 MB/s.
- **Effort:** S. **Risk:** low to medium. Before PR #1 this doubled what each
  peer could hold in Wi-Fi buffers. Now it doubles the PSRAM it can hold in
  lwIP pbufs. Do it after N3, if P1 shows far peers.
- **Measure:** the benchmark, and the out-of-order pbuf count PR #1 logged.
- *Measured (2026-12-11):* faster in both of two pairs, +21% and +45% at full
  speed (~925 KB/s against 790 and 640), 15% less CPU per KB, 2–3 KB less
  internal heap ([N7 measured](#measured-64-kb-tcp-window-n7-2026-12-11)).

### N8. Wi-Fi modem sleep off

*Measured 2026-12-11:* with modem sleep off, the USB serial output stopped
for good in both runs. It later stopped once with sleep on too, so sleep off
isn't the only cause (see [Measured](#measured-where-the-time-goes-p1-2026-12-11)).
`examples/serial` stays on Arduino's default. `-DA2E_WIFI_NO_SLEEP` turns
sleep off. Whether sleep off is faster hasn't been measured.

- **What:** Arduino starts Wi-Fi with modem sleep (`WIFI_PS_MIN_MODEM`): the
  radio dozes between beacons, and packets for it wait at the access point.
  ESPTorrent already calls `WiFi.setSleep(false)`; `examples/serial` didn't.
- **Gain:** mostly latency: the first seconds of each connection, DHT replies,
  tracker answers. Small for steady throughput: `examples/serial` with sleep on
  ran as fast as ESPTorrent with it off.
- **Effort:** S. Opt-in: `-DA2E_WIFI_NO_SLEEP` (`examples/serial/src/main.cpp`).
- **Risk:** more power (~100 mA with the radio always on). Not a concern on USB power.
- **Evidence:** [ESP-IDF: Wi-Fi power save](https://docs.espressif.com/projects/esp-idf/en/latest/esp32/api-guides/wifi-driver/wifi-performance-and-power-save.html).
- **Measure:** time from adding the magnet to the first 100 KB.

**Not again:** a block-ack window of 32 (`CONFIG_ESP_WIFI_RX_BA_WIN`) fell to
~150 KB/s and stays at 6. AMPDU is on in both directions already.

## C. CPU

### C1. Run aria2 on core 1

- **What:** `Config::task_core` defaults to 0, where the Wi-Fi task (priority
  23) and lwIP (18) take precedence over aria2 (2). Core 1 is almost idle in
  `examples/serial`. On core 1, aria2's parsing, hashing and disk writes run
  alongside the network stack instead of between its packets.
- **Gain:** if P1 shows the aria2 task busy, 10–30%. If not, nothing.
  *P1:* core 0 is 87% busy (aria2 51%, Wi-Fi 21%, lwIP 13%), core 1 is 99%
  idle, and data waits for aria2. This is now the first thing to try.
  *Measured 2026-12-11:* 754 KB/s on core 1 against 616 on core 0, same day
  (+22%; [C1 measured](#measured-aria2-on-core-1-c1-2026-12-11)). Now the
  default in `examples/serial`; the library's default stays 0.
- **Effort:** S: `cfg.task_core = 1` in the firmware, or the default in `engine.h`.
- **Risk:** low in `examples/serial`. In ESPTorrent the screen runs on core 1,
  so the UI would share it with aria2 (aria2 at priority 2 is above `loop()` at
  1). Also: FreeRTOS's idle-task watchdog checks only core 0 here
  (`CONFIG_ESP_TASK_WDT_CHECK_IDLE_TASK_CPU0`), which makes C2 safer on core 1.
- **Evidence:** `engine.h` (`task_core = 0`), `sdkconfig.arduino`
  (`CONFIG_LWIP_TCPIP_TASK_AFFINITY_CPU0`, `CONFIG_ESP_WIFI_TASK_PINNED_TO_CORE_0`).
- **Measure:** the benchmark with `task_core` 0 and 1, alternating.

### C2. Fewer sleeps in the engine loop

- **What:** the engine calls `vTaskDelay(1)` after every `run()` pass
  (`engine.cpp`). `run(RUN_ONCE)` already blocks in `select()` for up to 1 s
  when nothing is ready, so the delay only costs time when data is waiting.
  It is there for one case: during an integrity check `run()` returns at once,
  and without a sleep the task would starve core 0's idle task and trip the
  watchdog.
- **Gain:** a 1 ms pause after each pass while data comes in. Likely a few %;
  more with more peers.
- **Effort:** S. Sleep only if the task hasn't slept for 50 ms, or only when
  `run()` came back in under 1 ms twice in a row.
- **Risk:** low with the 50 ms rule; the watchdog would say if it's wrong.
- **Evidence:** `DownloadEngine::waitData()` (1 s `select()` timeout),
  patch 0004, `CONFIG_ESP_TASK_WDT_TIMEOUT_S=5`.
- **Measure:** the benchmark; and that an integrity check of a seeded torrent
  doesn't trip the watchdog.

### C3. SHA-1 on the S3's accelerator

- **What:** aria2 hashes each piece with its own software SHA-1. mbedtls's
  SHA-1 in ESP-IDF runs on the S3's SHA engine (`CONFIG_MBEDTLS_HARDWARE_SHA=y`
  in Arduino's build too), and ESP-IDF handles input in PSRAM.
- **Gain:** SHA-1 in software is ~2.8 MB/s on an S3 and ~25 MB/s on its SHA
  engine (Oryx, a different library). At 450 KB/s that is ~15% of a core given
  back. The integrity check when a torrent is seeded again goes from CPU-bound
  (Debian's 750 MB: ~4.5 minutes of hashing) to card-bound (see S2).
- **Effort:** S. **Done, opt-in:** `patches/0007` adds an mbedtls
  SHA-1 to `InternalMessageDigestImpl.cc`, used when building with
  `-DA2_SHA1_MBEDTLS`. Tested on the Mac against Python's SHA-1 with mbedtls in
  software. *Measured 2026-12-11:* no gain on the board, 8.1% of a core per
  100 KB/s against 7.9% in software ([C3 measured](#measured-sha-1-on-the-accelerator-c3-2026-12-11)).
- **Risk:** low. A wrong hash would fail every piece at once ("Bad piece
  hash"), which the first minute shows. The SHA engine is shared with TLS,
  which this build doesn't use.
- **Evidence:** [Oryx crypto benchmark, ESP32-S3](https://oryx-embedded.com/benchmark/espressif/crypto-esp32-s3.html);
  ESP-IDF `components/mbedtls/port/sha/core/sha.c` (copies PSRAM input for DMA when needed).
- **Measure:** the benchmark with and without the flag; and the time to check
  a finished Debian download when it is seeded again (`add_seed`).

### C4. ESP-IDF compiled for speed (`CONFIG_COMPILER_OPTIMIZATION_PERF`)

- **What:** the fast build compiles ESP-IDF (lwIP, Wi-Fi glue, FreeRTOS, FatFs,
  the SD driver) with `-Os`, as Arduino does. aria2 itself is already `-O2`
  (`library.json`).
- **Gain:** a few % on core 0's network work; matters only if P1 shows it busy.
- **Effort:** S. **Risk:** low: a bigger image (there is room: ~2–3 MB of 6.25 MB).
- **Evidence:** `sdkconfig.waveshare_amoled_18_fast` has `CONFIG_COMPILER_OPTIMIZATION_SIZE=y`;
  [ESP-IDF speed optimisation guide](https://docs.espressif.com/projects/esp-idf/en/latest/esp32s3/api-guides/performance/speed.html).
- **Measure:** the benchmark, and the image size.

### C5. A 64 KB data cache for PSRAM

- **What:** everything aria2 allocates is in PSRAM (`psram_new.cpp`), behind
  the S3's 32 KB data cache. `CONFIG_ESP32S3_DATA_CACHE_64KB` doubles it.
- **Gain:** unknown; fewer cache misses in aria2's peer and piece bookkeeping.
  0–10%.
- **Effort:** S (fast builds only). **Risk:** medium: 32 KB less internal RAM.
  The line size must suit octal PSRAM (`CONFIG_ESP32S3_DATA_CACHE_LINE_64B`).
- **Evidence:** [ESP-IDF external RAM guide](https://docs.espressif.com/projects/esp-idf/en/latest/esp32s3/api-guides/external-ram.html)
  (large PSRAM accesses fall back to PSRAM speed past the cache);
  [arduino-esp32#12480](https://github.com/espressif/arduino-esp32/issues/12480) on line size.
- **Measure:** the benchmark, the internal heap minimum.

### C6. In a firmware with a screen: the screen on core 0, aria2 alone on core 1

*Added 2026-12-11. For ESPTorrent, not the library.* The library already has
what it needs (`Config::task_core`, `Config::task_priority`); the change is
where the firmware runs its screen.

- **What:** after C1, aria2 has core 1, but in ESPTorrent so does Arduino's
  `loop()`, which runs the screen (LVGL), buttons, the web page and settings.
  aria2 at priority 2 is above `loop()` at 1 and is busy ~97% of the time, so
  on a shared core the screen gets only the 1 ms sleeps between passes. Move the
  screen to core 0 instead, at priority 1, beside Wi-Fi (23) and lwIP (18):
  either `CONFIG_ARDUINO_RUNNING_CORE=0` (moves all of `loop()`, web page
  included) or a screen task of its own pinned to core 0.
- **Gain:** aria2 keeps all of core 1, as in `examples/serial` (754 KB/s
  after C1). Wi-Fi and lwIP pre-empt the screen, so they shouldn't slow down:
  core 0 was 43% idle at 754 KB/s, and pixels go to the AMOLED by DMA.
- **Effort:** S–M: a sdkconfig line, or a task for LVGL in ESPTorrent.
- **Risk:** medium. The screen is the lowest priority on core 0, so it slows
  as downloads speed up: core 0 would fill at roughly 1.2–1.4 MB/s (estimated
  from C1's run), and then the screen stutters while the download keeps going.
  A display driver that disables interrupts while it works would delay Wi-Fi
  slightly. The screen's frame buffers share PSRAM bandwidth with aria2 on
  either core.
- **Evidence:** C1's run ([C1 measured](#measured-aria2-on-core-1-c1-2026-12-11));
  ESPTorrent's `src/main.cpp` (`lv_timer_handler()` in `loop()`) and
  `src/engine.cpp` (aria2 pinned to core 0 at priority 2).
- **Measure:** in ESPTorrent, the benchmark with two layouts, alternating:
  aria2 on core 1 at priority 1 sharing it with `loop()`, and aria2 alone on
  core 1 with the screen on core 0. Watch how the screen feels during the
  download too, not only the speed.

**Not worth it now:**

- **Zero-copy receive.** Four copies of 450 KB/s through PSRAM cost a few % of
  a core. aria2's message parser would need rewriting for it.
- **PSRAM at 120 MHz.** Espressif lists temperature limits for octal 120 MHz;
  not worth a board that misbehaves when warm.

## S. Storage: SD card and FatFs

### S1. Fast seek on FAT32 cards

- **What:** FatFs seeks by following the file's cluster chain. Going backwards
  it starts from the first cluster. On exFAT with a contiguous file that's a
  loop with no card reads. **On FAT32 it reads the FAT**: a 750 MB file in 32 KB
  clusters is ~24,000 clusters, one FAT sector per 128, so up to ~190 sector
  reads for one backwards seek, ~0.1–0.2 s. aria2 picks pieces in random
  order, so about half its seeks go backwards. FatFs's fast seek keeps the
  cluster map in RAM; for a file made contiguous by `f_expand` that map is 4
  words.
- **Gain:** large on FAT32 cards, nothing on exFAT. The benchmark card is exFAT,
  but SD cards of 32 GB and less come as FAT32.
- **Effort:** M. `FF_USE_FASTSEEK` in `fatfs_exfat/ffconf.h`, and in
  `big_file.cc` build the map (`f_lseek(f, CREATE_LINKMAP)`) once a file is
  full size. A file in fast-seek mode can't grow, so only for full-size files
  (which `file-allocation=trunc` gives).
- **Risk:** medium: FatFs's fast-seek rules (no growing, rebuild the map after
  `f_truncate`).
- **Evidence:** `fatfs_exfat/ff.c`, `f_lseek` (from line 4477) and `get_fat`;
  [FatFs `f_lseek`, fast seek](https://elm-chan.org/fsw/ff/doc/lseek.html).
- **Measure:** the benchmark on the same card formatted FAT32, with and
  without; and a seeding run (U1).

### S2. Bigger reads when checking a torrent

- **What:** aria2 checks a torrent (seeded again, or after a crash) by reading
  4 KB at a time (`IteratableChunkChecksumValidator.cc:130`, `Piece.cc`
  `updateHashWithRead`), each one SD command. 64 KB reads into a PSRAM buffer
  need a quarter of the commands with the DMA bounce buffer of 16 KB.
- **Gain:** the check of a large torrent, with C3: perhaps 2–3× faster.
  Nothing for downloads.
- **Effort:** S: an aria2 patch of a few lines.
- **Risk:** low: a heap buffer instead of a stack array.
- **Measure:** time for `add_seed` on a finished Debian download, before and after.

### S3. Time the slow start of contiguous files

- **What:** `file-allocation=trunc` with `f_expand` made the start slower: 7
  minutes to reach 250 KB/s, against 3–4 without it. Nothing says why yet.
  `f_expand` scans the allocation bitmap for a free run; on a large, nearly
  full card that can take a while, and aria2 waits for it in its task.
- **Gain:** minutes off the start of each new download, if the cause is found.
- **Effort:** S to find out: a log line with how long `a2big_ftruncate` takes.
- **Risk:** none to measure.
- **Measure:** the log line, then the benchmark's whole-run figure.

### S4. Writes off the aria2 task

- **What:** when a piece is complete and checked, aria2 writes it to the card in
  its own task (`BtPieceMessage.cc:269`, `flushWrCache`), and so does the cache
  when it passes 2 MB. A 256 KB piece is 16 SD commands on a 1-bit bus, tens of
  ms in which no socket is read. A writer task (on core 1) with a queue would
  let aria2 carry on.
- **Gain:** 10–20% of the aria2 task's time back, if P1 shows writes are that
  large. Matters more with more peers.
- **Effort:** L: aria2 frees the cache cells after writing and reports errors
  in place; both have to move to the writer, and a read of a piece still
  queued has to come from the queue.
- **Risk:** high: a crash or full card in between, and pieces counted as on
  the card before they are.
- **Measure:** P1's flush timer first; the benchmark after.

### S5. A 4-bit SD bus where the board has one

- **What:** the Waveshare environment uses a 1-bit bus (`SD_D0` only, 5 MB/s at
  40 MHz). `sdcard::Pins` takes D1–D3 already. On a board wired for 4 bits, the
  bus is up to 4× faster.
- **Gain:** little for downloads at 450 KB/s; a lot for checking (S2) and seeding.
- **Effort:** S where the pins exist. **Risk:** none.
- **Evidence:** [nopnop2002/esp-idf-sd-bench](https://github.com/nopnop2002/esp-idf-sd-bench) (1-line vs 4-line);
  [Espressif forum, slow 1-bit writes on an S3](https://esp32.com/viewtopic.php?p=147525).
- **Measure:** S2's check time.

### S6. A 4 MB disk cache

- **What:** `disk-cache=2M` took 281 → 306 KB/s. With 8 MB of PSRAM and
  4–7 MB free during downloads, 4 MB fits.
- **Gain:** small: fewer forced flushes of unfinished pieces, which matters
  more with more peers (N3) each filling a different piece.
- **Effort:** S. **Risk:** low: 2 MB more PSRAM; watch the free PSRAM figure.
- **Measure:** the benchmark with N3.

**Not worth it now:** a larger DMA bounce buffer
(`unaligned_multi_block_rw_max_chunk_size` above 32). aria2 writes 16 KB at a
time, so the 16 KB buffer already takes each write in one command; a larger one
helps only bigger reads (S2) and costs internal RAM on every transfer.

## U. Upload and seeding

Most peers unchoke whoever uploads to them, so upload buys download.

### U1. A seeding benchmark

- **What:** there is none. Proposal: seed a finished Debian netinst with the
  latest release's magnet (a busy swarm), 15 minutes, upload KB/s polled every
  15 s, with nothing downloading. Then the same with a download beside it.
- **Effort:** S. **Measure:** this is the measure for U2–U4.

### U2. Read whole pieces when seeding

- **What:** with no operating-system page cache, every 16 KB block a peer asks
  for is a separate SD read. Peers ask for a piece's blocks in order, so reading
  the whole piece (or 64 KB) once into PSRAM and serving the next blocks from
  there needs a fraction of the commands.
- **Gain:** fewer SD commands for uploads (up to 16×); less time the aria2 task
  is blocked while seeding and downloading at once.
- **Effort:** M: a small per-file read-ahead in `big_file.cc`'s `a2big_read`,
  dropped on any write to the same file.
- **Risk:** medium: stale data if a write isn't seen. All writes go through
  `a2big_write`, so this is checkable.
- **Evidence:** libtorrent's [tuning guide](https://www.libtorrent.org/tuning-ref.html)
  on read caches; `big_file.cc`.
- **Measure:** U1.

### U3. Keep some upload back

- **What:** a full uplink delays the download's ACKs and slows it down. The
  usual advice is an upload limit of ~80% of the line. aria2's default is no limit.
- **Gain:** download speed when the home uplink is the bottleneck; none on
  fibre.
- **Effort:** S: `max-overall-upload-limit` (the engine can already set it).
- **Risk:** low.
- **Measure:** U1 with a download beside it, with and without a limit.

### U4. The send buffer on its own

- **What:** `CONFIG_LWIP_TCP_SND_BUF_DEFAULT` went from 5.7 KB to 16 KB with
  the fast build and was never measured on its own. aria2 unchokes 3 peers plus
  1 optimistic (`BtLeecherStateChoke.cc`), so 16 KB × 4 is small.
- **Gain:** unknown; this checks that 16 KB is enough.
- **Effort:** S. **Measure:** U1 at 16 and 32 KB.

## M. Memory

### M1. A smaller aria2 task stack

- **What:** the task gets 24 KB (`Config::task_stack`); its peak was ~7 KB.
  16 KB would give 8 KB of internal RAM back, for N5 or the screen.
- **Effort:** S. **Risk:** medium: a deep path not seen yet. Log the stack's
  high-water mark (`uxTaskGetStackHighWaterMark`) every minute for a week of
  normal use first.
- **Measure:** the high-water mark across downloads, seeding, DHT, magnet
  metadata and integrity checks.

### M2. Track the internal heap's minimum

- **What:** every network idea above trades internal RAM for speed. Print the
  minimum free internal heap with each poll (see [How to measure](#how-to-measure)),
  and keep a floor: say 40 KB for the Wi-Fi driver.
- **Effort:** S.

## B. Starting up

### B1. Skip the PSRAM test in fast builds (`CONFIG_SPIRAM_MEMTEST=n`)

- **What:** the fast build initialises PSRAM in ESP-IDF's startup with the
  memory test on (`CONFIG_SPIRAM_MEMTEST=y` in the generated sdkconfig).
  Espressif gives ~1 s per 4 MB, so ~2 s for 8 MB.
- **Gain:** ~2 s at every boot. **Effort:** S. **Risk:** low: a bad PSRAM
  chip would show as crashes instead of a boot message.
- **Evidence:** [ESP-IDF speed guide, startup time](https://docs.espressif.com/projects/esp-idf/en/latest/esp32s3/api-guides/performance/speed.html#improving-startup-time);
  [ESP chip startup time optimisation](https://docs.espressif.com/projects/esp-techpedia/en/latest/esp-friends/advanced-development/performance/reduce-boot-time.html)
  (S3: 319 → 27 ms of startup with all of it).
- **Measure:** time from reset to "aria2 up", over serial.

### B2. Join Wi-Fi faster

- **What:** remember the access point's channel and BSSID after the first
  join and pass them to `WiFi.begin(ssid, pass, channel, bssid)`; skips the
  scan.
- **Gain:** ~1–2 s at every boot. **Effort:** S (firmware). **Risk:** low: fall
  back to a scan if it fails.
- **Measure:** time from reset to an IP address.

### B3. Seeding again without a long check

- **What:** a torrent seeded again is checked in full (`CHECK` in `engine.cpp`):
  minutes for a large one. C3 and S2 make it faster; skipping it for a torrent
  the engine itself finished (and whose files haven't changed size or time) would
  remove it.
- **Effort:** M. **Risk:** medium: seeding a damaged file. aria2 doesn't hash
  what it uploads, so a damaged piece would go out until peers reject it (and
  ban the board).
- **Measure:** time to seeding.

## Top 10

In the order to try them. Most are one line; each should be measured alone
before the next.

| # | Idea | Gain | Effort | Risk |
|---|---|---|---|---|
| 1 | [N3](#n3-more-peers-per-torrent-bt-max-peers-8--1624) + [N4](#n4-know-what-bt-request-peer-speed-limit-does) 12–16 peers, within the socket budget | measured: full speed in ~3 min instead of ~7; +29% over 15 min. The swarm is the limit (P2) | S | medium |
| 2 | [U3](#u3-keep-some-upload-back) Keep some upload back | upload no longer crowds out download | S | low |
| 3 | [S1](#s1-fast-seek-on-fat32-cards) Fast seek on FAT32 cards | large on FAT32, none on exFAT | M | medium |
| 4 | [U1](#u1-a-seeding-benchmark) + [U2](#u2-read-whole-pieces-when-seeding) A seeding benchmark, then whole-piece reads | upload, and the download it buys | S + M | medium |
| 5 | [S6](#s6-a-4-mb-disk-cache) A 4 MB disk cache | fewer, larger card writes | S | low |
| 6 | [C2](#c2-fewer-sleeps-in-the-engine-loop) Fewer sleeps (`-DA2E_YIELD_MS=50`) | P1: ~3% at most; aria2 isn't the limit now | S | low |
| 7 | [S4](#s4-writes-off-the-aria2-task) Writes off the aria2 task | the largest change | M | medium |
| 8 | [N5](#n5-wi-fi-and-lwip-code-in-iram-config_esp_wifi_iram_opt-config_esp_wifi_rx_iram_opt-config_lwip_iram_optimization) Wi-Fi and lwIP in IRAM | core 0 fills near ~1.8 MB/s (P2); matters past that | S | medium |
| 9 | [C4](#c4-esp-idf-compiled-for-speed-config_compiler_optimization_perf) ESP-IDF at `-O2` | the same | S | low |
| 10 | [M1](#m1-a-smaller-aria2-task-stack) A smaller aria2 task stack | 8 KB internal RAM back | S | low |

*After P1 (2026-12-11):* P1 is done, so it left the list. Measured, and in
the defaults: N2 (25 connections used), S2 and B1, though S2 and B1 haven't
been timed on their own. CPU ideas moved to the top, because core 0 is
nearly full and aria2 lags behind the network. C2 went down to 8.

*After C1 (2026-12-11):* C1 measured at +22% and is the default in
`examples/serial`, so it left the list. With core 0 now 43% idle, N5 and C4
(which speed up core 0) went down, and C2 (which frees aria2's own core) went
up. U3 joined at 10.

*After C3 (2026-12-11):* hardware SHA-1 measured at no gain per KB, so it left
the list. More peers (N3 + N4) is first: the peers a run gets move its speed
more than anything measured so far. N7 joined at 10.

*After N3 (2026-12-11):* 16 peers reach full speed sooner but not higher, and
every run levels off at 870–950 KB/s, so P2 (is that the link?) is first. N3
stays, limited by sockets. C4 left the list with N5 below it: both speed up
core 0, which has room.

*After P2 (2026-12-11):* the link carries ~1.5 MB/s and the board keeps up,
so the swarm sets the speed. Ideas about peers (N3, N7, U3) are first; CPU
ideas wait until downloads pass ~1.5 MB/s. C4 is back at 9.

*After N7 (2026-12-11):* the 64 KB window won both pairs (+21%, +45%), so it
left the list and is the default in `sdkconfig.fast`. S4 joined at
7.

Next in line: B2 (join Wi-Fi faster).
For ESPTorrent once it uses the new library: C6 (screen on core 0, aria2
alone on core 1).

## In the code

Only the defaults, `A2E_PROFILE`, `A2E_TASK_CORE`, `A2_SHA1_MBEDTLS`,
`A2E_MAX_PEERS`, `A2E_UDP_LOG` and `A2E_TCP_SINK` have run on the board (2026-12-11); the other flags are built but
not run. `pio run -e waveshare_amoled_18_fast`
builds in `examples/serial` with all the flags below on at once. Settings that
could change behaviour are off unless a build flag turns them on, so each idea
can be measured alone. In `examples/serial`, put the flags in front of the build:

```sh
PLATFORMIO_BUILD_FLAGS="-DA2E_PROFILE -DA2E_UDP_LOG=4950 -DA2E_MAX_PEERS=16" pio run -e waveshare_amoled_18_fast -t upload -t monitor
```

| Idea | Where | On by default? | To try it |
|---|---|---|---|
| P1 | `engine.cpp`, under `A2E_PROFILE`; `engine::profile()` hands the lines to `loop()` | no | `-DA2E_PROFILE`: every 15 s, two `[prof]` lines (below) |
| N2 | `idf/sdkconfig.fast`: `CONFIG_LWIP_MAX_ACTIVE_TCP=32` | yes, `*_fast` builds | compare with the previous build |
| B1 | `idf/sdkconfig.fast`: no `CONFIG_SPIRAM_MEMTEST` | yes, `*_fast` builds | time from reset to "aria2 up" |
| C3 | `patches/0007`, under `A2_SHA1_MBEDTLS` | no: measured, no gain per KB | `-DA2_SHA1_MBEDTLS` |
| C1 | `Config::task_core` (existed); `examples/serial` sets 1 | in `examples/serial` only (library: core 0) | `-DA2E_TASK_CORE=0` to compare |
| N3 | `Config::max_peers` (existed) | no (8) | `-DA2E_MAX_PEERS=16` (example only) |
| N4 | `Config::peer_speed_limit`, passed to `bt-request-peer-speed-limit` | aria2's own 50 KB/s | `-DA2E_PEER_SPEED_LIMIT=20480` (example only) |
| C2 | `Config::yield_ms` | no (a tick after every pass) | `-DA2E_YIELD_MS=50` (example only) |
| S2 | `patches/0008`: 64 KB reads in integrity checks, on the heap | yes | seed a downloaded torrent again; time the check |
| N8 | `examples/serial/src/main.cpp`: `WiFi.setSleep(false)` | no: the USB serial output stopped in both runs | `-DA2E_WIFI_NO_SLEEP` |
| (bench) | `examples/serial/src/main.cpp`: status by UDP, commands from it; `tools/bench_serial.py` | no | `-DA2E_UDP_LOG=4950` |
| P2 | `examples/serial/src/main.cpp`: a TCP sink; `tools/wifi_sink_send.py` sends to it | no | `-DA2E_TCP_SINK=5001`, then `wifi_sink_send.py BOARD_IP` |
| N7 | `idf/sdkconfig.fast`: `CONFIG_LWIP_TCP_WND_DEFAULT=65535`, receive mailbox 64 | yes, `*_fast` builds: measured faster | an environment can add a settings file on top with `board_build.cmake_extra_args = -DA2E_SDKCONFIG_EXTRA=<file in idf/>` |

The two lines `A2E_PROFILE` prints:

```
[prof] 467 passes, 467 sleeps, in run() 96% of the time | heap int 213 KB free, low 194 KB, psram 5770 KB | tcp 13 active, 3 time-wait, unread 36 KB, ooseq 0 pbufs
[prof] cpu: aria2 51% IDLE1 99% IDLE0 13% tiT 13% wifi 21%
```

(The medians from the 2026-12-11 run.) The engine doesn't print them: the
firmware gets them from `engine::profile()` in `loop()`, like the snapshot.
How to read them:

- **`in run()`** is the share of wall time spent in aria2's loop. That includes
  `select()` waiting, so a high figure isn't the same as busy.
- **`cpu: aria2`** is the share of one core the task actually used. If it's
  near 100%, or `IDLE0` is near 0 with aria2 on core 0, the CPU ideas (C1–C4)
  can pay off. If it's low, the limit is elsewhere.
- **`unread`** is data lwIP has received that aria2 hasn't read yet. Near 0
  means aria2 keeps up, as in PR #1's evening runs, and the limit is the
  network or the peers. Large and growing means the board is the limit.
- **`ooseq`** is PR #1's stall signal: near 32 was a stall before the fix, and
  it should stay low now.
- **`tcp N active`** against 32 shows whether N2's higher limit gets used.

The `cpu:` line needs FreeRTOS run-time stats, which Arduino's ESP-IDF config
already has, so it works in the plain environments too. Without `A2E_PROFILE`,
none of this is compiled in.

## Sources

- aria2 1.37 sources (`libraries/aria2/upstream`, after `fetch_aria2.sh`): `DownloadEngine.cc`, `DefaultBtInteractive.cc`,
  `PeerConnection.cc`, `BtPieceMessage.cc`, `Piece.cc`, `WrDiskCache*.cc`, `ActivePeerConnectionCommand.cc`,
  `BtLeecherStateChoke.cc`, `IteratableChunkChecksumValidator.cc`, `InternalMessageDigestImpl.cc`.
- ESP-IDF 5.5 (`~/.platformio/packages/framework-espidf`): `components/mbedtls/port/sha/core/`, lwIP and Wi-Fi Kconfig.
- [ESP-IDF: Wi-Fi performance and power save](https://docs.espressif.com/projects/esp-idf/en/latest/esp32/api-guides/wifi-driver/wifi-performance-and-power-save.html)
- [ESP-IDF: lwIP](https://docs.espressif.com/projects/esp-idf/en/latest/esp32s3/api-guides/lwip.html)
- [ESP-IDF: speed optimisation](https://docs.espressif.com/projects/esp-idf/en/latest/esp32s3/api-guides/performance/speed.html)
- [ESP-IDF: external RAM](https://docs.espressif.com/projects/esp-idf/en/latest/esp32s3/api-guides/external-ram.html)
- [ESP chip startup time optimisation](https://docs.espressif.com/projects/esp-techpedia/en/latest/esp-friends/advanced-development/performance/reduce-boot-time.html)
- [Espressif forum: what L2_TO_L3_COPY does](https://esp32.com/viewtopic.php?p=10619)
- [Oryx Embedded: crypto benchmark on the ESP32-S3](https://oryx-embedded.com/benchmark/espressif/crypto-esp32-s3.html)
- [FatFs: `f_lseek` and fast seek](https://elm-chan.org/fsw/ff/doc/lseek.html)
- [nopnop2002/esp-idf-sd-bench](https://github.com/nopnop2002/esp-idf-sd-bench)
- [Espressif forum: slow 1-bit SD writes on an S3](https://esp32.com/viewtopic.php?p=147525)
- [aria2c manual](https://aria2.github.io/manual/en/html/aria2c.html)
- [libtorrent: tuning](https://www.libtorrent.org/tuning-ref.html)
- [OpenWrt: Transmission](https://openwrt.org/docs/guide-user/services/downloading_and_filesharing/transmission)
- [arduino-esp32#12480: S3 cache line size and octal PSRAM](https://github.com/espressif/arduino-esp32/issues/12480)
