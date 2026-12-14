# Download speed: what limited it, and what changed

aria2-embedded downloaded at 170–300 KB/s, whatever the swarm offered. With
the changes below, ESPTorrent downloads at **454 KB/s** on the same torrent,
card and Wi-Fi: twice its build before them. That covers changes in this
library and in the firmware around it. This page lists both, along with what
was tried and dropped, for whoever tunes it next.

Since then, aria2 on core 1 and a 64 KB TCP window took `examples/serial` to
about **900 KB/s** at full speed
([measured](#measured-core-1-a-64-kb-window-32-connections-2026-12-11)); past
that, the peers set the speed, not the board or the Wi-Fi.

## How it was measured

- **Board:** ESPTorrent on a Waveshare ESP32-S3-Touch-AMOLED-1.8, with an
  exFAT microSD card and home 2.4 GHz Wi-Fi.
- **Torrent:** Debian 13.8.0 netinst (a magnet with about 6 peers), deleted
  from the card and added again for every run.
- **Runs:** 15 minutes each, all on 2026-12-09, polled every 15 s.
- **Figures:** "Last 5 min" is the bytes downloaded over the last five
  minutes, once the swarm had unchoked the board. "Whole run" includes the
  start, which depends as much on the peers as on the build. Speeds vary by
  about ±30% from one 15-minute run to the next.

For measurements without the internet and the public swarm in the way, use the
local swarm in [tools/swarm](../tools/swarm/README.md).

Figures are in KB/s.

| Build | Last 5 min | Whole run |
|---|---|---|
| Arduino's prebuilt ESP-IDF, before | 236 | 226 |
| ESP-IDF built from source, Arduino's settings | 274 | 249 |
| + 32 KB TCP window | 372 | 360 |
| Prebuilt + SD writes of 16 KB | 281 | 247 |
| Prebuilt + SD writes + 2 MB disk cache | 306 | 275 |
| Prebuilt + SD writes + disk cache + contiguous files | 349 | 233 |
| **All of it: TCP window, the three disk changes, 32 sockets** | **458** | **454** |

In the last run, speed never dropped below 383 KB/s.

### Checked with the library on its own

`examples/serial`, `waveshare_amoled_18_fast` environment, same board and card,
another 2.4 GHz network, with a second torrent seeding beside it (2026-12-09).
Debian's netinst ran at **440–507 KB/s** for most of the 15 minutes. That's the
same speed as in ESPTorrent, with nothing else from ESPTorrent on the board.

### Fixed: connection stalls

In 2 of the 3 runs of a fast build, every peer connection stopped at once for
one to four minutes: speed went to 0 in both directions, and the peer count
went from 6 up to 8–13 while the connections were made again. Speed then came
back to the usual 450–500 KB/s on its own. In the first of those runs the board
was unreachable from the network during the stall while it kept running.

**Cause: the Wi-Fi driver runs out of receive buffers.** By default ESP-IDF
hands each received frame to lwIP in the Wi-Fi driver's own buffer
(`CONFIG_LWIP_L2_TO_L3_COPY` off), and the buffer goes back to the driver only
when lwIP frees it. A TCP segment that arrives ahead of a lost one waits in
the connection's out-of-order queue, and keeps its Wi-Fi buffer while it
waits. The driver has 32 of them (`CONFIG_ESP_WIFI_DYNAMIC_RX_BUFFER_NUM`).
With Arduino's 5.7 KB window a connection could hold only about 4. With the
32 KB window, 4 connections at 8 queued segments each hold all 32. The driver
then drops every frame, including the retransmissions that would fill the
gaps, so no connection can move.

Measured on 2026-12-09 (`examples/serial`, `waveshare_amoled_18_fast`,
Debian's netinst beside a seeding torrent). Temporary logging every second
showed, for a 55 s stall 7 minutes in:
- the out-of-order queues held **exactly 32 pbufs**, the whole Wi-Fi dynamic
  RX pool, for the whole stall;
- lwIP's count of received TCP segments **stayed at 23606 for the whole 55 s**:
  nothing got in;
- data waiting for aria2 to read: 0 bytes. aria2 kept up; it was not the
  bottleneck.
- the board was healthy: about 208 KB internal heap free, lwIP's thread
  answering in 1–2 ms, no Wi-Fi disconnects or beacon timeouts, RSSI −76 dBm;
- recovery came only when aria2 closed the stuck connections. Their
  retransmission timeouts had grown to 48–64 s, and lwIP drops out-of-order
  data only after 6 of them, so on its own the queue would hold for minutes.
  A board that drops every frame also can't answer on the LAN.

Out-of-order queues at 28 or more pbufs showed up in 60 of the run's 146
samples, so it came close to the limit far more often than it stalled.

**Fix: `CONFIG_LWIP_L2_TO_L3_COPY=y`** in `idf/sdkconfig.fast`. lwIP copies
each frame into a buffer of its own (from PSRAM, as
`CONFIG_SPIRAM_TRY_ALLOCATE_WIFI_LWIP` allows) and the Wi-Fi buffer goes
straight back, so queued segments no longer starve the driver. The cost is one
memcpy per frame.

Checked on the board the same evening, back to back, same card, Wi-Fi and
swarm, with the logging above:

| Build | Run | Stalls | Out-of-order pbufs | Speed (KB/s) |
|---|---|---|---|---|
| Copy on (the fix) | 45 min | **none**: lowest sample 60 KB/s once downloading | at most 8; never 28 or more | 187 mean, 125–135 at the end |
| Copy off (control) | 20 min | **3**: 54 s, 5 s, 26 s | 28 or more in 83 of 315 samples; 32 in the stalls | 113 mean, 125–140 between stalls |

In the control's 54 s stall, the out-of-order queues held 32 pbufs and the TCP
receive count stayed at 14320 throughout, as in the first run.

Neither build reached the morning's 440–507 KB/s that evening. Both ran at
the same 125–140 KB/s between stalls, so the copy costs no measurable speed.
What limited them was upstream: the board had almost no unread data (under
1 KB on average) and the Wi-Fi signal was weaker than in the morning
(−77 to −84 dBm, against −75/−76). A morning run on a quieter network
would show whether the fix keeps the 450 KB/s.

(After the fix was first flashed, the board went silent and didn't answer a
reset over USB. After a press of the reset button it booted the same build
normally, so that was the board's state, not the build.)

**Also seen:** all 16 TCP connections lwIP allows
(`CONFIG_LWIP_MAX_ACTIVE_TCP=16`, below the 32 sockets) were in use in 30 of
the 146 samples. aria2 opens 5 more connections every 10 s while a torrent runs
under `bt-request-peer-speed-limit` (50 KB/s), so it adds connections in a stall.
Raising the limit to 32 is a separate change: done since, below.

## Measured: core 1, a 64 KB window, 32 connections (2026-12-11)

`examples/serial`, `waveshare_amoled_18_fast`, the same board and card, through
a Wi-Fi extender, on Debian's netinst (about 6 peers). Each change was run
against the build without it on the same day, 15 minutes a run, with the
board read over UDP and FreeRTOS's per-task CPU time logged every 15 s. The
swarm alone moves the speed by about ±50% within a run, so CPU changes were
judged by aria2's CPU time per KB as well as by speed.

| Change | Without | With |
|---|---|---|
| aria2 on core 1 (15-minute mean) | 616 KB/s | **754 KB/s** (+22%) |
| aria2 on core 1 (last 5 minutes) | 705 KB/s | **833 KB/s** |
| 64 KB TCP window, two pairs (full speed) | 763 and 628 KB/s | **924 and 908 KB/s** |
| 64 KB TCP window: aria2's CPU per 100 KB/s | 9.6% and 9.9% | **8.1% and 8.2%** |

- **Core 1:** with aria2 on core 0 beside Wi-Fi and lwIP, core 0 was 12% idle
  and core 1 99% idle; on core 1, core 0 was 43% idle. `examples/serial` now
  sets `task_core = 1`. The library's default stays core 0, because Arduino's
  `loop()` runs on core 1 and aria2's priority 2 would hold it off: a firmware
  that draws a screen in `loop()` should move aria2 to core 1 at priority 1.
- **64 KB window:** faster in both pairs, with the same peers, and fewer,
  larger reads cut aria2's CPU per KB by ~15%. It costs 2–3 KB of internal
  heap at the lowest; up to ~270 KB of received data waited in lwIP (in PSRAM)
  at peaks, against ~110 KB. Out-of-order queues stayed at 8 segments or fewer.
- **32 TCP connections** (`CONFIG_LWIP_MAX_ACTIVE_TCP`): up to 25 were open at
  once with one torrent downloading and one seeding, and 29 with 16 peers.
- **The link isn't the limit.** A plain TCP stream from a computer reached
  ~1.25 MB/s on its own and ~1.5 MB/s in all during a download, with core 0
  still ~20% idle. Downloads level off near 900 KB/s because of the peers.
- **USB serial:** in 5 of 11 runs the host stopped reading the board's USB
  serial mid-run, and Arduino's `Serial` then blocked each write for up to
  2 s. `examples/serial` now sets `Serial.setTxTimeoutMs(0)`, so output is
  dropped instead of stalling `loop()`.

## In the library

These apply to every firmware that uses it.

**SD writes, 512 B → 16 KB per command** (`aria2_embedded/src/sdcard.cpp`)
- **Why:** aria2's buffers are in PSRAM, which the SDMMC DMA can't read, so
  the driver copies them through a buffer of its own. Its default
  (`unaligned_multi_block_rw_max_chunk_size = 0`) is one sector, so every 16 KB
  block took 32 commands.
- **Now:** 32 sectors per command.

**2 MB disk cache** (`aria2_embedded/src/engine.cpp`)
- **Before:** `disk-cache=0`, so every 16 KB block was written to the card as it came.
- **Now:** `disk-cache=2M` gathers blocks by piece in PSRAM and writes each
  piece in one go.

**Each file reserved in one contiguous run** (`aria2_embedded/src/engine.cpp`,
`aria2/port/big_file.cc`)
- **What:** `file-allocation=trunc` makes each file full size when it starts,
  and `a2big_ftruncate` uses FatFs's `f_expand` to place the file in one run of
  clusters.
- **Why:** seeks need no walk through the allocation table, and two downloads
  don't interleave their clusters.
- **Cost:** a slower start: 7 minutes to reach 250 KB/s, against 3–4 without it.

**BitTorrent encryption (MSE)** (`aria2/patches/0006-*.patch`)
- **The bug:** aria2's built-in bignum computed `g * x mod p` instead of
  `g ^ x mod p`, so no encrypted handshake could succeed. Every outgoing
  connection failed once before retrying unencrypted, and peers that require
  encryption never connected.
- **The fix:** the patch uses mbedtls instead.
- **Not measured:** this benchmark doesn't show what it changes for download
  speed.
- **Existing checkouts:** the build fetches and patches aria2 again when
  `patches/` changes (`aria2/fetch.py`), so they get this patch on their next build.

**SHA-1 on the chip's accelerator** (`aria2/patches/0007-*.patch`, on in
`aria2/port/config.h`)
- **What:** piece hashes and integrity checks go through mbedtls, which ESP-IDF
  runs on the SHA accelerator, instead of aria2's own SHA-1.
- **Measured** (two runs, same day and swarm): 784 KB/s against 708 over 15
  minutes, 950 against 929 over the last 5. aria2's CPU per 100 KB/s was about
  the same (8.1% against 7.9%), so most of the speed gap is likely the swarm:
  as fast or faster, not clearly faster.
- **Back to aria2's own:** build with `-DA2_SHA1_SOFTWARE`.

**Integrity checks read 64 KB at a time** (`aria2/patches/0008-*.patch`)
- **Before:** 4 KB reads into a stack buffer, so checking a torrent already on
  the card made sixteen times the FatFs and SD calls.
- **Now:** reads of up to 64 KB (no more than the piece), on the heap.
- **Not timed** on its own.

## In the firmware

These are network settings that a library can't change. Arduino-ESP32 links
a prebuilt ESP-IDF, so they change only when ESP-IDF is compiled from source
(`framework = arduino, espidf`). `examples/serial` has such environments
(`*_fast`), with the settings in `idf/sdkconfig.fast`.

**TCP receive window, 5.7 KB → 32 KB, then 64 KB** (`CONFIG_LWIP_TCP_WND_DEFAULT`)
- **Why:** with Arduino's window, a peer can have at most four segments on
  their way to the board. At 50 ms round trip that caps a peer at 115 KB/s; at
  150 ms, 40 KB/s, however many requests aria2 keeps open.
- **Result:** the largest single gain (274 → 372), and the only one that
  reaches full speed in the first minute.
- **Then 64 KB** (65535, lwIP's most without window scaling): faster again in
  both of two pairs of runs (above).
- **With it:** the lwIP queues sized for the window, and lwIP and Wi-Fi
  allowed to allocate in PSRAM.

**Send buffer, 5.7 KB → 16 KB** (`CONFIG_LWIP_TCP_SND_BUF_DEFAULT`)
- **Why:** most peers unchoke whoever uploads to them, so upload speed buys
  download speed.
- **Not measured** on its own.

**32 sockets instead of 16** (`CONFIG_LWIP_MAX_SOCKETS`)
- **Why:** aria2's listening socket, DHT, trackers, up to `max_peers` peers per
  torrent and the firmware's own sockets share them. Before, one torrent
  seeding to 7 peers could leave another with a single peer and ~45 KB/s.
- **Not measured:** a one-torrent benchmark can't show the gain.

**A web server that keeps to 5 sockets** (ESPTorrent: `max_open_sockets = 5`,
with `lru_purge_enable`)
- **Why:** ESP-IDF's HTTP server takes 7 by default, and every socket it holds
  is one a peer can't have.
- **For your firmware:** anything that runs beside the engine (web server,
  MQTT, OTA) takes from the same sockets.

## Tried and dropped

- **Espressif's iperf Wi-Fi buffers** (16 static RX, 64 dynamic RX and TX):
  370 KB/s, no faster than the window alone, for 10 KB more internal RAM.
- **Block-ack window of 32** (`CONFIG_ESP_WIFI_RX_BA_WIN`): fell to about 150
  KB/s within ten minutes. Keep Arduino's 6. `sdkconfig.fast` sets it, because
  the prebuilt config has it in its deprecated section, so a source build
  would otherwise get ESP-IDF's default of 16.

- **16 peers instead of 8** (`max_peers`): full speed in ~3 minutes instead of
  ~7, but no higher, and two torrents used 29 of the 32 TCP connections. The
  default stays 8.
- **Wi-Fi modem sleep off:** no gain to show, and the USB serial output
  stopped in both runs (it also stopped in some runs with it on).

## Still to try

- **Engine loop:** drop the `vTaskDelay(1)` between `run()` passes in the engine task.
- **Upload:** keep some upload back so it doesn't crowd out download, and a
  seeding benchmark.
