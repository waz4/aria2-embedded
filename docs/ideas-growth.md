# Growth ideas: getting aria2-embedded and ESPTorrent noticed

A launch plan for this library and for ESPTorrent, its flagship firmware. It
covers what comparable projects did, which channels to use and how, what to fix
in the repositories first, a dated checklist, and drafts to edit. Nothing here
has been posted, and no repository setting or topic has been changed: every
such step is a proposal for you to do.

Written on 2026-12-09. Star counts and Hacker News scores below were read that
day from the GitHub API and the HN Algolia API, unless a link says otherwise.

## Contents

1. [The short version](#1-the-short-version)
2. [Where things stand today](#2-where-things-stand-today)
3. [What worked for comparable projects](#3-what-worked-for-comparable-projects)
4. [Positioning: what to say, in one line](#4-positioning-what-to-say-in-one-line)
5. [Repository and README patterns that turn visits into stars](#5-repository-and-readme-patterns-that-turn-visits-into-stars)
6. [Publishing ESPTorrent](#6-publishing-esptorrent)
7. [Channels, one by one](#7-channels-one-by-one)
8. [Ranked launch plan](#8-ranked-launch-plan)
9. [Dated checklist](#9-dated-checklist)
10. [Drafts to edit](#10-drafts-to-edit)
11. [Risks, and how to frame torrenting](#11-risks-and-how-to-frame-torrenting)
12. [What to expect, and what to measure](#12-what-to-expect-and-what-to-measure)
13. [Sources](#13-sources)

---

## 1. The short version

The project has a strong story: *a full BitTorrent client, with DHT, magnets
and seeding, on a microcontroller with no Linux*. Stories of that shape reach
the Hacker News front page regularly (a shell and C compiler on an ESP32-S3
with no Linux: 327 points; a $1,600 ESP32 bowling-alley system: 2,935). What
holds it back today is not the idea but the storefront: the repository has
0 stars, no picture, no topics, no release, and its links to ESPTorrent lead to
a repository that does not exist yet.

The five actions that matter most, in order:

1. **Fix the dead ends before anyone arrives.** Publish ESPTorrent (a clean
   repository, see [section 6](#6-publishing-esptorrent)), so the README's links to
   it and to its measurements stop returning 404. Set the description, topics
   and social preview image.
2. **Make it tryable in two minutes.** GitHub Releases with prebuilt firmware,
   and a web flasher page (ESP Web Tools) for ESPTorrent and for a headless
   build that runs on any ESP32-S3 with 8 MB PSRAM. Every comparable firmware
   that took off has one.
3. **Show it moving.** A real photo, and a 20–30 s video/GIF: a magnet pasted on
   a phone, the board picking it up, the row filling. Plus one benchmark chart.
4. **One coordinated launch week.** Show HN on a Tuesday–Thursday morning US
   time, then r/esp32, the r/selfhosted megathread, r/embedded, a Hackaday tip
   with a Hackaday.io page, and pitches to the Espressif developer blog and
   Hackster, which covered WLED and ESP32 Bit Pirate.
5. **Get listed where people browse.** The PlatformIO Registry, awesome-esp,
   GitHub topics; and keep a steady drip of small releases and posts after the
   launch, because the first spike fades in about two days.

The rest of this document gives the reasons, the steps and the drafts.

---

## 2. Where things stand today

### aria2-embedded (github.com/waz4/aria2-embedded)

| | State on 2026-12-09 |
|---|---|
| Visibility | Public since 2026-12-08 |
| Stars / forks | 0 / 0 |
| Description | Set: "A real BitTorrent client for microcontrollers: aria2 ported to the ESP32-S3, …" |
| Topics | **None** |
| Social preview | **Default** (GitHub's generated card) |
| Releases | **None** |
| CI | **None** (no `.github/workflows`) |
| README image | **None**: text, code and tables only |
| Links to ESPTorrent | **404**: `github.com/waz4/ESPTorrent`, its `docs/measurements.md` and `docs/benchmarks/2026-12-08-feature-tests.md` |
| Registry | `library.json` files exist for all three libraries; not published |
| Open PR | [waz4/aria2-embedded#1](https://github.com/waz4/aria2-embedded/pull/1), the speed work (~450 KB/s) |

The README itself is good: a clear first line, an honest numbers table, a
"What limits the speed" section that HN readers will like, and a Linux-ISO
example run. It reads as a library reference, though, not a landing page. The
first screen has no picture and no "try it" path that doesn't involve a
toolchain.

### ESPTorrent (~/Documents/PlatformIO/Projects/ESPTorrent, local only)

Read only; nothing there was changed.

- **The product is launch-ready in spirit.** The README already has a centred
  hero, badges, a features table, screenshots of the web page, an architecture
  diagram, "What it took to run aria2 on an ESP32", a hardware table, a
  roadmap (which already lists "Prebuilt firmware in Releases, flashable from
  the browser (ESP Web Tools)") and a legal-use note.
- **Not committed yet:** `README.md`, `LICENSE`, `CONTRIBUTING.md`,
  `.github/` (a CI build matrix and two issue templates), and the media in
  `docs/media/`. About 30 tracked files have uncommitted changes.
- **The history carries another project.** It starts from "the V1 image display
  project this one started from" and still tracks an air-conditioner remote
  (`src/ac/`), its screen designs (`design/*.dc.html`), board bring-up code, a
  vendored copy of Arduino_GFX (321 files) and the aria2 port as it was before
  it moved here (`spikes/aria2-esp32`). An unrelated Raspberry Pi 5 enclosure
  (`enclosure/`, ~20 MB of STL/STEP) is in the working tree.
- **The hero image is a mockup.** `docs/media/board.png` is from the design
  files, and the README's own TODO says to replace it with a photo and a GIF.
- **No secrets in history.** `include/secrets.h` is ignored and never appears
  in `git log --all`; only `secrets.example.h` is tracked. The working-tree
  `include/secrets.h` holds real Wi-Fi details and must stay out of any new
  repository.
- `docs/measurements.md` and `docs/benchmarks/`, which this README links to,
  don't exist in the ESPTorrent tree yet.

---

## 3. What worked for comparable projects

### The numbers

| Project | What it is | Created | Stars (2026-12-09) |
|---|---|---|---|
| [Pi-hole](https://github.com/pi-hole/pi-hole) | Network ad blocker on a Raspberry Pi | 2014 | 62,642 |
| [Tasmota](https://github.com/arendst/Tasmota) | Local firmware for cheap smart plugs | 2016 (first commit Jan 2016) | 25,067 |
| [WLED](https://github.com/wled/WLED) | LED-strip firmware with a web UI | 2016 | 19,198 |
| [ESPHome](https://github.com/esphome/esphome) | YAML-to-firmware for ESP boards | 2018 | 12,254 |
| [ESP32 Marauder](https://github.com/justcallmekoko/ESP32Marauder) | Wi-Fi/BT tool firmware | 2019 | 13,376 |
| [Unleashed](https://github.com/DarkFlippers/unleashed-firmware) | Flipper Zero custom firmware | 2022 | 22,997 |
| [Bruce](https://github.com/BruceDevices/firmware) | ESP32 multi-tool firmware | 2024 | 7,588 |
| [ESP32 Bit Pirate](https://github.com/geo-tp/ESP32-Bit-Pirate) | ESP32-S3 hardware-hacking tool, web CLI | **Jul 2025** | **6,508** |
| [ESP32 Cheap Yellow Display](https://github.com/witnessmenow/ESP32-Cheap-Yellow-Display) | Docs + examples for one $15 board | 2023 | 4,680 |
| [aria2](https://github.com/aria2/aria2) (upstream) | The engine this ports | 2010 | 43,762 |

Star-history curves for any of these: `https://star-history.com/#owner/repo&Date`
(for example [Bit Pirate](https://star-history.com/#geo-tp/ESP32-Bit-Pirate&Date)).

### Hacker News results for comparable posts

From the [HN Algolia API](https://hn.algolia.com/api), points / comments:

| Post | Points | Comments | Lesson |
|---|---|---|---|
| [Show HN: I replaced a $120k bowling center system with $1,600 in ESP32s](https://news.ycombinator.com/item?id=48968606) (Jul 2026) | 2,935 | 359 | A human story and a price contrast in the title |
| [Show HN: ESP32 RC Cars](https://news.ycombinator.com/item?id=42901007) (Feb 2025) | 335 | 63 | Plain, physical, fun |
| [Show HN: Look Ma, No Linux: Shell, App Installer, Vi, Cc on ESP32-S3](https://news.ycombinator.com/item?id=46918429) (Feb 2026) | 327 | 40 | **"No Linux" on an S3 is our exact angle**; demo video in the README |
| [Show HN: Physical Pomodoro Timer with ESP32 and e-paper](https://news.ycombinator.com/item?id=43514383) (Mar 2025) | 315 | 68 | A finished object people want |
| [zclaw: personal AI assistant in under 888 KB, running on an ESP32](https://news.ycombinator.com/item?id=47100232) (Feb 2026) | 284 | 148 | "X in a tiny size" framing |
| [ESP32 Bit Pirate, a hardware hacking tool with WebCLI](https://news.ycombinator.com/item?id=48409306) (Jun 2026) | 211 | 46 | Web flasher + web UI; posted twice, 211 then [121](https://news.ycombinator.com/item?id=49587465) |
| [Show HN: Esp32sim – Run ESP32 firmware in the browser](https://news.ycombinator.com/item?id=50131189) (Oct 2026) | 212 | 50 | Tryable without hardware |
| [Guitar amp and effects pedal on the Waveshare ESP32-S3-Touch-AMOLED-2.06](https://news.ycombinator.com/item?id=49852600) (Sep 2026) | 163 | 85 | **Same board family as ESPTorrent** |
| [CapibaraZero: a cheap alternative to FlipperZero based on ESP32-S3](https://news.ycombinator.com/item?id=41852821) (Oct 2024) | 409 | 79 | "Cheap alternative to X" |
| [Show HN: I wrote a BitTorrent Client from scratch](https://news.ycombinator.com/item?id=44265851) (Jun 2025) | 211 | 55 | Top questions: *DHT? magnets?* We have both |
| [Show HN: I wrote a new BitTorrent tracker in Elixir](https://news.ycombinator.com/item?id=44323253) (Jun 2025) | 394 | 72 | BitTorrent topics are welcome on HN |
| [Show HN: Synapse, a full featured BitTorrent client in Rust](https://news.ycombinator.com/item?id=16504504) (2018) | 195 | 71 | |
| [Aria2: CLI downloader for HTTP, FTP, torrents, metalinks](https://news.ycombinator.com/item?id=11448512) (2016) | 179 | 40 | aria2 itself has goodwill there |
| Pi-hole, posted by others [many times](https://news.ycombinator.com/item?id=18075159) (2017–2025) | 438–849 each | 200–400 | Users, not the author, kept reposting it |
| [WLED Project](https://news.ycombinator.com/item?id=34105815) (2022, by a user) | 232 | 82 | Six years after it started: the long tail |

### Patterns worth copying

**1. A cheap, specific board turned into something you'd otherwise buy.**
Tasmota began in January 2016 as "Sonoff-MQTT-OTA", to free one cheap
cloud-bound plug ([Tasmota docs](https://tasmota.github.io/docs/About)).
WLED turns a $5 board into an LED controller. Bit Pirate turns any ESP32-S3
with 8 MB flash into a bus pirate. ESPTorrent turns a board of roughly $30 (check the current
Waveshare price before quoting it) into a torrent box. Lead with the board and the outcome, not the port.

**2. A browser installer is the norm, not a nice-to-have.**
ESP Web Tools came out of ESPHome in June 2021 and WLED and ESPEasy adopted it
for onboarding at once ([Home Assistant blog](https://www.home-assistant.io/blog/2021/06/16/power-up-your-esp-projects);
[esp-web-tools](https://github.com/esphome/esp-web-tools)). Bit Pirate's
[web flasher](https://geo-tp.github.io/ESP32-Bit-Pirate/webflasher/) installs
in one click ([LinuxGizmos](https://linuxgizmos.com/esp32-bit-pirate-update-adds-wifi-hotspot-mode-pirate-assistant-and-webflasher/)).
"You need PlatformIO and several minutes of ESP-IDF compiling" loses most
visitors at step one.

**3. Coverage compounds when you give writers something to embed.** Bit
Pirate, 17 months old, has write-ups on [Hackaday.io](https://hackaday.io/project/204122-esp32-bit-pirate),
[Hackster](https://www.hackster.io/news/the-esp32-bit-pirate-project-gets-in-browser-web-app-support-lora-mode-and-promises-more-to-come-122b3a07d4e0),
the [Espressif developer blog](https://developer.espressif.com/blog/2026/08/esp32-bit-pirate/),
[InfoQ](https://www.infoq.com/news/2026/09/esp32-bitpirate-web/),
[element14](https://community.element14.com/members-area/b/blog/posts/esp32-bit-pirate-a-browser-based-hardware-debugging-ecosystem-around-esp32),
[RTL-SDR.com](https://www.rtl-sdr.com/esp32-bus-pirate-update-brings-waterfall-displays-cellular-modem-support-and-external-radio-expander/)
and [LinuxGizmos](https://linuxgizmos.com/esp32-bus-pirate-turns-low-cost-boards-into-multi-protocol-debugging-tools/).
Each update (web flasher, LoRa mode, hotspot mode) was a fresh reason to write
again. Espressif's blog also profiled [WLED](https://developer.espressif.com/blog/2025/01/wled-powered-by-the-community/).
Plan *several* newsworthy releases, not one.

**4. The author's write-up drives the growth, then users take over.** Pi-hole's
author published a long install guide; Lifehacker wrote about it four times,
and he says he spent $0 on marketing
([SE Daily interview](https://softwareengineeringdaily.com/2018/05/29/pi-hole-ad-blocker-hardware-with-jacob-salmela/);
[Wikipedia](https://en.wikipedia.org/wiki/Pi-hole)). Pi-hole's best HN posts
were by other people. The job of launch week is to give future reposters a
page worth reposting.

**5. An ecosystem host multiplies reach.** ESPHome grew inside Home Assistant
and was bought by Nabu Casa in 2021, which hired its maintainers
([announcement](https://www.home-assistant.io/blog/2021/03/18/nabu-casa-has-acquired-esphome)).
The closest equivalent here: an aria2 JSON-RPC-compatible endpoint, so existing
aria2 front-ends and *arr-style tooling could drive the board (idea, see
[section 8](#8-ranked-launch-plan)).

**6. "Many boards" beats "one board".** Bruce, Marauder and Bit Pirate list
many devices in their topics and flashers. ESPTorrent supports two Waveshare
boards; a headless build for any ESP32-S3 N16R8 devkit plus an SD breakout
widens the audience from "owners of one $30 board" to "anyone with an $8
devkit", which is a large share of r/esp32.

**7. What HN commenters ask, so the first comment answers it.** On the 2025
BitTorrent Show HN the top questions were DHT, magnets and NAT traversal. On
BreezyBox: memory model, "could it run on the RP2350?", instant-on. Expect here:
*Why not a Pi Zero 2 W? How fast? Power draw? VPN? Is this for piracy?
What did you have to patch?*

---

## 4. Positioning: what to say, in one line

The two repositories should tell one story with two entry points:

| | aria2-embedded | ESPTorrent |
|---|---|---|
| Who it's for | Firmware developers | Makers, self-hosters, data hoarders |
| Hook | "aria2, the real BitTorrent engine, as a library for microcontrollers" | "A pocket torrent box: a full BitTorrent client on a $30 ESP32 board, no Linux" |
| Proof | ~450 KB/s, 34 KB internal RAM, exFAT past 5 GiB, survives power cuts | Video of the board; phone UI screenshots |
| Call to action | `lib_deps`, PlatformIO Registry | "Install from your browser" button |

Taglines to test (pick one per channel; numbers must match the README):

- "BitTorrent on a microcontroller. Not a toy: DHT, magnets, seeding, ~450 KB/s."
- "Look ma, no Linux: a full torrent client on an ESP32-S3."
- "aria2, ported to a chip with 512 KB of RAM."
- "Paste a magnet on your phone, walk away. A $30 board does the rest."

Words to avoid: "pirate", "free movies", "seedbox killer", names of trackers or
copyrighted titles. See [section 11](#11-risks-and-how-to-frame-torrenting).

---

## 5. Repository and README patterns that turn visits into stars

### For both repositories

| Item | Why | How |
|---|---|---|
| **Hero media, above the fold** | People decide in seconds; every top comparable has a photo or video first | A real photo of the board mid-download, then a ≤30 s MP4 (GitHub plays MP4 inline when dragged into the README editor) or a ≤5 MB GIF |
| **One-line hook under the title** | It's what gets quoted on social and in the repo card | See [section 4](#4-positioning-what-to-say-in-one-line) |
| **Benchmark chart** | One picture of "how fast" answers the first question | A bar chart (SVG in `docs/media/`): Arduino prebuilt 170–300 KB/s vs `*_fast` ~450 KB/s, optionally a Pi Zero 2 W running aria2 for scale |
| **3-step quick start** | Lowers the bar from "toolchain" to "browser" | 1. Click *Install*. 2. Join the setup hotspot. 3. Paste a magnet |
| **Badges, few and true** | Signal life and licence | Build status, latest release, licence, PlatformIO Registry version. Skip vanity badges |
| **Social preview image** | It is the picture on HN, Reddit, X, Bluesky, Mastodon and Slack | 1280×640 PNG/JPG under 1 MB ([GitHub docs](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/customizing-your-repositorys-social-media-preview)): the board photo, the tagline, "ESP32-S3 · aria2 · no Linux" |
| **Releases with prebuilt firmware** | Gives "Watch → Releases" a reason, shows activity, feeds the flasher | A tag-triggered workflow that builds each environment, merges bootloader + partitions + app with `esptool.py merge_bin`, and attaches the `.bin`s plus SHA-256 sums |
| **Web flasher** | The biggest single conversion lever for firmware ([section 3](#3-what-worked-for-comparable-projects), pattern 2) | GitHub Pages site with `<esp-web-install-button manifest="…">`. Works in Chrome/Edge over HTTPS. Add Improv Wi-Fi later so Wi-Fi is set from the same page |
| **Topics** | GitHub topic pages and search | See the list below |
| **Description + website field** | The repo card on search and topic pages | Point "website" at the flasher page |
| **"Used by" / gallery** | Social proof once others build on it | A `docs/showcase.md` or Discussions category for builds |
| **Discussions on** | A place for "it works on my board" posts that aren't issues | Enable GitHub Discussions with "Show and tell" and "Boards" categories |
| **Good first issues** | Converts stargazers into contributors | Port to ESP32-P4/S31, a headless env, an RPC shim, docs translations |

**Proposed topics** (not applied). aria2-embedded:
`bittorrent`, `torrent`, `aria2`, `esp32`, `esp32-s3`, `platformio`,
`arduino`, `esp-idf`, `embedded`, `microcontroller`, `psram`, `exfat`,
`dht`, `magnet-links`, `freertos`.
ESPTorrent: `bittorrent`, `torrent-client`, `esp32-s3`, `lvgl`, `amoled`,
`self-hosted`, `waveshare`, `handheld`, `web-ui`, `aria2`, `esp-web-tools`,
`datahoarder`.

**Proposed description** for aria2-embedded (already close): "aria2's
BitTorrent engine on a microcontroller: magnets, DHT, seeding and exFAT on an
ESP32-S3, ~450 KB/s. Engine behind ESPTorrent."

### Specific to aria2-embedded's README

- Move "It is the engine behind ESPTorrent" up next to a picture of ESPTorrent:
  the library has no visual of its own, so borrow the flagship's.
- Add a "Try it without building" line pointing to a prebuilt `examples/serial`
  binary on Releases and the flasher.
- Add a two-line "Why not just use a Raspberry Pi?" answer (honest: the Pi is
  the practical choice; this is for when you want a microcontroller's instant-on,
  battery life and simplicity, or to embed torrenting in your own device).
- Add a "Built with aria2-embedded" section (ESPTorrent first; invite others).
- See the full proposed hero in [section 10.5](#105-proposed-readme-hero-for-aria2-embedded).

### Arduino Library Manager and PlatformIO Registry

- **PlatformIO Registry: yes.** The `library.json` files are ready.
  `pio pkg publish --type library` from each library folder, in dependency
  order (`fatfs_exfat`, `aria2`, `aria2_embedded`), then bump `version` for each
  republish ([docs](https://docs.platformio.org/en/latest/core/userguide/pkg/cmd_publish.html)).
  Check first with `pio pkg pack` that the archive excludes `upstream/` (aria2
  is fetched by `fetch.py`), and that a fresh project with only
  `lib_deps = <owner>/aria2_embedded` builds. Publishing can't be undone after
  72 hours, so do one dry run on a test name or keep it private first.
  Note that names like `aria2` and `fatfs_exfat` are generic; publishing under
  your owner namespace is fine, but consider `aria2-esp32`-style names to avoid
  confusion with the upstream project.
- **Arduino Library Manager: not now.** It needs a `library.properties` at the
  repository root, one library per repo, and passes through Arduino Lint
  ([FAQ](https://github.com/arduino/library-registry/blob/main/FAQ.md)). This
  project needs three libraries, a build-time fetch of aria2, an exFAT FatFs
  that replaces the framework's, and ESP-IDF settings for full speed. The
  Arduino IDE can't do the last two. Say in the README that PlatformIO is
  required and why; revisit if a single-archive Arduino build becomes possible.

---

## 6. Publishing ESPTorrent

ESPTorrent is the flagship and the thing people will share, and the library's
README already links to it. Until it is public, every visitor who clicks
through hits a 404. What it would take:

**Recommended: a fresh repository with clean history.**
The local history begins with an unrelated display project, tracks an
air-conditioner remote, a vendored graphics library and the pre-split aria2
port, and has ~30 uncommitted changes. Rewriting that history is more work than
starting clean, and a clean repository reads better ("first commit: ESPTorrent
1.1"). Keep the old repository locally as an archive.

Steps:

1. **Decide the layout.** Make `torrent/` the repository root (it is the
   firmware), and add `docs/`, `design/torrent/`, `assets/`, `tools/assets/`
   and `.github/` from the current root. Leave out `src/ac`, `src/bringup`,
   the AC designs, `enclosure/rpi5-…`, `images/`, `data/`, `backup/`,
   `00000.log`, `convert_image.py`, `send_image.py`.
2. **Depend on aria2-embedded instead of `spikes/aria2-esp32`.** A git
   submodule (`lib/aria2-embedded`) or `lib_deps =
   https://github.com/waz4/aria2-embedded.git#v0.x` once it has tags. This
   makes ESPTorrent the showcase of the library rather than a fork of it, and
   every ESPTorrent build becomes a "used by".
3. **Shared drivers.** `src/hal` (display, touch, keys, RTC) is shared with the
   other project; copy the files ESPTorrent uses into the new repo. For the
   vendored `lib/GFX_Library_for_Arduino` and `lib/Arduino_DriveBus`, use
   `lib_deps` with pinned versions if the local copies have no changes; if they
   were patched, keep them as vendored folders with their licences and a note
   saying what changed.
4. **Fix README placeholders**: `git clone https://github.com/<you>/ESPTorrent`,
   links into `spikes/aria2-esp32/…`, and replace the mockup `board.png` with
   a photo and screen captures (its own TODO comment already says this).
5. **Add the missing docs** that aria2-embedded links to:
   `docs/measurements.md` and `docs/benchmarks/2026-12-08-feature-tests.md`
   (or move them into aria2-embedded and change its links).
6. **Secrets check before the first push.** `include/secrets.h` holds real
   Wi-Fi details: confirm it is in `.gitignore` of the new repo and not
   staged; run `git ls-files | grep -i secret` (expect only
   `secrets.example.h`) and a secret scanner such as `gitleaks detect` over
   the new tree. Check `docs/media/*` screenshots for SSIDs, IPs or the web
   password, and the QR-code screen capture in particular: it encodes a
   sign-in.
7. **Licences.** ESPTorrent is GPL-3.0-or-later, aria2 GPL-2.0-or-later
   (compatible in that direction). Fonts (Inter, JetBrains Mono, Doto: OFL) and
   Lucide icons (ISC) need their licence files if the generated C assets are
   committed. The Waveshare board name in the README is fine; don't use
   Waveshare's or Espressif's logos in the hero or the social card.
8. **CI and release.** The untracked `.github/workflows/build.yml` already
   builds three environments and uploads `firmware.bin`. Extend it: on a tag,
   merge binaries per environment, attach them to a Release, and publish the
   ESP Web Tools manifest to GitHub Pages. The `*_fast` environments build
   ESP-IDF from source and take several minutes: cache `~/.platformio` and
   the IDF build directory.
9. **First release: v1.1.0** (after 1.0.1), named for the speed doubling, with
   the photo, the GIF and a short changelog.

Effort guess: one focused day for steps 1–7, half a day for 8–9.

---

## 7. Channels, one by one

Times are in UTC. US Eastern is UTC−5 in winter.

### Hacker News (Show HN): the main event

- **Rules** ([Show HN guidelines](https://news.ycombinator.com/showhn.html)):
  it must be something people can try; no landing pages or sign-up walls; title
  starts with "Show HN:". Don't ask friends to upvote or comment, and don't
  share the link asking for votes: HN detects voting rings and kills the post.
- **What to link:** the ESPTorrent repository (the thing people can hold and
  try), with the first comment linking aria2-embedded as the reusable engine.
  If ESPTorrent can't be public in time, link aria2-embedded with the headless
  web flasher as "try it".
- **When:** Tuesday to Thursday, 13:00–15:00 UTC (8–10 am US Eastern) is the
  common advice ([HN launch guide, dev.to](https://dev.to/dfarrell/how-to-crush-your-hacker-news-launch-10jk)).
  Avoid days with Apple/OpenAI-sized news. December holidays are slow: aim for
  mid-January 2027, or before 2026-12-18 at the latest.
- **Title:** under 80 characters, concrete, no superlatives. Drafts in
  [section 10.1](#101-show-hn).
- **First comment:** post it within a minute. Story, what it does, the numbers,
  what was hard, honest limits, what you want feedback on.
- **During:** answer every comment for the first 4–6 hours, kindly, with
  numbers. Don't argue about piracy; restate the legal-use framing once.
- **If it flops** (no traction in 2 hours): don't delete it. You may post
  again after a few weeks with a real change (Bit Pirate's two posts scored 211
  and 121). HN moderators sometimes offer a "second chance" pool for good Show
  HNs; you can email hn@ycombinator.com to ask, once.

### Reddit

Read each subreddit's current rules on the day: they change (r/selfhosted moved
new projects into a weekly megathread in 2026). Post from your own account,
reply to comments, and don't cross-post the same text everywhere on the same
hour: stagger over a few days and write for each audience.

| Subreddit | Audience and angle | Notes |
|---|---|---|
| **r/esp32** | Makers. "I made a thing!" flair. Lead with the photo/video, then how the ESP32 is involved | The community asks that show-and-tell posts "emphasise the tell": details, how the ESP32 is used, source links ([community post](https://thehiveindex.com/communities/r-esp32/)) |
| **r/selfhosted** | Self-hosters. Angle: "a torrent box that needs no server" | New projects (under 3 months) go in the weekly New Project Megathread; standalone posts are removed. Include an AI-involvement note ([Q2 2026 mod post via mirror](https://redlib.kylrth.com)) |
| **r/embedded** | Firmware engineers. Angle: the port: PSRAM `new`, 64-bit FatFs offsets, TCP window, contiguous files | Technical write-up, no product talk. A blog post works better than a repo link |
| **r/DataHoarder** | Collectors. Angle: low-power always-on fetcher for Linux ISOs, datasets and Internet Archive collections | Check rules on self-promotion; keep to legal datasets. Don't post in r/Piracy |
| **r/homelab** | Angle: "the smallest node in my homelab" | Photo-driven |
| **r/arduino**, **r/PlatformIO** | Library users | Lighter, later |
| **r/opensource**, **r/coolgithubprojects** | General | Low effort, low yield; fine on D+3 |

### Hackaday, Hackster and the hardware press

- **Hackaday tip line:** [hackaday.com/submit-a-tip](https://hackaday.com/submit-a-tip/)
  or tips@hackaday.com. They want "what, why and how", and a header photo; a
  bare emailed essay is the hardest to feature. Put the full write-up on
  **Hackaday.io** first and send the link
  ([How best to get your project on Hackaday](https://hackaday.com/2021/04/27/how-best-to-get-your-project-on-hackaday/)).
  If not picked up, resend later with news. Draft in [section 10.3](#103-hackaday-tip).
- **Hackster.io News** covers ESP32 firmware updates regularly (Bit Pirate,
  twice). Publish a Hackster project page and use their contact form.
- **Espressif developer blog / newsletter**: they profiled WLED and Bit Pirate.
  Pitch via their developer-relations contacts or the ESP32 forum
  ([esp32.com](https://esp32.com/)), where Bit Pirate also posted. An
  aria2-on-S3 port is exactly the "look what the S3 can do" story they publish.
- **CNX Software, LinuxGizmos, element14, TorrentFreak** (the last one covers
  BitTorrent tech, not only legal news: frame it as a technical curiosity).
- **Waveshare**: they promote community projects for their boards; a feature
  on their wiki or social channels reaches exactly the buyers of this board.

### YouTube makers to pitch

Pitch with a 2-line email, the video clip, and an offer to answer questions.
Don't ask for a review; offer something they can film in an afternoon (the
web flasher makes that possible).

| Channel | Why they fit |
|---|---|
| Andreas Spiess ("the guy with the Swiss accent") | Measures and compares ESP32s; would love the TCP-window story and a power-draw measurement |
| Brian Lough (witnessmenow) | Runs the Cheap Yellow Display project, streams ESP32 builds, likes web flashers |
| atomic14 (Chris Greening) | Deep ESP32-S3 videos, posts on HN himself, makes S3 hardware |
| Volos Projects | Short visual builds on Waveshare/LilyGO AMOLED boards |
| DroneBot Workshop | Long beginner tutorials; good for a later "build your own torrent box" |
| Jeff Geerling | Self-hosting + small hardware; "Pi vs microcontroller" angle |
| Hardware Haven, Techno Tim, Wolfgang's Channel | Homelab/self-hosted audiences; "smallest torrent box" angle |
| Upir, Bitluni | Visual, playful hardware; less likely but high reach |

### Social: X, Bluesky, Mastodon

- Post the 20–30 s video natively (not a YouTube link) with one line and the
  repo link in a reply. Tag `@EspressifSystem` / Espressif's Bluesky account,
  Waveshare, PlatformIO and LVGL: those accounts reshare community work.
- Mastodon: fosstodon.org or hachyderm.io; hashtags `#ESP32 #embedded
  #opensource #selfhosted`. Bluesky has an active embedded/maker crowd and
  custom feeds for electronics.
- Thread idea for D+2: "7 things I had to patch to run aria2 on a
  microcontroller", one per post, each with a number.

### Lists and discovery

- **awesome-esp** ([agucova/awesome-esp](https://github.com/agucova/awesome-esp)):
  a PR adding both projects under Firmware/Libraries. Check that it's still
  maintained; otherwise look for an active ESP32 list.
- **awesome-selfhosted**: has a BitTorrent section, but lists server software
  with Docker/Linux installs; ESPTorrent probably doesn't fit its criteria.
  Read the contribution guide before trying.
- **awesome-embedded**, **awesome-lvgl**-style lists, LVGL's own project
  showcase (ESPTorrent uses LVGL 9.6).
- **GitHub Trending** can't be applied for: it ranks repositories by stars in a
  short window. A good launch day (100–300 stars in 24 h) is often enough for
  the C++ daily list, which then brings a second wave. That is the main reason
  to concentrate launch traffic on one repository and one day.
- **PlatformIO Registry** (above). Its search shows up in VS Code's PIO home.

### Owned channels

- A short blog post (your site, dev.to or Hackaday.io) with the technical
  story: HN and r/embedded prefer a write-up to a README, and the post becomes
  the link others reshare.
- GitHub Releases with notes and media for every meaningful change: each one is
  a new post for Hackster/Espressif/socials.

---

## 8. Ranked launch plan

Ranked by expected effect per hour of work.

| # | Action | Effect | Effort | Why this rank |
|---|---|---|---|---|
| 1 | **Fix dead ends**: publish ESPTorrent cleanly, add the measurement docs, topics, description, social preview | Prevents losing every visitor | 1–1.5 days | Everything else sends people here |
| 2 | **Prebuilt releases + ESP Web Tools flasher** (ESPTorrent envs, plus a headless build for generic ESP32-S3 N16R8 + SD) | Biggest conversion lever; makes the Show HN eligible and the YouTube pitch filmable | 1–2 days | Every comparable that grew has one |
| 3 | **Hero media**: photo, 20–30 s video, benchmark chart, new README heroes | Makes every channel work better | ½–1 day | HN, Reddit and press all need a picture |
| 4 | **Show HN** with a prepared first comment, then a staggered Reddit week | The spike that can reach Trending | 1 day of attention | Highest single-day reach |
| 5 | **Hackaday.io page + tip; Hackster; Espressif pitch** | Durable coverage, reposted for months | ½ day | These outlets drove Bit Pirate's second wave |
| 6 | **PlatformIO Registry** (and the `lib_deps` one-liner in the README) | Steady trickle of developer users | 2–3 h | Low effort, permanent |
| 7 | **YouTube pitches** (3–5 channels) | Large, slow, uncertain | 2 h + follow-ups | Needs #2 and #3 first |
| 8 | **Follow-up releases as news**: e.g. stall fix, ESP32-P4 port, aria2 RPC compatibility, WireGuard | A reason to post again every 4–8 weeks | Ongoing | Coverage compounds |
| 9 | **Awesome-lists, social threads, Discussions, good-first-issues** | Long tail, contributors | 2–3 h | Cheap |
| 10 | **Ideas with bigger upside, later**: a 3D-printable case (the roadmap has it), a Crowd Supply/Tindie kit, an aria2 JSON-RPC shim so AriaNg and other front-ends work, RSS auto-add | Opens new audiences | Days–weeks | After you see which audience bites |

Things deliberately *not* recommended: Product Hunt (wrong audience for
firmware), paid promotion, star-exchange groups or bought stars (GitHub removes
them and it poisons the HN thread), and posting in piracy communities.

---

## 9. Dated checklist

**D = Show HN day**, a Tuesday–Thursday. Suggested: Tue 2027-01-12 or Wed
2027-01-13 (after the holidays; the December slot closes around 2026-12-17).
Days before D are working days you choose; the order matters more than the
dates.

### D−21 to D−10: make it real

- [ ] Merge [waz4/aria2-embedded#1](https://github.com/waz4/aria2-embedded/pull/1) (speed work); tag `v0.2.0`.
- [ ] If the stall fix from the other session lands, tag `v0.2.1`; otherwise keep the "known issue" note honest in the README.
- [ ] Create the clean ESPTorrent repository ([section 6](#6-publishing-esptorrent)), private at first.
- [ ] Switch ESPTorrent to aria2-embedded as a dependency; build all environments in CI.
- [ ] Add a headless environment (web UI only) for a generic ESP32-S3 N16R8 devkit + SD breakout; test it on a real devkit.
- [ ] Release workflow: merged binaries per environment, SHA-256 sums, a draft Release.
- [ ] GitHub Pages flasher with ESP Web Tools; test on Chrome and Edge, macOS and Windows, with a board that has never been flashed.
- [ ] Measure and write down power draw (idle, downloading, screen on/off) and the file-to-phone transfer speed: both will be asked.

### D−9 to D−4: make it look right

- [ ] Photograph the board (daylight, plain background, screen mid-download, a phone beside it showing the web page).
- [ ] Record the 20–30 s video ([script](#104-video-script-4560-s)); export MP4 (≤10 MB) and a GIF (≤5 MB).
- [ ] Make the benchmark chart SVG and the 1280×640 social preview images for both repositories.
- [ ] Apply the README heroes ([section 10.5](#105-proposed-readme-hero-for-aria2-embedded)); fix every link; run a link checker.
- [ ] Write the blog post / Hackaday.io page (the technical story, ~1,500 words, with the chart and photos).
- [ ] Ask 2–3 friends to follow the README cold on their own board and time it. Fix what they trip on. (Ask for testing, never for votes.)

### D−3 to D−1: switch on

- [ ] Make ESPTorrent public; publish Release `v1.1.0` and aria2-embedded `v0.2.x`.
- [ ] Set descriptions, website fields, topics and social previews (proposed in [section 5](#5-repository-and-readme-patterns-that-turn-visits-into-stars)).
- [ ] Enable Discussions; add 3–5 `good first issue`s; check issue templates.
- [ ] Publish the PlatformIO Registry packages; verify a clean project builds from the registry.
- [ ] Re-read the Show HN and Reddit drafts; re-check each subreddit's rules.
- [ ] Clear your calendar for D, 13:00–21:00 UTC.

### D: Show HN

- [ ] ~13:30 UTC: submit Show HN; post the first comment within a minute.
- [ ] Answer every comment for 6 hours; note recurring questions for an FAQ.
- [ ] Post the video on X/Bluesky/Mastodon around 16:00 UTC, linking the repo (not the HN thread).
- [ ] Don't post on Reddit yet: keep the day's traffic on one front page.

### D+1 to D+7: widen

- [ ] D+1: r/esp32 ("I made a thing!"); add an FAQ section to the README from HN questions.
- [ ] D+1: Hackaday tip with the Hackaday.io link; Hackster project page and news tip.
- [ ] D+2: r/selfhosted (weekly megathread comment, with AI-involvement note); social thread "7 things I had to patch".
- [ ] D+3: r/embedded (link the technical write-up).
- [ ] D+3: email the Espressif developer blog / DevRel and Waveshare.
- [ ] D+4: r/DataHoarder (if rules allow), r/homelab.
- [ ] D+5: awesome-list PRs; LVGL showcase submission.
- [ ] D+5 to D+7: pitch 3–5 YouTube channels, each a personal email.
- [ ] D+7: write down stars, clones, flasher visits, referrers (Insights → Traffic) for the retrospective.

### D+8 to D+60: keep the line busy

- [ ] Reply to every issue within a day for the first month; first-time contributors remember it.
- [ ] Ship a small release every 2–4 weeks with a GIF in the notes.
- [ ] D+30: a "one month later" post (what users built, what changed); a good moment for a second Hackaday/Hackster tip.
- [ ] D+30 to D+60: one bigger news item (ESP32-P4 or S31 port, RPC compatibility, WireGuard, a case) and, with it, a second HN submission if there's a real change.

---

## 10. Drafts to edit

Numbers are from the README as of 2026-12-09; update them if the speed work or
the stall fix changes them. Replace `<…>` placeholders.

### 10.1 Show HN

**Title options** (pick one; all under 80 characters):

1. `Show HN: ESPTorrent – a full BitTorrent client on an ESP32-S3, no Linux`
2. `Show HN: I ported aria2 to a microcontroller – BitTorrent on an ESP32-S3`
3. `Show HN: A pocket torrent box: aria2 on a $30 ESP32 board with a touch screen`

Recommendation: **#1** if linking ESPTorrent, **#2** if linking aria2-embedded.
Avoid "the first", "the fastest", and emoji.

**First comment:**

> Hi HN. This is a BitTorrent client running on an ESP32-S3: a microcontroller
> with 512 KB of internal RAM and 8 MB of PSRAM, no Linux, no MMU. It's
> aria2 1.37, trimmed to BitTorrent and patched to run on the chip, with a
> small engine around it, and ESPTorrent is a firmware that puts that engine
> behind a 1.8" AMOLED touch screen and a web page for your phone.
>
> What it does: magnet links and .torrent files, DHT, trackers, peer exchange,
> choosing files before downloading, seeding to a ratio, speed limits, and
> downloads straight to a microSD card (FAT32, or exFAT for files over 4 GB;
> I've tested past 5 GiB). It survives power cuts and comes back at the same
> progress. Finished files can be downloaded from the board over Wi-Fi.
>
> Numbers, on home 2.4 GHz Wi-Fi: about 450 KB/s with ~6 peers; a magnet's
> file list in 30 s to 3 min; aria2 itself uses ~34 KB of internal RAM. Power
> draw: <measured figure>.
>
> The interesting parts were:
> - Every C++ `new` had to go to PSRAM. aria2 makes lots of small objects;
>   in internal RAM it left 328 bytes free and the Wi-Fi driver crashed once
>   peers connected.
> - Speed was capped not by the CPU but by the TCP receive window: Arduino's
>   prebuilt lwIP has 5.7 KB, which limits each peer to 40–115 KB/s at
>   internet RTTs. Building ESP-IDF from source with 32 KB nearly doubled it.
> - FAT's rename() won't replace an existing file, so aria2's save-by-rename
>   silently saved only once. Files over 2 GiB needed a 64-bit path straight
>   into FatFs, past ESP-IDF's 32-bit off_t.
> - Writing 16 KB per SD command, a 2 MB block cache in PSRAM and reserving
>   each file as one contiguous run made the card stop being the bottleneck.
>
> Limits, honestly: one known issue where downloads stall for 1–4 minutes on
> the fast build (I think it's Wi-Fi RX buffers held by lwIP; working on it).
> No TLS, so HTTPS trackers and web seeds don't work. No VPN. It's tested on
> two Waveshare boards and, headless, on <devkit>. A Raspberry Pi Zero 2 W
> running Transmission is the practical choice for most people; this is about
> what fits on a microcontroller, instant-on and on a battery.
>
> You can flash it from the browser: <flasher URL>. The engine is a separate
> PlatformIO library if you want torrents in your own device:
> https://github.com/waz4/aria2-embedded
>
> Please use it for things you're allowed to share: Linux ISOs, Creative
> Commons films, public datasets. I'd love feedback on the port, and ideas for
> the next board (ESP32-P4?).

(About 420 words. Shorter is fine; keep the "interesting parts" and "limits".)

**Answers to prepare** (keep in a text file for the day):

- *Why not a Pi Zero?* — See above; add the measured power figure and boot time.
- *Is this for piracy?* — "It's a general-purpose client, like Transmission or
  qBittorrent. The demo is Debian; the README asks people to use it for legal
  content." Then move on.
- *VPN?* — Not yet; WireGuard on ESP32 exists as an ESP-IDF component, and
  it's on the list. Until then, assume your IP is visible to peers like with
  any client.
- *Seeding / being a good peer?* — Yes, to a ratio; per-torrent "don't seed".
- *Security of the web UI?* — Password sign-in, LAN only, plain HTTP; don't
  expose it to the internet.
- *Licence?* — GPL-2.0-or-later (engine, like aria2), GPL-3.0-or-later
  (ESPTorrent).
- *Did you use AI?* — Say how you used it, plainly.

### 10.2 Reddit post (r/esp32, flair "I made a thing!")

**Title:** `I got a full BitTorrent client (aria2) running on an ESP32-S3 with a touch screen: magnets, DHT, seeding, ~450 KB/s`

**Body:**

> [video]
>
> This is ESPTorrent, a torrent box on a Waveshare ESP32-S3-Touch-AMOLED-1.8.
> You paste a magnet on your phone (the board serves a web page) or pick a
> `.torrent` from the SD card, choose which files you want, and it downloads
> to the card. It keeps going on battery and picks up where it left off after
> a power cut.
>
> **How the ESP32 is involved:** it runs aria2 1.37, the real desktop engine,
> in its own FreeRTOS task, plus LVGL for the screen and a small HTTP server,
> all at once. 8 MB of PSRAM is required: every C++ allocation goes there,
> because aria2 drained internal RAM in seconds. The library is separate if
> you want to put torrents in your own project:
> https://github.com/waz4/aria2-embedded
>
> **Numbers:** ~450 KB/s with ESP-IDF built from source (the TCP window in
> Arduino's prebuilt libs caps you at 170–300 KB/s); ~34 KB of internal RAM
> for aria2; exFAT tested past 5 GiB.
>
> **Try it:** browser flasher: <URL> (Chrome/Edge). Source and build steps:
> <ESPTorrent URL>. A headless build runs on a plain ESP32-S3 N16R8 devkit with
> an SD breakout.
>
> Happy to answer anything about the port. Please keep it to legal torrents
> (Linux ISOs, CC films, datasets).

**r/selfhosted megathread version:** lead with "a torrent box that needs no
server: no Docker, no Pi, 1 W-class power <check measured value>", link the
web UI screenshots, and add: "AI involvement: <say how you used Claude Code>".

**r/embedded version:** title "Porting aria2 (350 C++ files, exceptions, RTTI)
to an ESP32-S3: what broke and what it took", body = the four "interesting
parts" from the HN comment, with the write-up link, and no product talk.

### 10.3 Hackaday tip

**Subject:** `aria2 BitTorrent client ported to the ESP32-S3: pocket torrent box with AMOLED and phone UI`

**Body:**

> Hi Hackaday,
>
> I ported aria2, the desktop download utility, to the ESP32-S3, and built
> ESPTorrent on it: a handheld torrent box with a 1.8" AMOLED touch screen and
> a web page for your phone. It does magnets, DHT, trackers, file picking and
> seeding, downloads to microSD (exFAT, files over 4 GB), and survives power
> cuts. About 450 KB/s on home Wi-Fi.
>
> Why: to see if a full BitTorrent client fits on a microcontroller with no
> Linux. How: every C++ `new` redirected to PSRAM, a hand-written aria2
> config, FatFs rebuilt with exFAT and a 64-bit write path, and ESP-IDF built
> from source with a larger TCP window, which nearly doubled the speed.
>
> Write-up with photos and video: <Hackaday.io URL>
> Code (GPL): https://github.com/waz4/aria2-embedded and <ESPTorrent URL>
> Browser flasher: <URL>
>
> Photos are free to use. Thanks!

### 10.4 Video script (45–60 s)

Shot on a phone on a tripod, no music needed (or quiet), captions burned in
because most people watch muted. Vertical 9:16 for Shorts/Reels/TikTok and a
16:9 crop for X/README.

| Time | Picture | Caption / voice |
|---|---|---|
| 0–3 s | Close-up of the board showing the home screen with the speed graph moving | "This tiny board is downloading a torrent." |
| 3–7 s | Pull back: board beside a phone, no cables except power (or on battery) | "No Raspberry Pi. No Linux. Just an ESP32-S3." |
| 7–15 s | Phone: paste a Debian magnet into the web page, tap Add | "Paste a magnet link on your phone…" |
| 15–22 s | Board: the new row appears, file picker, tap Start | "…pick the files on the board…" |
| 22–30 s | Board: the row fills lime; speed number; peers count | "…and it downloads at about 450 KB/s, with DHT, trackers and seeding." |
| 30–37 s | Pull the power, plug it back; the row resumes at the same % | "Pull the plug. It picks up where it left off." |
| 37–45 s | Phone: download the finished ISO from the board's web page; `sha256sum` matches | "Then grab the file over Wi-Fi. Hash checks out." |
| 45–55 s | Screen recording of the README; flasher button | "It's aria2, ported to a microcontroller. Open source; flash it from your browser." |
| 55–60 s | Repo URL as text | "github.com/waz4/ESPTorrent" |

The README GIF is seconds 7–30 only, sped up 2×, under 5 MB.

### 10.5 Proposed README hero for aria2-embedded

Not applied to the README. It replaces the lines from the title to the first
code block; the code block and everything after stay.

````markdown
<div align="center">

# aria2-embedded

**aria2's BitTorrent engine, on a microcontroller.**<br>
Magnet links, DHT, trackers and seeding on an ESP32-S3 with 8 MB of PSRAM.
No Linux. Downloads straight to an SD card at ~450 KB/s.

[![Build](https://github.com/waz4/aria2-embedded/actions/workflows/build.yml/badge.svg)](https://github.com/waz4/aria2-embedded/actions)
[![Release](https://img.shields.io/github/v/release/waz4/aria2-embedded?style=flat-square)](https://github.com/waz4/aria2-embedded/releases)
[![PlatformIO Registry](https://badges.registry.platformio.org/packages/waz4/library/aria2_embedded.svg)](https://registry.platformio.org/libraries/waz4/aria2_embedded)
[![License: GPL-2.0-or-later](https://img.shields.io/badge/license-GPL--2.0--or--later-blue?style=flat-square)](LICENSE)

<img src="docs/media/esptorrent-hero.jpg" alt="ESPTorrent, built on this library: an ESP32-S3 board with an AMOLED screen downloading a Debian ISO, beside a phone showing its web page" width="720">

<sub>ESPTorrent, a pocket torrent box built on this library. <a href="https://github.com/waz4/ESPTorrent">See it →</a></sub>

</div>

**Try it in two minutes:** [flash the serial example from your browser](https://waz4.github.io/aria2-embedded/)
(Chrome or Edge, any ESP32-S3 with 8 MB PSRAM), open a serial terminal at
115200, paste a magnet link.

**Use it in your firmware:**

```ini
lib_deps = waz4/aria2_embedded
```

| | |
|---|---|
| Download speed | **~450 KB/s** (ESP-IDF from source), 170–300 KB/s on Arduino's prebuilt libs |
| aria2's internal RAM | **~34 KB** (the rest lives in PSRAM) |
| Magnet → file list | 30 s – 3 min |
| Files | FAT32, or exFAT for any size (tested past 5 GiB) |
| Power cut | back downloading in ~2 min, at most 1 min of progress lost |

<img src="docs/media/speed-chart.svg" alt="Download speed: Arduino prebuilt 170–300 KB/s, ESP-IDF from source ~450 KB/s" width="560">
````

(The badge and flasher URLs only work after the registry publish, the CI
workflow and GitHub Pages exist.)

For ESPTorrent's README, the existing hero is already right; swap
`board.png` for the photo, add the GIF under it, add an **Install from your
browser** button as the first line of "Build and flash", and fill the
"real-world numbers" TODO from the measurements.

---

## 11. Risks, and how to frame torrenting

### Legal perception

**The risk:** "torrent" reads as "piracy" to many people, including platform
moderators, journalists and some HN commenters. A flagship gadget whose demo
shows a film title, or a post in the wrong subreddit, could get the project
labelled a piracy device, reported, or ignored by mainstream outlets.

**The reality to lean on:**

- BitTorrent clients are ordinary software. qBittorrent (42k stars),
  Transmission (15k) and aria2 itself (44k) live on GitHub without trouble.
- When a downloader was taken down (youtube-dl, 2020, an RIAA DMCA §1201
  claim), GitHub reinstated it, added a technical and legal review for every
  §1201 claim, and set up a $1M developer defence fund
  ([GitHub blog](https://github.blog/2020-11-16-standing-up-for-developers-youtube-dl-is-back/);
  [EFF](https://www.eff.org/deeplinks/2020/11/github-reinstates-youtube-dl-after-riaas-abuse-dmca)).
  aria2-embedded doesn't circumvent anything, so §1201 doesn't apply.
- Lots of legal content is distributed by torrent: Linux distributions
  (Debian, Ubuntu, Fedora, Arch publish official torrents), the Internet
  Archive (over a million torrents of public-domain and openly licensed items,
  [IA help](https://help.archive.org/help/archive-bittorrents/)), Blender's
  open films, academic datasets.
- The Flipper Zero shows how perception can turn into policy: Canada announced
  a ban in 2024 over car theft, then narrowed it after pushback
  ([EFF](https://www.eff.org/deeplinks/2024/03/restricting-flipper-zero-accountability-approach-security-canadian-government);
  [Malwarebytes](https://www.malwarebytes.com/blog/news/2024/03/canada-revisits-decision-to-ban-flipper-zero)).
  ESPTorrent is far from that, but the lesson is to avoid a "hacker gadget"
  aesthetic and keep the framing boring and useful.

**How to frame it, everywhere:**

- **Demo content:** only Debian/Ubuntu ISOs, Blender open movies, public
  datasets. Show the Debian name on screen; never a film or show title. Before
  using an Internet Archive torrent in a demo, test it: IA torrents lean on
  HTTPS web seeds, which this build can't use (no TLS), so they may be slow.
- **Words:** "download Linux ISOs, datasets and archives to an SD card, with no
  computer running". Not "free movies", "pirate", "seedbox", "*arr".
- **Keep the existing note** at the top of both READMEs, and CONTRIBUTING's
  "issues about specific copyrighted torrents will be closed" rule.
- **Seeding as citizenship:** mention that it seeds to a ratio; BitTorrent's
  communities value it, and it signals a real client, not a leech.
- **Channels:** no r/Piracy, no tracker forums, no screenshots with private
  tracker names. If a commenter asks about piracy use, answer once, neutrally.
- **No bundled trackers or search.** Don't add torrent search or default
  public-tracker lists to the firmware; it keeps the device a neutral client.

### Other risks

| Risk | Mitigation |
|---|---|
| The fast build's 1–4 min stalls show up in the first hour of users | Fix before launch if possible; otherwise state it in the README and first comment. Honest limits earn goodwill on HN; hidden ones cost it |
| "Why not a Pi?" dominates the thread | Answer in the README and first comment with measured power and boot time; concede the Pi is practical |
| Users expose the web UI to the internet | README: LAN only, plain HTTP; consider a first-run warning on the setup page |
| Users' IPs are visible to swarms; ISP notices | One line in the README, like any client's docs; WireGuard on the roadmap |
| Flasher fails on some machines (drivers, Safari/Firefox) | Say "Chrome or Edge on desktop" next to the button; link the CH34x/CP210x drivers if the board needs them; keep the PlatformIO path documented |
| Publishing ESPTorrent leaks Wi-Fi details or old code | The checks in [section 6](#6-publishing-esptorrent), step 6 |
| GPL questions from companies wanting to embed it | A short "Licensing" note: GPL means your firmware that links it is GPL too |
| Launch traffic split across two repos | Point HN at one repo; cross-link prominently; same launch day |
| A December launch lands in the holiday lull | Aim for mid-January, or before 2026-12-17 |
| Burnout from issue volume | Templates already exist; set expectations in CONTRIBUTING ("best effort, evenings"); label `help wanted` early |
| AI-assisted development becomes the thread | Both histories have Claude co-author lines (6 in aria2-embedded, 18 in ESPTorrent). Disclose plainly where asked (r/selfhosted requires it); the measured results speak for the work |

---

## 12. What to expect, and what to measure

Reported outcomes vary a lot, and most write-ups are anecdotes: a front-page
Show HN for a developer tool is often said to bring 500–2,000 stars, a flop
nearly none ([examples](https://dev.to/bobsingor/how-i-got-500-stars-in-24-hours-on-my-first-public-github-repo-1afg)).
For this project a realistic range is:

| Scenario | First week | First 3 months |
|---|---|---|
| Show HN doesn't take off, Reddit/Hackaday do | 50–200 stars | 300–800 |
| Show HN front page (150–400 points) | 400–1,500 | 1,500–4,000 |
| Front page + Hackaday/Hackster + one YouTube video | 1,000–2,500 | 3,000–7,000 (Bit Pirate's range after 17 months: 6.5k) |

Track, per channel: stars per day (Insights → Traffic shows referrers for 14
days, so note them weekly), flasher-page visits, release downloads, issues
opened by new users, and the questions people ask (they become README FAQ
entries). Compare against the ranges above at D+7 and D+30 and put effort into
whichever channel actually worked.

---

## 13. Sources

GitHub data (stars, creation dates, topics) was read through the GitHub API on
2026-12-09. Hacker News points and comments through the
[HN Algolia API](https://hn.algolia.com/api) the same day; item links are in
[section 3](#3-what-worked-for-comparable-projects).

Launch advice and rules:
- [Show HN guidelines](https://news.ycombinator.com/showhn.html), [HN guidelines](https://news.ycombinator.com/newsguidelines.html), [HN FAQ](https://news.ycombinator.com/newsfaq.html)
- [How to crush your Hacker News launch (dev.to)](https://dev.to/dfarrell/how-to-crush-your-hacker-news-launch-10jk)
- [How I got 500 stars in 24 hours (dev.to)](https://dev.to/bobsingor/how-i-got-500-stars-in-24-hours-on-my-first-public-github-repo-1afg)
- [hacker-news-undocumented](https://github.com/minimaxir/hacker-news-undocumented)
- [Hackaday: Submit a tip](https://hackaday.com/submit-a-tip/), [How best to get your project on Hackaday](https://hackaday.com/2021/04/27/how-best-to-get-your-project-on-hackaday/)
- r/esp32 show-and-tell norms: [The Hive Index summary](https://thehiveindex.com/communities/r-esp32/)
- r/selfhosted new-project megathread (2026 mod post, read via a mirror): [redlib mirror](https://redlib.kylrth.com)
- [GitHub: social media preview](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/customizing-your-repositorys-social-media-preview)
- [PlatformIO: pio pkg publish](https://docs.platformio.org/en/latest/core/userguide/pkg/cmd_publish.html), [Creating a library](https://docs.platformio.org/en/latest/librarymanager/creating.html)
- [Arduino library-registry FAQ](https://github.com/arduino/library-registry/blob/main/FAQ.md), [Arduino library specification](https://docs.arduino.cc/arduino-cli/library-specification)

Comparable projects:
- [Tasmota: About](https://tasmota.github.io/docs/About)
- [Pi-hole on Wikipedia](https://en.wikipedia.org/wiki/Pi-hole), [SE Daily: Pi-hole with Jacob Salmela](https://softwareengineeringdaily.com/2018/05/29/pi-hole-ad-blocker-hardware-with-jacob-salmela/)
- [Nabu Casa has acquired ESPHome](https://www.home-assistant.io/blog/2021/03/18/nabu-casa-has-acquired-esphome)
- [ESP Web Tools](https://github.com/esphome/esp-web-tools), [Home Assistant: Power-up your ESP projects](https://www.home-assistant.io/blog/2021/06/16/power-up-your-esp-projects), [WLED web installer](https://github.com/Aircoookie/WLED-WebInstaller), [ESP Web Tools tutorial](https://github.com/witnessmenow/ESP-Web-Tools-Tutorial)
- [Espressif: WLED powered by the community](https://developer.espressif.com/blog/2025/01/wled-powered-by-the-community/)
- ESP32 Bit Pirate: [repo](https://github.com/geo-tp/ESP32-Bit-Pirate), [web flasher](https://geo-tp.github.io/ESP32-Bit-Pirate/webflasher/), [Hackaday.io](https://hackaday.io/project/204122-esp32-bit-pirate), [Espressif blog](https://developer.espressif.com/blog/2026/08/esp32-bit-pirate/), [Hackster](https://www.hackster.io/news/the-esp32-bit-pirate-project-gets-in-browser-web-app-support-lora-mode-and-promises-more-to-come-122b3a07d4e0), [InfoQ](https://www.infoq.com/news/2026/09/esp32-bitpirate-web/), [LinuxGizmos (launch)](https://linuxgizmos.com/esp32-bus-pirate-turns-low-cost-boards-into-multi-protocol-debugging-tools/), [LinuxGizmos (web flasher)](https://linuxgizmos.com/esp32-bit-pirate-update-adds-wifi-hotspot-mode-pirate-assistant-and-webflasher/), [RTL-SDR.com](https://www.rtl-sdr.com/esp32-bus-pirate-update-brings-waterfall-displays-cellular-modem-support-and-external-radio-expander/), [element14](https://community.element14.com/members-area/b/blog/posts/esp32-bit-pirate-a-browser-based-hardware-debugging-ecosystem-around-esp32)
- [awesome-esp](https://github.com/agucova/awesome-esp)
- [atomic14 videos](https://atomic14.com/videos/)

Legal framing:
- [GitHub: Standing up for developers: youtube-dl is back](https://github.blog/2020-11-16-standing-up-for-developers-youtube-dl-is-back/)
- [EFF: GitHub reinstates youtube-dl](https://www.eff.org/deeplinks/2020/11/github-reinstates-youtube-dl-after-riaas-abuse-dmca)
- [EFF: Restricting Flipper is a zero-accountability approach](https://www.eff.org/deeplinks/2024/03/restricting-flipper-zero-accountability-approach-security-canadian-government), [Malwarebytes: Canada revisits Flipper ban](https://www.malwarebytes.com/blog/news/2024/03/canada-revisits-decision-to-ban-flipper-zero)
- [Internet Archive: Archive BitTorrents](https://help.archive.org/help/archive-bittorrents/), [TorrentFreak: Internet Archive starts seeding 1.4M torrents](https://torrentfreak.com/internet-archive-starts-seeding-1398635-torrents-120807/)
