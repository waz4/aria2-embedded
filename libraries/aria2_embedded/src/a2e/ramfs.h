// A sparse RAM disk in PSRAM, for testing with no SD card. Small torrents only;
// nothing survives a restart. Storage::total and ::used can be bytes_cap and bytes_used.
#pragma once

#include <stddef.h>

namespace a2e {
namespace ramfs {

bool begin(const char *mount, size_t max_bytes);  // paths under mount, e.g. "/ram/dl/x"
size_t bytes_used();
size_t bytes_cap();

}  // namespace ramfs
}  // namespace a2e
