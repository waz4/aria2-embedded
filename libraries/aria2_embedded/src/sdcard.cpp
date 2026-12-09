#include "a2e/sdcard.h"

#include <driver/sdmmc_host.h>
#include <sdmmc_cmd.h>
#include <stdio.h>

// This repository's FatFs (exFAT on), not the framework's: by path on purpose.
#include "../../fatfs_exfat/esp_vfs_fat.h"
#include "../../fatfs_exfat/diskio_sdmmc.h"

#ifndef A2E_LOG
#ifdef ARDUINO
#include <Arduino.h>
#define A2E_LOG(...) Serial.printf(__VA_ARGS__)
#else
#define A2E_LOG(...) printf(__VA_ARGS__)
#endif
#endif

namespace a2e {
namespace sdcard {

static sdmmc_card_t *sd = nullptr;
static char path[16] = "/sd";
static char drv[8] = "0:";

bool mount(const char *at, const Pins &pins) {
  if (sd) return true;
  snprintf(path, sizeof(path), "%s", at);
  sdmmc_host_t host = SDMMC_HOST_DEFAULT();
  const bool wide = pins.d1 >= 0 && pins.d2 >= 0 && pins.d3 >= 0;
  host.slot = pins.slot;
  host.flags = wide ? SDMMC_HOST_FLAG_4BIT : SDMMC_HOST_FLAG_1BIT;
  host.max_freq_khz = pins.freq_khz;
  // aria2's buffers are in PSRAM, which the SDMMC DMA cannot reach: the driver
  // copies them through a DMA buffer of this many sectors. Its default, 0, means
  // one 512-byte sector per command; 32 writes a 16 KB block in one.
  host.unaligned_multi_block_rw_max_chunk_size = 32;
  sdmmc_slot_config_t slot = SDMMC_SLOT_CONFIG_DEFAULT();
  slot.clk = (gpio_num_t)pins.clk;
  slot.cmd = (gpio_num_t)pins.cmd;
  slot.d0 = (gpio_num_t)pins.d0;
  slot.d1 = wide ? (gpio_num_t)pins.d1 : GPIO_NUM_NC;
  slot.d2 = wide ? (gpio_num_t)pins.d2 : GPIO_NUM_NC;
  slot.d3 = wide ? (gpio_num_t)pins.d3 : GPIO_NUM_NC;
  slot.width = wide ? 4 : 1;
  esp_vfs_fat_sdmmc_mount_config_t cfg = {};
  cfg.format_if_mount_failed = false;  // never wipe a card on its own
  cfg.max_files = pins.max_files;
  esp_err_t r = esp_vfs_fat_sdmmc_mount(path, &host, &slot, &cfg, &sd);
  if (r != ESP_OK) {
    A2E_LOG("[card] mount failed: %s\n", esp_err_to_name(r));
    sd = nullptr;
    return false;
  }
  snprintf(drv, sizeof(drv), "%u:", (unsigned)ff_diskio_get_pdrv_card(sd));
  A2E_LOG("[card] %s at %s (%s)\n", exfat() ? "exFAT" : "FAT", path, drv);
  return true;
}

void unmount() {
  if (!sd) return;
  esp_vfs_fat_sdcard_unmount(path, sd);
  sd = nullptr;
}

bool mounted() { return sd != nullptr; }

static FATFS *fs(DWORD *free_clusters) {
  FATFS *f = nullptr;
  if (!sd || f_getfree(drv, free_clusters, &f) != FR_OK) return nullptr;
  return f;
}

static uint64_t cluster_bytes(FATFS *f) {
#if FF_MAX_SS != FF_MIN_SS
  return (uint64_t)f->csize * f->ssize;
#else
  return (uint64_t)f->csize * FF_SS_SDCARD;
#endif
}

uint64_t total() {
  DWORD n;
  FATFS *f = fs(&n);
  return f ? (uint64_t)(f->n_fatent - 2) * cluster_bytes(f) : 0;
}

uint64_t used() {
  DWORD n;
  FATFS *f = fs(&n);
  return f ? (uint64_t)(f->n_fatent - 2 - n) * cluster_bytes(f) : 0;
}

bool exfat() {
  DWORD n;
  FATFS *f = fs(&n);
  return f && f->fs_type == FS_EXFAT;
}

const char *drive() { return drv; }

}  // namespace sdcard
}  // namespace a2e
