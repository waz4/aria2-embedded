#!/usr/bin/env python3
# Download benchmark for examples/serial (docs/ideas-performance.md, "How to
# measure"). Flash a build with -DA2E_UDP_LOG=4950 (and -DA2E_PROFILE for the
# [prof] lines), then:
#   bench_serial.py LABEL MINUTES [PORT] [OUT_DIR]
# Opening the port resets the board. The boot is read over USB serial; after
# that the board is read and driven over UDP, because the USB serial output has
# stopped mid-run on some runs. The script removes Debian's netinst (and its
# file) if the board has it, adds the magnet again, and records the "-- down"
# line every 5 s for MINUTES once downloading. Writes OUT_DIR/a2e_serial_LABEL.log
# (serial lines marked "S" after boot) and OUT_DIR/a2e_down_LABEL.csv
# (time, down KB/s, up KB/s, peers, %). Needs pyserial.
import serial, sys, time, re, statistics, socket

LABEL, MINUTES = sys.argv[1], float(sys.argv[2])
PORT = sys.argv[3] if len(sys.argv) > 3 else "/dev/cu.usbmodem1101"
MAGNET = ("magnet:?xt=urn:btih:e75a1a6b922815d64cfa9b8904208d3a85143495"
          "&dn=debian-13.8.0-amd64-netinst.iso&tr=http%3A%2F%2Fbttracker.debian.org%3A6969%2Fannounce")
D = (sys.argv[4] if len(sys.argv) > 4 else ".") + "/"
log = open(D + f"a2e_serial_{LABEL}.log", "w")
csv = open(D + f"a2e_down_{LABEL}.csv", "w")

# Lines low before the port opens: high DTR/RTS puts the S3 in its flashing mode.
s = serial.Serial(); s.port = PORT; s.baudrate = 115200; s.timeout = 0.2
s.dtr = False; s.rts = False; s.open()
buf = b""

# After boot the board is read over UDP (A2E_UDP_LOG); serial is only drained
# into the log, marked "S", to see whether it froze.
UDP_PORT = 4950
u = None; board = None; ubuf = b""
last_udp = 0.0; last_ping = 0.0
def lines(until):
    # Serial lines count only while UDP has been quiet for 12 s; a ping every
    # 10 s keeps the board sending to this script.
    global buf, ubuf, last_udp, last_ping
    while time.time() < until:
        if u is not None and time.time() - last_ping > 10:
            send(""); last_ping = time.time()
        if u is None:
            buf += s.read(4096)
        else:
            try: buf += s.read(s.in_waiting or 0) if s.in_waiting else b""
            except Exception: pass
            try: ubuf += u.recv(2048); last_udp = time.time()
            except socket.timeout: pass
        while b"\n" in buf:
            l, buf = buf.split(b"\n", 1)
            t = l.decode("utf-8", "replace").rstrip("\r")
            log.write(f"{time.time():.0f} {'S ' if u else ''}{t}\n"); log.flush()
            if u is None or time.time() - last_udp > 12: yield t
        while b"\n" in ubuf:
            l, ubuf = ubuf.split(b"\n", 1)
            t = l.decode("utf-8", "replace").rstrip("\r")
            log.write(f"{time.time():.0f} {t}\n"); log.flush()
            yield t

def send(t):
    u.sendto((t + "\n").encode(), (board, UDP_PORT))

# Snapshots: "-- down D KB/s, up U KB/s, F MB free, N torrents" then one line per torrent.
ROW = re.compile(r"^\s+([0-9a-f]{16}) (\S+)\s+(\d+)%\s+(\d+) peers")
HEAD = re.compile(r"^-- down (\d+) KB/s, up (\d+) KB/s, \d+ MB free, (\d+) torrents")

def snapshots(until):
    cur = None
    for t in lines(until):
        m = HEAD.match(t)
        if m:
            if cur: yield cur
            cur = {"down": int(m[1]), "up": int(m[2]), "n": int(m[3]), "rows": []}
        elif cur is not None and ROW.match(t):
            r = ROW.match(t); cur["rows"].append((r[1], r[2], int(r[3]), int(r[4])))
    if cur: yield cur

# Boot: the list is loaded once aria2 is up.
IP = re.compile(r"joining .* (\d+\.\d+\.\d+\.\d+)")
for t in lines(time.time() + 120):
    m = IP.search(t)
    if m: board = m[1]
    if "udp log on port" in t: break
else:
    sys.exit("no boot")
u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); u.settimeout(0.2)
u.bind(("", 0))
for _ in range(30):  # the board answers to whoever last sent it a packet
    send("")
    try: ubuf += u.recv(2048); break
    except socket.timeout: time.sleep(1)
else:
    sys.exit("no udp from " + str(board))

# Remove Debian's netinst (and its file) if the list has it; nothing else.
NAMES = {}
def debian_rows(snap):
    return [r for r in snap["rows"] if "debian-13.8.0" in NAMES.get(r[0], "")]
ROWNAME = re.compile(r"^\s+([0-9a-f]{16}) \S+\s+\d+%\s+\d+ peers\s+(.*)$")
_lines = lines
def lines(until):
    for t in _lines(until):
        m = ROWNAME.match(t)
        if m: NAMES[m[1]] = m[2]
        yield t
deadline = time.time() + 180; sent = set(); clear = 0
for snap in snapshots(deadline):
    if len(snap["rows"]) != snap["n"]: continue
    deb = debian_rows(snap)
    if not deb:
        clear += 1
        if clear >= 2: break
        continue
    clear = 0
    for r in deb:
        if r[0] not in sent: send("x " + r[0]); sent.add(r[0]); print("removed", r[0], r[1], NAMES[r[0]], flush=True)
else:
    sys.exit("could not remove Debian")
time.sleep(5)

added = time.time(); send(MAGNET); removed_old = False
start = None; samples = []
for snap in snapshots(added + 600 + MINUTES * 60):
    row = next((r for r in snap["rows"] if r[1] == "downloading" and "debian" in NAMES.get(r[0], "")), None)
    if start is None:
        if row:
            if row[2] > 1 and not removed_old:  # a partial file from before: start over
                send("x " + row[0]); time.sleep(8); send(MAGNET); removed_old = True; continue
            start = time.time(); print(f"downloading after {start - added:.0f} s", flush=True)
        continue
    now = time.time()
    samples.append((now, snap["down"], row[3] if row else 0, row[2] if row else -1))
    csv.write(f"{now:.0f},{snap['down']},{snap['up']},{row[3] if row else 0},{row[2] if row else -1}\n"); csv.flush()
    if now - start >= MINUTES * 60: break

if not samples: sys.exit("never downloaded")
d = [x[1] for x in samples]
last = [x[1] for x in samples if x[0] >= samples[-1][0] - 300]
print(f"{len(d)} samples over {samples[-1][0]-start:.0f} s: mean {statistics.mean(d):.0f} KB/s, "
      f"last 5 min mean {statistics.mean(last):.0f} (median {statistics.median(last):.0f}, min {min(last)}), "
      f"median peers {statistics.median(x[2] for x in samples):.0f}, at {samples[-1][3]}%", flush=True)
