#!/usr/bin/env python3
# Sends data to examples/serial built with -DA2E_TCP_SINK=5001 as fast as TCP
# allows, to measure the Wi-Fi ceiling (docs/ideas-performance.md, P2):
#   wifi_sink_send.py BOARD_IP [SECONDS] [PORT]
# Prints KB/s each second and over the whole run. This side's rate counts what
# the board has acknowledged, give or take the socket buffers; the board prints
# its own rate in "[sink]" lines. If this computer is on Wi-Fi too, the data
# crosses the air twice, so the result is a lower bound for the board's link.
import socket, sys, time

ip = sys.argv[1]
secs = float(sys.argv[2]) if len(sys.argv) > 2 else 30
port = int(sys.argv[3]) if len(sys.argv) > 3 else 5001

s = socket.create_connection((ip, port), timeout=10)
chunk = b"\0" * 65536
start = tick = time.time()
total = since = 0
while time.time() - start < secs:
    n = s.send(chunk)
    total += n; since += n
    now = time.time()
    if now - tick >= 1:
        print(f"{now - start:5.1f} s  {since / (now - tick) / 1024:6.0f} KB/s", flush=True)
        tick = now; since = 0
s.close()
print(f"{total / (time.time() - start) / 1024:.0f} KB/s over {time.time() - start:.0f} s", flush=True)
