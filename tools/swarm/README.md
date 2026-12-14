# The local swarm: measuring the engine on the LAN

Speeds measured against a public swarm swing by about ±30 % from one run to
the next, with the internet and whoever else is in the swarm
([docs/optimisations.md](../../docs/optimisations.md)). `swarm.py` takes both
out. This computer plays the tracker and up to 8 seeders. A board running
[`examples/bench`](../../examples/bench) downloads from them as it would from
real peers. Use it to compare engine changes on equal terms.

The seeders speak what aria2 speaks:

- MSE (BEP 8), which aria2 tries first; plain text is picked after the handshake
- the extension protocol with `ut_metadata` (BEP 9/10), so magnets work
- the fast extension (BEP 6)

The torrent is private, so the board's DHT and PEX stay out of it. The board's
own Wi-Fi is still in the path. Plug this computer into the router by cable, so
its Wi-Fi is not.

Python 3 standard library only.

## 1. The board

Flash `examples/bench` (`examples/serial` plus a run log, a Wi-Fi watchdog and
the commands `bench` sends):

```bash
cd examples/bench
cp include/secrets.example.h include/secrets.h   # your Wi-Fi
pio run -e esp32s3_devkit_fast -t upload
```

Use the `_fast` environment for figures comparable with docs/optimisations.md.
Use `waveshare_amoled_18_fast` for that board. Leave the serial port free:
close `pio device monitor` before running `bench`.

## 2. Test data

```bash
python3 tools/swarm/swarm.py make --size 1G --files 4
```

This writes random data, the same for the same `--seed`, and a private
`.torrent` to `tools/swarm/.swarm/`, which git ignores. With `--files N` the
files get uneven sizes, so file edges fall inside pieces. It prints the magnet
link. The tracker's address is this computer's LAN address, found on its own
(`--ip` to set it). Run `make` again with the same settings and it reuses the
data.

## 3. The swarm

```bash
python3 tools/swarm/swarm.py serve --mix fast:4,slow:2,flaky:2 --latency 30ms
```

It runs the HTTP tracker on :6969 and the seeders on :6890 and up, all in one
process, and serves the newest `.torrent` in `.swarm/` (`--torrent` to pick
one). Leave it running.

The seeder kinds in `--mix`:

| Kind | What it does |
|---|---|
| `fast` | Sends as fast as it can |
| `slow` | Capped at `--slow-rate` (100 KB/s) |
| `flaky` | Every 30–120 s, either chokes for 5–15 s or drops the connection |

Other options:

- `--rate 4M` caps all the seeders together; `--peer-rate` caps each fast or flaky one.
- `--latency 30ms` delays each block, like a peer further away.
- `--partial 2` gives the first two seeders only 60 % of the pieces.
- `--no-mse` refuses encrypted handshakes, so aria2 falls back to plain.
- `--quiet` prints only connects, disconnects and drops.

`serve` also answers `GET /stats` (per-seeder bytes, requests and its event
log), which `bench` reads.

## 4. A run

```bash
python3 tools/swarm/swarm.py bench --serial /dev/cu.usbmodem1101 --fresh --tag fast-window
```

`bench` drives the board over its USB serial port, so it keeps working while
the board's Wi-Fi is down. It:

1. asks the board for its state (`j`). With `--fresh` it first deletes any
   earlier copy of the torrent and its files; without it, it stops if one is
   there.
2. pauses the board's other active torrents (`A pause`). Otherwise they would
   hold the engine's "running at once" slots, leaving the test torrent
   waiting, and share the board's Wi-Fi. It resumes them at the end, even if
   bench stops early. `--keep-others` leaves them running.
3. starts the board's run log (`R1`).
4. adds the torrent by magnet link. The serial port can't carry the
   `.torrent` file, so the board fetches the file list from the seeders.
5. polls the board and the swarm once a second until the torrent is complete,
   or `--timeout` (an hour) runs out.
6. stops the run log (`R0`), fetches it (`L<n>`), and writes:

| File in `tools/swarm/.swarm/runs/<time>-<tag>.*` | What it has |
|---|---|
| `live.csv` | The polls: state, progress, speed, peers, and each seeder's send rate |
| `board.csv` | The board's run log (below) |
| `events.json` | The swarm's events: connects, disconnects, chokes, announces |
| `serial.log` | Everything the board printed |
| `summary.json` | The figures to compare runs by |

`summary.json` has:

- **Times:** to the first peer, to the file list, to complete.
- **Speeds:** the average, the last five minutes (`steady_kbps`), p10/p50/p90 and stdev.
- **Problems:** stalls and seconds at zero.
- **Overhead:** what the seeders sent over the torrent's size.
- **The board:** RSSI, Wi-Fi drops, and the lowest free heap and PSRAM.

The speed figures come from the board's own log when it has one.

`--cleanup` deletes the torrent from the board at the end. `--drop-at SECS`
drops the board's Wi-Fi (`w`) that far into the run. It then records
`recovery_after_drop`, the seconds until the seeders send again.

**All the seeders share this computer's address.** After a bad piece, aria2
bans the IP for 2–10 minutes (`BtPieceMessage.cc`). One ban stalls the whole
local swarm, where a real swarm would lose one peer.

**The board only has to reach this computer, not the other way round.** It
makes every connection: to the tracker and to each seeder. A board behind a
second router or a range extender with its own subnet works, as long as that
network can reach this computer's address.

**Keep this computer's address fixed.** The tracker's address is in the magnet
link. If this computer gets a new address mid-run (a new DHCP lease, its Wi-Fi
rejoining), the board can reach nothing. `bench` reports this as
`mac_ip_changed_at` and calls the run void. Use a cable, or reserve the address
in the router.

## The board's run log

`examples/bench/src/runlog.cpp` keeps a line a second in PSRAM, so a slow
poll or a dropped link leaves no gap. The engine feeds it through
`Config::on_snapshot` and `Config::on_event`. aria2 feeds it through `a2_note()`
(patch 0009), and so does the Wi-Fi code. It holds up to 1 MB, over two hours,
and keeps only the latest run. It stops on its own 60 s after the download ends.

```
S,ms,down,up,heap_free,heap_min,psram_free,rssi,wifi   every second
T,ms,gid,state,done,total,peers,down,up                 every second, each active torrent
E,ms,text                                               an event
```

`E` lines include:

- each engine command (`cmd magnet ...`) and aria2 event (`aria2 event 3 <gid>`)
- why aria2 dropped a peer, failed a piece's hash check or banned an IP (patch 0009)
- `wifi lost reason N`, `wifi back`, `gateway ping lost`, `gateway answers: trackers again`, `wifi stuck: ... rejoining`

## The board's commands

`bench` sends these over serial, one per line. They are handy by hand too.

| Command | Answer |
|---|---|
| `j` | `[state] {"down":…,"up":…,"sd":…,"ram":…,"ip":"…","list":[{"gid","name","state","done","total","peers","down","up","choosing"}…]}` |
| `A<do> <gid>` | `do` is `skip` (the file picker), `delete`, `pause` or `resume`. Answers `[act] <do> <gid>` |
| `R1 <max s> <tag>` | Starts the run log: `[runlog] n=<n> ms=<millis>` |
| `R0` | Stops it: `[runlog] stopped` |
| `L<n>` | Run n's lines, between `[runlog-begin n]` and `[runlog-end n]` (`[runlog-none n]` if it is not the latest) |
| `w` | Drops the Wi-Fi link, as a bad access point would: `[net] dropping the link`. It rejoins 3 s later |
| `magnet:?…` | Adds a magnet link |

The `examples/serial` commands work too: a `.torrent` path on the card, and
`p` / `r` / `x <gid>` and `q`.

## The link watchdog, and what the swarm found with it

The swarm first ran on ESPTorrent, through a range extender. There, the Wi-Fi
link sometimes stopped carrying traffic while the board stayed associated. The
driver reported nothing, so nothing reconnected. All 8 peers timed out
together, and the download sat at zero for 14 minutes, until the next real
drop. `examples/bench` carries both fixes:

- **The link watchdog** (`src/net.cpp`). The board pings its gateway every
  5 s. After 30 s with no reply, from a gateway that did answer before, it
  joins again.
- **Announcing when the network is back** (patch 0010). With no peers left,
  aria2 waits up to 2 minutes before it asks the tracker again. A request sent
  while the link was down also hangs until the tracker times out. Now the
  firmware bumps `a2_net_epoch()` on the gateway's first reply after a join.
  aria2 then stops any stuck tracker request and announces at once. It waits
  for that reply, not just the address: through the extender, connections
  made in the first second after a join hang.

| 512 MB, `fast:4,slow:2,flaky:2`, 30 ms (ESPTorrent) | Complete | Zero-speed s | After a Wi-Fi drop |
|---|---|---|---|
| Before | no (120 MB in 1 h) | 2690 | 14 min, until the next real drop |
| Watchdog | 2220 s | 181 | 110–134 s |
| Watchdog + patch 0010 | (void: the Mac's address changed) | longest 42 s | 30 s |

In the last run, 10 rejoins and drops in the first 27 minutes stalled the
download for no more than 42 s. Then the Mac's Wi-Fi rejoined with a new
address, so the run did not finish. That is why `bench` now checks for this.
