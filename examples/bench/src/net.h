// Wi-Fi for the bench firmware: joins, rejoins after a drop, and watches the
// link. Some access points (seen with a range extender) stop passing the
// board's traffic while it stays associated: the driver reports nothing, so
// nothing reconnects. A ping to the gateway every 5 s notices; after 30 s
// without a reply (from a gateway that did answer before), the board joins
// again.
//
// It also defines a2_net_epoch() for aria2 (patch 0010): it goes up on the
// gateway's first reply after each join, and aria2 then announces every torrent
// at once instead of waiting out its interval. On the reply, not on getting the
// address: through a range extender, connections made in the first second after
// joining hang until they time out.
#pragma once

namespace net {

// Joins and waits until connected.
void begin(const char *ssid, const char *password);
// From loop(): rejoins after a drop, and when the gateway has gone quiet.
void tick();
// Drops the link, as a bad access point would; tick() joins again 3 s later.
void drop();

}  // namespace net
