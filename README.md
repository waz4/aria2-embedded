# aria2-embedded

**A real BitTorrent client for microcontrollers.** [aria2](https://github.com/aria2/aria2)
1.37, trimmed to BitTorrent and patched to run on a chip, with a small engine
around it that a screen, a web page or a serial console can drive.

Tested on the **ESP32-S3 with 8 MB of PSRAM**. Magnet links, DHT, trackers,
peer exchange, seeding to a ratio, speed limits, and downloads straight to an
SD card: FAT32, or exFAT for files of any size.

It is the engine behind [ESPTorrent](https://github.com/waz4/ESPTorrent), a
pocket torrent box with a touch screen.

```cpp
#include "a2e/engine.h"
#include "a2e/sdcard.h"
using namespace a2e;

void setup() {
  // ... join Wi-Fi first
  engine::Config cfg;
  if (sdcard::mount("/sd", sdcard::Pins{/*clk*/ 12, /*cmd*/ 11, /*d0*/ 13})) {
    cfg.storage.root = "/sd";
    cfg.storage.total = sdcard::total;
    cfg.storage.used = sdcard::used;
    cfg.storage.fatfs_drive = sdcard::drive();  // files over 2 GiB
  }
  engine::begin(cfg);
  engine::add_magnet("magnet:?xt=urn:btih:...", /*pick files first*/ false, false);
}

void loop() {
  engine::Snapshot s;
  engine::snapshot(s);  // every torrent: state, progress, speeds, peers
}
```

## What's in it

| Library | What it is |
|---|---|
| [`libraries/aria2`](libraries/aria2) | libaria2, BitTorrent only. The port layer (`port/`) and ten patches on a pinned upstream commit. The first build fetches and patches aria2 on its own. |
| [`libraries/fatfs_exfat`](libraries/fatfs_exfat) | ESP-IDF v5.5.5's FatFs and SD card VFS, rebuilt with exFAT on. |
| [`libraries/aria2_embedded`](libraries/aria2_embedded) | The engine: aria2 in its own FreeRTOS task, a torrent list that survives restarts, commands, a once-a-second snapshot, events. SD card and RAM-disk storage. Every C++ `new` goes to PSRAM. |

### The engine

- **Thread-safe by design.** aria2 is only ever called from its own task. Your
  UI sends commands (`add_magnet`, `pause`, `select`, `seed`, `remove`, …) that
  return at once, and reads a snapshot published every second, so a frame never
  waits on the network or the card.
- **A torrent list of its own.** aria2 forgets a download once it ends; the
  engine keeps finished torrents as *Done* until you remove them, and brings
  everything back after a restart or a power cut, at the same progress.
- **File picking.** Magnets can stop once their file list arrives so the user
  can choose files; `.torrent` files always do.
- **Seeding** to a ratio, per-torrent "don't seed", seeding again later (with
  an integrity check), speed limits, how many run at once.
- **Clean shutdown.** `stop()` saves the list and the session, tells the
  trackers and closes the files in a few seconds, so power-off and SD eject
  are safe.

## Use it in your project

Put this repository beside your project (or add it as a git submodule) and point
PlatformIO at its libraries:

```ini
lib_extra_dirs = ../aria2-embedded/libraries
lib_deps =
    aria2_embedded
    aria2
    fatfs_exfat
```

Wi-Fi must be up before `engine::begin()`. Don't use Arduino's `SD_MMC` or
`FFat` in the same firmware: they are built against the framework's FatFs,
whose file structures differ from the exFAT build's.

## Measured on an ESP32-S3

On a Waveshare ESP32-S3-Touch-AMOLED-1.8 (8 MB PSRAM), exFAT microSD, home
2.4 GHz Wi-Fi. The full write-up, with method, is in ESPTorrent's
[docs/measurements.md](https://github.com/waz4/ESPTorrent/blob/main/docs/measurements.md).

| Downloads | |
|---|---|
| Download speed, about 6 peers | **~450 KB/s** with ESP-IDF built from source (`*_fast`), ([how](docs/optimisations.md); an earlier stall of 1–4 min is [fixed](docs/optimisations.md#fixed-connection-stalls)); 170–300 KB/s on Arduino's prebuilt libraries |
| Magnet link to file list | 30 s to 3 min, depending on the swarm |
| After a reset or power cut | downloading again in ~2 min, losing at most the last minute of progress |
| Integrity check before seeding again | ~1.5 MB/s from the card |
| `stop()`: lists saved, trackers told, files closed | 1–4 s |

| Memory | internal RAM | PSRAM |
|---|---|---|
| aria2 initialised + task stack | ~34 KB | 0 |
| session with DHT on | ~10 KB | ~32 KB |
| one magnet waiting for metadata | ~4 KB | ~20 KB |
| ESPTorrent downloading, display and web server on | ~100 KB free | ~6 MB free |

What was tested, feature by feature, is in ESPTorrent's
[feature test run](https://github.com/waz4/ESPTorrent/blob/main/docs/benchmarks/2026-12-08-feature-tests.md):
magnets and `.torrent` files, file picking, pause and resume, seeding again,
removing with and without files, restarts, power cuts, SD card eject, and
files past 5 GiB on exFAT. Finished downloads were copied off the card and
checked against their published hashes.

Flash: `examples/serial` is a 3.0 MB firmware. How the port works, and the bugs
it took, are in [docs/esp32-s3-notes.md](docs/esp32-s3-notes.md).

### What limits the speed

Not the CPU: the network stack's build settings, and how blocks reach the card.

- **The TCP window.** Arduino-ESP32's prebuilt libraries have a 5.7 KB receive
  window, which caps each peer at 40–115 KB/s at internet round-trip times. The
  examples' `*_fast` environments compile ESP-IDF from source with a 64 KB
  window and 32 sockets instead of 16 (`idf/sdkconfig.fast`), which nearly
  doubles the speed. Copy that setup into your project to get it.
- **Sockets.** Peers, the listening socket, DHT, trackers and your own web
  server share them. Keep your other servers small.
- **The card.** The library writes 16 KB per SD command, caches 2 MB of
  blocks in PSRAM and reserves each file in one contiguous run.

What each change gave, and what was tried and dropped, is in
[docs/optimisations.md](docs/optimisations.md).

To compare changes on equal terms, [`tools/swarm`](tools/swarm) runs a tracker
and seeders on your computer, and drives a board running
[`examples/bench`](examples/bench) through a download, one line a second.

## Try it

The [`examples/serial`](examples/serial) program takes magnet links over USB and
prints progress. You need [PlatformIO](https://platformio.org/install) and an
ESP32-S3 with PSRAM. An SD card is optional; the `ramdisk` environment uses 3 MB
of PSRAM instead.

```bash
cd examples/serial
```

```bash
cp include/secrets.example.h include/secrets.h
```

```bash
pio run -e esp32s3_devkit -t upload -t monitor
```

For the faster build, use `esp32s3_devkit_fast` (or `waveshare_amoled_18_fast`).
It compiles ESP-IDF from source with a larger TCP window, so the first build
takes several minutes.

Then paste a magnet link and press Enter. Here is a run on the `ramdisk` build
with a Linux ISO magnet, trimmed (seconds since boot on the left):

```
 15.5 [engine] add magnet:?xt=urn:btih:e75a1a6b…&dn=debian-13.8.0-amd64-netinst.iso -> b8286f7c88fe39c0
 19.2    b8286f7c88fe39c0 metadata      0%  debian-13.8.0-amd64-netinst.iso
 42.9 [engine] event 4 b8286f7c88fe39c0
 44.2    97190b6e8356611c downloading   0%  debian-13.8.0-amd64-netinst.iso
 74.2 -- down 162 KB/s, up 0 KB/s, 2 MB free, 1 torrents
 89.1    97190b6e8356611c error         0%  debian-13.8.0-amd64-netinst.iso
```

The file list came 27 s after adding (event 4), the download took over under a
new GID, and once the 3 MB RAM disk was full aria2 stopped it, as it should.
The example also prints each torrent's peers and, for an error, aria2's
code (9 is "disk full"). With an SD card it runs to the end and goes on
seeding; pause, resume, a clean `q` stop and picking up again after a reset
all work there too.

## Other microcontrollers

The ESP32-S3 is the only target tested so far. aria2 needs:

- **C++ with exceptions and RTTI**, and a few MB of RAM: in practice external PSRAM.
- **BSD sockets with `select()`**, as lwIP provides.
- **A POSIX-style filesystem** (`open`, `stat`, `rename`, `opendir`).
- **An RTOS task** with a 24 KB stack (FreeRTOS here).

ESP32-specific code is kept to a few places: `port/esp_port.h` and `stubs.cc` in
the aria2 library, `psram_new.cpp`, `sdcard.cpp`, `ramfs.cpp`, and the task and
timer calls in `engine.cpp`. The ESP32-P4 and the classic ESP32 with PSRAM look
like the next candidates. Ports are very welcome: open an issue first.

## License

GPL-2.0-or-later, like aria2. `libraries/fatfs_exfat` keeps its own licenses:
FatFs is ChaN's BSD-style license and the Espressif files are Apache-2.0.
