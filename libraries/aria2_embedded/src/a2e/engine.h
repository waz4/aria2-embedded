// The torrent engine: aria2 (BitTorrent only) in its own task, and the list of
// torrents the screens show.
//
// aria2 is only ever called from its task. Everything else talks to it through
// commands (queued, carried out on the task's next turn) and reads what it is
// doing from a snapshot it publishes every second.
//
// The list of torrents is the engine's own (<root>/<state>/list.txt): aria2
// forgets a download once it ends, and lists only the running ones. A torrent
// that finished stays on the list as Done until it is removed. aria2's own
// session file (session.txt, beside it) brings unfinished ones back after a
// restart, under the same GIDs.
#pragma once

#include <stdint.h>

#include <string>
#include <vector>

namespace a2e {
namespace engine {

enum class State : uint8_t {
  Metadata,     // a magnet link, waiting for peers to send the file list
  Downloading,
  Waiting,      // queued behind "Running at once"
  Paused,
  Seeding,
  Done,         // complete and no longer seeding
  Error,
};

struct Torrent {
  std::string gid;  // aria2's GID, 16 hex digits
  std::string name;
  State state = State::Waiting;
  int64_t total = 0, done = 0, uploaded = 0;
  int down = 0, up = 0;  // bytes a second
  int peers = 0;
  int files = 0, picked = 0;
  int error = 0;          // aria2's exit code, for Error (9: disk full, -1: lost, TOO_BIG)
  uint32_t finished = 0;  // UTC seconds, for Done
  float seed_ratio = 0;   // where seeding stops, 0 for never
  bool choosing = false;  // added paused, waiting for the file picker
  bool checking = false;  // seeding again: aria2 is checking the files on the card first
  bool no_seed = false;   // stops as Done once downloaded, instead of seeding
};

struct Snapshot {
  std::vector<Torrent> list;  // newest first
  int down = 0, up = 0;
  bool sd = false;            // a card is mounted (or the test build's RAM disk)
  bool ram = false;           // no card: the RAM_DISK test build's storage in memory
  uint64_t sd_total = 0, sd_free = 0, downloads = 0;  // bytes
  uint32_t seq = 0;           // goes up with every publish
};

struct File {
  int index;         // aria2's, from 1
  std::string path;  // inside the torrent, '/' between folders
  int64_t length, completed;
  bool selected;
};

// Where downloads go: a filesystem already mounted at root (sdcard::mount,
// ramfs::begin, or your own). Leave root empty for none: the engine then
// stays idle and the snapshot says sd = false.
struct Storage {
  const char *root = nullptr;            // e.g. "/sd"
  uint64_t (*total)() = nullptr;         // bytes, for the snapshot (optional)
  uint64_t (*used)() = nullptr;
  // FatFs drive ("0:", sdcard::drive()) to write downloads through FatFs with
  // 64-bit offsets: files up to 4 GiB - 1 on FAT32, any size on exFAT. Without
  // it files stop at 2 GiB (ESP-IDF's 32-bit off_t).
  const char *fatfs_drive = nullptr;
  bool ram = false;                      // a RAM disk: Snapshot::ram
};

struct Config {
  Storage storage;
  const char *downloads = "downloads";  // folders under storage.root
  const char *torrents = "torrents";    // .torrent files to offer (torrent_dir())
  const char *state = ".aria2e";        // list.txt, session.txt, dht.dat
  int max_peers = 8;                    // per torrent
  // While a torrent is slower than this (bytes a second), aria2 opens 5 more
  // peer connections every 10 s, over max_peers. aria2's default is 50 KB/s.
  // Lower: fewer extra connections at start. Higher: more peers on slow swarms.
  int peer_speed_limit = 50 * 1024;
  int listen_port = 6881;               // BitTorrent and DHT
  uint32_t task_stack = 24 * 1024;      // aria2's task; its peak is ~7 KB
  int task_priority = 2;
  int task_core = 0;
  // 0: the task sleeps a tick after every pass of aria2's loop. N: only once N
  // ms have gone by without one, so passes with data waiting run back to back.
  // Keep it well under the task watchdog's 5 s.
  uint32_t yield_ms = 0;
};

// Starts aria2 in its own task. Call once, after the network is up and the
// storage is mounted.
void begin(const Config &config);
bool sd_ok();  // there is storage to download to

// Before a restart or power-off: saves the list and aria2's session, closes the
// files and stops aria2 (a few seconds at most). stopped() says when it is safe.
void stop();
bool stopped();
// After stop(), before the card is unmounted (an "eject"): from now on
// there is no card, and the snapshot says so. Putting one back needs a restart.
void card_out();
const char *download_dir();  // "<root>/<downloads>"
const char *torrent_dir();   // "<root>/<torrents>", where .torrent files are listed from

// A copy of the latest snapshot (cheap enough every second).
void snapshot(Snapshot &out);
bool find(const Snapshot &s, const std::string &gid, Torrent &out);

// Commands. They return at once; the snapshot shows the result a moment later.
// Adding: magnet links fetch the file list paused when pick is true, so the
// picker can be shown; .torrent files are always added paused for the picker.
void add_magnet(const std::string &uri, bool pick, bool from_phone);
void add_torrent(const std::string &path, bool from_phone);
// A .torrent whose files are already in download_dir() (or should be): added
// running with every file, aria2 checks what is on the card first, then seeds
// it (downloading whatever the check found missing). For seed-only boxes.
void add_seed(const std::string &path);
void pause(const std::string &gid);
void resume(const std::string &gid);
void retry(const std::string &gid);
void stop_seeding(const std::string &gid);
// Whether this torrent seeds once downloaded (when seeding is on in the settings).
void seed_when_done(const std::string &gid, bool on);
// Seeds again: a paused torrent is resumed; a Done one is added back from its
// source, and aria2 checks the files on the card before seeding them. Its GID
// can change (a Moved note says so).
void seed(const std::string &gid);
void remove(const std::string &gid, bool delete_files);
// The files to download (aria2 indexes); start also resumes a paused torrent.
void select(const std::string &gid, const std::vector<int> &picked, bool start);
// A magnet whose file list is still coming: start everything once it comes.
void skip_picking(const std::string &gid);

// The file list, read on the aria2 task: blocks for up to a second.
bool files(const std::string &gid, std::vector<File> &out);

// Speed limits in bytes a second (0: none), seeding and concurrency.
void set_limits(int down, int up);
void set_seeding(float ratio);  // 0: no seeding
void set_running(int n);

// What happened, for the screens (polled from loop()).
enum class Event : uint8_t { None, Added, FileList, Finished, AddFailed, MetaFailed, Moved };
// Torrent::error for a torrent with a file of 4 GiB or more (FAT32's limit).
constexpr int TOO_BIG = -2;
struct Note {
  Event event = Event::None;
  std::string gid;       // Added: the new torrent; FileList: the torrent to pick from
  std::string old_gid;   // FileList: the magnet download it came from; Moved: the GID it had
  bool from_phone = false;
  bool magnet = false;   // Added: a magnet link (its file list comes later)
};
bool poll(Note &out);

// Built with A2E_PROFILE: the latest "[prof]" lines (every 15 s), once each, to
// print from loop(). Always false without the flag.
bool profile(std::string &text);

// Every source the list has (.torrent paths, magnet links), to mark files already added.
bool added(const std::string &source);

}  // namespace engine
}  // namespace a2e
