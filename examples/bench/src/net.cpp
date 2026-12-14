#include "net.h"

#include <Arduino.h>
#include <WiFi.h>
#include <ping/ping_sock.h>

#include <atomic>

#include "runlog.h"

namespace net {

static const char *ssid_ = "", *pw_ = "";
static std::atomic<unsigned> epoch{0};
static std::atomic<bool> await_reply{false};
static volatile uint8_t down_reason = 0;

static constexpr uint32_t PING_EVERY = 5000, SILENT_FOR = 30000, REJOIN_AFTER = 3000, REJOIN_EVERY = 10000;
static esp_ping_handle_t ping = nullptr;
static volatile uint32_t ping_ok_at = 0;  // millis() of the last reply; 0: none since joining
static volatile uint32_t ping_lost = 0;   // in a row
static bool was_up = false;
static uint32_t lost_at = 0, tried_at = 0;

static void ping_stop() {
  if (ping) {
    esp_ping_stop(ping);
    esp_ping_delete_session(ping);
    ping = nullptr;
  }
  ping_ok_at = 0;
}

static void ping_start() {
  const IPAddress gw = WiFi.gatewayIP();
  if (gw == IPAddress((uint32_t)0)) return;
  ping_stop();
  esp_ping_config_t c = ESP_PING_DEFAULT_CONFIG();
  c.target_addr.type = IPADDR_TYPE_V4;
  c.target_addr.u_addr.ip4.addr = (uint32_t)gw;
  c.count = ESP_PING_COUNT_INFINITE;
  c.interval_ms = PING_EVERY;
  c.timeout_ms = 2000;
  c.task_stack_size = 3072;
  esp_ping_callbacks_t cb = {};
  cb.on_ping_success = [](esp_ping_handle_t, void *) {
    if (ping_lost) runlog::event("gateway ping back after %lu lost", (unsigned long)ping_lost);
    if (await_reply.exchange(false)) {
      epoch++;
      runlog::event("gateway answers: trackers again");
    }
    ping_ok_at = millis();
    ping_lost = 0;
  };
  cb.on_ping_timeout = [](esp_ping_handle_t, void *) {
    if (!ping_lost++) runlog::event("gateway ping lost");
  };
  ping_lost = 0;
  await_reply = true;
  if (esp_ping_new_session(&c, &cb, &ping) == ESP_OK) esp_ping_start(ping);
  else ping = nullptr;
}

void begin(const char *ssid, const char *password) {
  ssid_ = ssid;
  pw_ = password;
  WiFi.onEvent([](arduino_event_id_t, arduino_event_info_t info) { down_reason = info.wifi_sta_disconnected.reason; },
               ARDUINO_EVENT_WIFI_STA_DISCONNECTED);
  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(false);  // tick() rejoins, after any kind of drop
  WiFi.begin(ssid_, pw_);
  Serial.printf("joining %s", ssid_);
  while (WiFi.status() != WL_CONNECTED) {
    delay(250);
    Serial.print('.');
  }
  Serial.printf(" %s\n", WiFi.localIP().toString().c_str());
  was_up = true;
  ping_start();
}

void drop() {
  ping_stop();
  WiFi.disconnect(false, false);
}

void tick() {
  const uint32_t now = millis();
  const bool up = WiFi.isConnected();
  if (up != was_up) {
    was_up = up;
    if (up) {
      Serial.printf("[net] back on %s as %s\n", ssid_, WiFi.localIP().toString().c_str());
      runlog::event("wifi back %s rssi %d", ssid_, (int)WiFi.RSSI());
      ping_start();
    } else {
      Serial.printf("[net] lost (reason %u)\n", (unsigned)down_reason);
      runlog::event("wifi lost reason %u", (unsigned)down_reason);
      ping_stop();
      lost_at = now;
      tried_at = 0;
    }
  }
  if (!up && now - lost_at >= REJOIN_AFTER && (!tried_at || now - tried_at >= REJOIN_EVERY)) {
    tried_at = now;
    WiFi.disconnect(false, false);
    WiFi.begin(ssid_, pw_);
  }
  const uint32_t ok_at = ping_ok_at;
  if (up && ok_at && (int32_t)(now - ok_at) > (int32_t)SILENT_FOR) {  // signed: the ping task may have just set it
    Serial.printf("[net] the gateway has not answered for %lu s: joining again\n", (unsigned long)((now - ok_at) / 1000));
    runlog::event("wifi stuck: gateway silent %lu s, rejoining", (unsigned long)((now - ok_at) / 1000));
    drop();  // the next tick sees the link down and joins again
  }
}

}  // namespace net

// Read by aria2 (patch 0010); port/stubs.cc has a weak default of 0.
extern "C" unsigned a2_net_epoch(void) { return net::epoch.load(std::memory_order_relaxed); }
