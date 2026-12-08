#pragma once
// An SD card on the ESP32's SDMMC host, mounted through this repository's own
// FatFs build (fatfs_exfat), which reads exFAT as well as FAT32. Use it instead
// of Arduino's SD_MMC, whose FatFs is built without exFAT (and whose FIL and
// FSIZE_t differ: don't use both in one firmware).
#include <stdint.h>

namespace a2e {
namespace sdcard {

struct Pins {
  int clk, cmd, d0;
  int d1 = -1, d2 = -1, d3 = -1;  // all three set: 4-bit bus; otherwise 1-bit
  int slot = 1;                   // SDMMC host slot (the S3's GPIO matrix lets slot 1 use any pins)
  int freq_khz = 40000;           // 40 MHz, high speed
  int max_files = 5;              // open at once
};

bool mount(const char *at, const Pins &pins);  // false: no card, or not FAT32/exFAT
void unmount();                                // flushes and lets go of the card
bool mounted();
uint64_t total();     // bytes
uint64_t used();
bool exfat();         // files over 4 GB fit
const char *drive();  // FatFs drive, "0:": Storage::fatfs_drive

}  // namespace sdcard
}  // namespace a2e
