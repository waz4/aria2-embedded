#!/usr/bin/env python3
"""A BitTorrent swarm on this computer, for measuring aria2-embedded without the internet.

  swarm.py make  --size 1G [--files 4] [--seed 1]    test data + a private .torrent
  swarm.py serve [--peers 8] [--mix fast:4,slow:2,flaky:2] [--rate 4M] [--latency 30ms]
  swarm.py bench --serial /dev/cu.usbmodem1101 [--fresh] [--cleanup] [--drop-at SECS]

`serve` runs an HTTP tracker (:6969) and N seeders (:6890...) in one process. The
seeders speak the real wire protocol aria2 talks: MSE (BEP 8, plain text picked),
the extension protocol with ut_metadata (BEP 9/10, so magnets work), and the fast
extension (BEP 6). `bench` drives a board running examples/bench over USB serial:
adds the torrent by magnet link, turns on the board's own run log, polls once a
second, and writes everything to tools/swarm/.swarm/runs/. See README.md beside
this file. Python 3 standard library only.
"""
import argparse, asyncio, atexit, hashlib, json, os, random, socket, statistics, struct, sys, time
import urllib.parse, urllib.request
from collections import deque

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, '.swarm')
DATA = os.path.join(WORK, 'data')
RUNS = os.path.join(WORK, 'runs')
BLOCK = 16384
KB, MB, GB = 1 << 10, 1 << 20, 1 << 30

# ---- bencode -------------------------------------------------------------------

def benc(x):
    if isinstance(x, bool): x = int(x)
    if isinstance(x, int): return b'i%de' % x
    if isinstance(x, str): x = x.encode()
    if isinstance(x, (bytes, bytearray)): return b'%d:%s' % (len(x), x)
    if isinstance(x, list): return b'l' + b''.join(benc(v) for v in x) + b'e'
    if isinstance(x, dict):
        items = sorted((k.encode() if isinstance(k, str) else k, v) for k, v in x.items())
        return b'd' + b''.join(benc(k) + benc(v) for k, v in items) + b'e'
    raise TypeError(type(x))

def bdec(b, i=0):
    """(value, end). Dict keys come back as str, strings as bytes."""
    c = b[i:i + 1]
    if c == b'i':
        j = b.index(b'e', i); return int(b[i + 1:j]), j + 1
    if c == b'l':
        i += 1; out = []
        while b[i:i + 1] != b'e':
            v, i = bdec(b, i); out.append(v)
        return out, i + 1
    if c == b'd':
        i += 1; out = {}
        while b[i:i + 1] != b'e':
            k, i = bdec(b, i); v, i = bdec(b, i); out[k.decode('utf-8', 'replace')] = v
        return out, i + 1
    j = b.index(b':', i); n = int(b[i:j]); return b[j + 1:j + 1 + n], j + 1 + n

# ---- helpers ---------------------------------------------------------------------

def size_arg(s):
    s = str(s).strip().upper().rstrip('B').rstrip('I')
    m = {'K': KB, 'M': MB, 'G': GB}.get(s[-1:], 1)
    return int(float(s[:-1] if m > 1 else s) * m)

def ms_arg(s):
    s = str(s).strip().lower()
    return float(s[:-2]) / 1000 if s.endswith('ms') else float(s.rstrip('s'))

def human(n, per=''):
    for u, d in (('G', GB), ('M', MB), ('K', KB)):
        if abs(n) >= d: return '%.2f %sB%s' % (n / d, u, per)
    return '%d B%s' % (n, per)

def lan_ip(toward='192.168.1.1'):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect((toward, 9)); return s.getsockname()[0]
    finally:
        s.close()

def infohash(info): return hashlib.sha1(benc(info)).digest()

def magnet_of(t, tracker):
    ih = infohash(t['info']).hex(); name = t['info']['name'].decode()
    return 'magnet:?xt=urn:btih:%s&dn=%s&tr=%s' % (ih, urllib.parse.quote(name), urllib.parse.quote(tracker, safe=''))

def load_torrent(path):
    with open(path, 'rb') as f: return bdec(f.read())[0]

def newest_torrent():
    ts = [os.path.join(WORK, n) for n in os.listdir(WORK) if n.endswith('.torrent')] if os.path.isdir(WORK) else []
    if not ts: sys.exit('No .torrent in %s: run `swarm.py make` first.' % WORK)
    return max(ts, key=os.path.getmtime)

# ---- make --------------------------------------------------------------------------

def cmd_make(a):
    total = size_arg(a.size); piece = size_arg(a.piece)
    name = a.name or 'swarm-%s-s%d%s' % (a.size.lower(), a.seed, '-%df' % a.files if a.files > 1 else '')
    tracker = 'http://%s:%d/announce' % (a.ip or lan_ip(), a.port)
    rng = random.Random(a.seed)
    if a.files == 1:
        files = [([name], total)]
    else:  # uneven sizes, so file edges fall inside pieces
        w = [rng.uniform(0.3, 1.0) for _ in range(a.files)]
        sizes = [int(total * x / sum(w)) for x in w]; sizes[-1] += total - sum(sizes)
        files = [([name, 'part%02d.bin' % k], n) for k, n in enumerate(sizes)]
    os.makedirs(DATA, exist_ok=True)
    stamp = os.path.join(DATA, name + '.made')
    want = json.dumps(dict(size=total, piece=piece, seed=a.seed, files=a.files))
    out = os.path.join(WORK, name + '.torrent')
    if os.path.exists(stamp) and open(stamp).read() == want and os.path.exists(out) and not a.force:
        t = load_torrent(out); print('Data already made, same settings.')
    else:
        data = random.Random(a.seed * 7919 + 1)
        hashes = []; h = hashlib.sha1(); in_piece = 0; done = 0; t0 = time.time()
        for parts, n in files:
            p = os.path.join(DATA, *parts); os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, 'wb') as f:
                left = n
                while left:
                    chunk = data.randbytes(min(MB, left)); f.write(chunk); left -= len(chunk)
                    mv = memoryview(chunk)
                    while len(mv):
                        k = min(piece - in_piece, len(mv)); h.update(mv[:k]); in_piece += k; mv = mv[k:]
                        if in_piece == piece: hashes.append(h.digest()); h = hashlib.sha1(); in_piece = 0
                    done += len(chunk)
                    if done % (64 * MB) == 0: print('  %s of %s' % (human(done), human(total)), end='\r')
        if in_piece: hashes.append(h.digest())
        info = {'name': name, 'piece length': piece, 'pieces': b''.join(hashes)}
        if not a.public: info['private'] = 1
        if a.files == 1: info['length'] = total
        else: info['files'] = [{'length': n, 'path': parts[1:]} for parts, n in files]
        t = {'announce': tracker, 'created by': 'swarm.py', 'creation date': 0, 'info': info}
        with open(out, 'wb') as f: f.write(benc(t))
        with open(stamp, 'w') as f: f.write(want)
        t = load_torrent(out)
        print('\nMade %s in %.1f s (%d pieces of %s).' % (human(total), time.time() - t0, len(hashes), human(piece)))
    print('torrent  ', out)
    print('infohash ', infohash(t['info']).hex())
    print('magnet   ', magnet_of(t, tracker))

# ---- the data, for the seeders -----------------------------------------------------------

class Payload:
    def __init__(self, t, data_dir):
        self.t = t; self.info = t['info']; self.raw_info = benc(self.info); self.ih = hashlib.sha1(self.raw_info).digest()
        self.name = self.info['name'].decode(); self.plen = self.info['piece length']
        self.hashes = [self.info['pieces'][i:i + 20] for i in range(0, len(self.info['pieces']), 20)]
        self.files = []; off = 0
        if 'files' in self.info:
            for f in self.info['files']:
                p = os.path.join(data_dir, self.name, *[x.decode() for x in f['path']])
                self.files.append((off, f['length'], os.open(p, os.O_RDONLY))); off += f['length']
        else:
            self.files.append((0, self.info['length'], os.open(os.path.join(data_dir, self.name), os.O_RDONLY)))
            off = self.info['length']
        self.total = off; self.npieces = len(self.hashes)

    def read(self, off, n):
        out = bytearray()
        for start, length, fd in self.files:
            if off + n <= start or off >= start + length: continue
            a = max(off, start); b = min(off + n, start + length)
            out += os.pread(fd, b - a, a - start)
        return bytes(out)

    def piece_size(self, i): return min(self.plen, self.total - i * self.plen)

    def check(self, sample=8):
        for i in sorted(set([0, self.npieces - 1] + random.sample(range(self.npieces), min(sample, self.npieces)))):
            if hashlib.sha1(self.read(i * self.plen, self.piece_size(i))).digest() != self.hashes[i]:
                sys.exit('Piece %d does not match the .torrent: wrong --data folder?' % i)

# ---- MSE / PE (BEP 8): receiver side, plain text picked after the handshake ----------------

P = int('FFFFFFFFFFFFFFFFC90FDAA22168C234C4C6628B80DC1CD129024E088A67CC74020BBEA63B139B22514A08798E3404DDEF'
        '9519B3CD3A431B302B0A6DF25F14374FE1356D6D51C245E485B576625E7EC6F44C42E9A63A36210000000000090563', 16)

class RC4:
    def __init__(self, key):
        s = list(range(256)); j = 0
        for i in range(256):
            j = (j + s[i] + key[i % len(key)]) & 255; s[i], s[j] = s[j], s[i]
        self.s, self.i, self.j = s, 0, 0
        self.crypt(bytes(1024))

    def crypt(self, data):
        s, i, j = self.s, self.i, self.j; out = bytearray(len(data))
        for k, c in enumerate(data):
            i = (i + 1) & 255; j = (j + s[i]) & 255; s[i], s[j] = s[j], s[i]; out[k] = c ^ s[(s[i] + s[j]) & 255]
        self.i, self.j = i, j
        return bytes(out)

async def mse_receive(r, w, first20, ih):
    """first20 is the start of Ya. Returns once the BitTorrent handshake can follow in plain text."""
    ya = int.from_bytes(first20 + await r.readexactly(76), 'big')
    xb = random.getrandbits(160); yb = pow(2, xb, P)
    w.write(yb.to_bytes(96, 'big') + os.urandom(random.randint(0, 512))); await w.drain()
    s = pow(ya, xb, P).to_bytes(96, 'big')
    req1 = hashlib.sha1(b'req1' + s).digest()
    buf = b''
    while req1 not in buf:  # past PadA (at most 512 bytes)
        if len(buf) > 512 + 20: raise ConnectionError('MSE: no req1')
        buf += await r.read(608 - len(buf)) or b''
        if r.at_eof() and req1 not in buf: raise ConnectionError('MSE: closed')
    rest = buf[buf.index(req1) + 20:]
    while len(rest) < 20 + 14: rest += await r.readexactly(20 + 14 - len(rest))
    x = bytes(a ^ b for a, b in zip(rest[:20], hashlib.sha1(b'req3' + s).digest()))
    if x != hashlib.sha1(b'req2' + ih).digest(): raise ConnectionError('MSE: other torrent')
    da = RC4(hashlib.sha1(b'keyA' + s + ih).digest()); eb = RC4(hashlib.sha1(b'keyB' + s + ih).digest())
    rest = rest[20:]
    head = da.crypt(rest[:14]); rest = rest[14:]
    provide = head[11]; padc = struct.unpack('>H', head[12:14])[0]
    while len(rest) < padc + 2: rest += await r.readexactly(padc + 2 - len(rest))
    da.crypt(rest[:padc]); ialen = struct.unpack('>H', da.crypt(rest[padc:padc + 2]))[0]; rest = rest[padc + 2:]
    while len(rest) < ialen: rest += await r.readexactly(ialen - len(rest))
    ia = da.crypt(rest[:ialen]); rest = rest[ialen:]
    if not provide & 1: raise ConnectionError('MSE: peer wants RC4 for everything (not supported here)')
    w.write(eb.crypt(bytes(8) + b'\0\0\0\x01' + b'\0\0')); await w.drain()
    return ia + rest  # bytes of the plain stream already read

# ---- the seeders -----------------------------------------------------------------------

class Bucket:
    def __init__(self, rate): self.rate = rate; self.tokens = 0.0; self.t = time.monotonic()

    async def take(self, n):
        if not self.rate: return
        now = time.monotonic(); self.tokens = min(self.rate * 0.2, self.tokens + (now - self.t) * self.rate); self.t = now
        self.tokens -= n
        if self.tokens < 0: await asyncio.sleep(-self.tokens / self.rate)

class Swarm:
    def __init__(self, a, pay):
        self.a = a; self.pay = pay; self.ip = a.ip or lan_ip()
        self.t0 = time.time(); self.events = deque(maxlen=20000); self.evcount = 0
        self.total = Bucket(size_arg(a.rate) if a.rate else 0)
        self.seeders = []; self.announced = {}  # (ip, port) -> (time, left)
        kinds = []
        for part in (a.mix or 'fast:%d' % a.peers).split(','):
            k, _, n = part.partition(':'); kinds += [k.strip()] * int(n or 1)
        for k in kinds:
            if k not in ('fast', 'slow', 'flaky'): sys.exit('Unknown peer kind %r (fast, slow, flaky).' % k)
        for i, k in enumerate(kinds):
            port = a.base_port + i
            rate = size_arg(a.slow_rate) if k == 'slow' else (size_arg(a.peer_rate) if a.peer_rate else 0)
            have = None
            if i < a.partial:
                rng = random.Random(a.seed + port); have = set(rng.sample(range(pay.npieces), int(pay.npieces * 0.6)))
            self.seeders.append(dict(port=port, kind=k, bucket=Bucket(rate), rate=rate, have=have, sent=0, conns=0,
                                     requests=0, inflight=0, rejected=0, peer_id=('-SW0100-%06d' % port).encode()[:20].ljust(20, b'x')))
        if a.partial >= len(kinds): print('Warning: no full seeder, some pieces may be on no peer.')

    def event(self, kind, **kw):
        kw.update(t=round(time.time(), 3), kind=kind); self.events.append(kw); self.evcount += 1
        if not self.a.quiet or kind in ('connect', 'disconnect', 'drop'):
            print('  [%7.1f] %s %s' % (time.time() - self.t0, kind, ' '.join('%s=%s' % (k, v) for k, v in kw.items() if k not in ('t', 'kind'))))

    def ev_since(self, n):
        first = self.evcount - len(self.events)  # the number of the oldest one kept
        return [e for i, e in enumerate(self.events) if first + i >= n], self.evcount

    async def start(self):
        for s in self.seeders:
            await asyncio.start_server(lambda r, w, s=s: self.peer(s, r, w), '0.0.0.0', s['port'])
        await asyncio.start_server(self.http, '0.0.0.0', self.a.port)
        print('Tracker  http://%s:%d/announce   torrent %s (%s, %s)' % (self.ip, self.a.port, self.pay.name, human(self.pay.total), self.pay.ih.hex()))
        print('Seeders  %s' % ', '.join('%d %s%s' % (s['port'], s['kind'], ' partial' if s['have'] else '') for s in self.seeders))
        asyncio.ensure_future(self.report())

    # -- one connection (the board dialling in)
    async def peer(self, s, r, w):
        addr = '%s:%d' % w.get_extra_info('peername')[:2]
        pay = self.pay; fast = False; ext = False; their_meta = None; tasks = []
        queue = deque(); wake = asyncio.Event(); state = dict(choked=True, closed=False)
        try:
            first = await asyncio.wait_for(r.readexactly(20), 30)
            enc = 'plain'
            if first != b'\x13BitTorrent protocol':
                if self.a.no_mse: raise ConnectionError('MSE handshake refused (--no-mse)')
                extra = await asyncio.wait_for(mse_receive(r, w, first, pay.ih), 30); enc = 'mse'
                hs = extra + await r.readexactly(max(0, 68 - len(extra))); extra = hs[68:]; hs = hs[:68]
            else:
                hs = first + await r.readexactly(48); extra = b''
            if hs[28:48] != pay.ih: raise ConnectionError('other torrent')
            reserved = hs[20:28]; ext = bool(reserved[5] & 0x10); fast = bool(reserved[7] & 0x04)
            w.write(b'\x13BitTorrent protocol' + bytes([0, 0, 0, 0, 0, 0x10, 0, 0x04]) + pay.ih + s['peer_id'])
            s['conns'] += 1
            self.event('connect', port=s['port'], peer=addr, enc=enc, fast=int(fast), ext=int(ext))
            msg = lambda mid, body=b'': w.write(struct.pack('>IB', len(body) + 1, mid) + body)
            if s['have'] is None and fast: msg(0x0E)
            else:
                bf = bytearray((pay.npieces + 7) // 8)
                for i in range(pay.npieces):
                    if s['have'] is None or i in s['have']: bf[i >> 3] |= 0x80 >> (i & 7)
                msg(5, bytes(bf))
            if ext:
                msg(20, b'\0' + benc({'m': {'ut_metadata': 2}, 'metadata_size': len(pay.raw_info), 'v': 'swarm.py',
                                      'reqq': 500, 'p': s['port']}))
            await w.drain()

            def reject_all():
                while queue:
                    i, b, n, _ = queue.popleft()
                    if fast: msg(0x10, struct.pack('>III', i, b, n)); s['rejected'] += 1
                s['inflight'] = 0

            def choke(on):
                state['choked'] = on; msg(0 if on else 1)
                if on: reject_all()

            async def sender():
                while not state['closed']:
                    if not queue:
                        wake.clear(); await wake.wait(); continue
                    i, b, n, ready = queue[0]
                    if ready > time.monotonic(): await asyncio.sleep(ready - time.monotonic()); continue
                    queue.popleft(); s['inflight'] = len(queue)
                    await s['bucket'].take(n); await self.total.take(n)
                    if state['choked'] or state['closed']: continue
                    data = pay.read(i * pay.plen + b, n)
                    w.write(struct.pack('>IBII', 9 + n, 7, i, b) + data); s['sent'] += n
                    await w.drain()

            async def flaky():
                rng = random.Random(self.a.seed * 31 + s['port'] + s['conns'])
                while not state['closed']:
                    await asyncio.sleep(rng.uniform(30, 120))
                    if rng.random() < 0.5:
                        d = rng.uniform(5, 15); self.event('choke', port=s['port'], secs=round(d, 1))
                        choke(True); await w.drain(); await asyncio.sleep(d)
                        if state['closed']: return
                        self.event('unchoke', port=s['port']); choke(False); await w.drain()
                    else:
                        self.event('drop', port=s['port'], peer=addr); state['why'] = 'dropped (flaky)'; w.close(); return

            tasks.append(asyncio.ensure_future(sender()))
            if s['kind'] == 'flaky': tasks.append(asyncio.ensure_future(flaky()))
            buf = bytearray(extra)
            while True:
                while len(buf) < 4: buf += await asyncio.wait_for(r.read(65536), 300) or self._eof()
                n = struct.unpack('>I', buf[:4])[0]
                if n > 1 << 20: raise ConnectionError('message too big')
                while len(buf) < 4 + n: buf += await asyncio.wait_for(r.read(65536), 300) or self._eof()
                m = bytes(buf[4:4 + n]); del buf[:4 + n]
                if not m: continue  # keep-alive
                mid = m[0]
                if mid == 2:  # interested
                    if state['choked']: choke(False); await w.drain()
                elif mid == 6:
                    i, b, ln = struct.unpack('>III', m[1:13]); s['requests'] += 1
                    ok = i < pay.npieces and ln <= 131072 and b + ln <= pay.piece_size(i) and (s['have'] is None or i in s['have'])
                    if state['choked'] or not ok:
                        if fast: msg(0x10, m[1:13]); s['rejected'] += 1
                        continue
                    queue.append((i, b, ln, time.monotonic() + self.a.latency)); s['inflight'] = len(queue); wake.set()
                elif mid == 8:
                    key = struct.unpack('>III', m[1:13])
                    for q in list(queue):
                        if q[:3] == key: queue.remove(q)
                    s['inflight'] = len(queue)
                elif mid == 20 and len(m) > 1:
                    d, end = bdec(m, 2)
                    if m[1] == 0:
                        their_meta = d.get('m', {}).get('ut_metadata')
                        self.event('ext', port=s['port'], client=d.get('v', b'?').decode('utf-8', 'replace'), reqq=d.get('reqq'))
                    elif m[1] == 2 and d.get('msg_type') == 0 and their_meta:
                        k = d['piece']; chunk = pay.raw_info[k * BLOCK:(k + 1) * BLOCK]
                        self.event('metadata', port=s['port'], piece=k)
                        msg(20, bytes([their_meta]) + benc({'msg_type': 1, 'piece': k, 'total_size': len(pay.raw_info)}) + chunk)
                        await w.drain()
                # have, bitfield, not interested, port, have_all from the board: nothing to do for a seeder
        except (ConnectionError, asyncio.IncompleteReadError, asyncio.TimeoutError, OSError) as e:
            why = str(e) or type(e).__name__
        else:
            why = 'closed'
        finally:
            state['closed'] = True; wake.set()
            for t in tasks: t.cancel()
            s['inflight'] = 0
            try: w.close()
            except Exception: pass
        self.event('disconnect', port=s['port'], peer=addr, why=state.get('why', why))

    @staticmethod
    def _eof(): raise ConnectionError('closed by peer')

    # -- the tracker, and /stats for bench
    async def http(self, r, w):
        try:
            line = (await asyncio.wait_for(r.readline(), 10)).decode('latin1')
            while (await r.readline()) not in (b'\r\n', b'\n', b''): pass
            path, _, q = line.split(' ')[1].partition('?')
            peer_ip = w.get_extra_info('peername')[0]
            # The seeders are at whatever address the board reached us on: this computer's
            # LAN address can change under a long run (a new DHCP lease).
            if path == '/announce': body = self.announce(q, peer_ip, w.get_extra_info('sockname')[0]); ctype = 'text/plain'
            elif path == '/stats': body = json.dumps(self.stats(q)).encode(); ctype = 'application/json'
            else: body = b'not here'; ctype = 'text/plain'
            w.write(b'HTTP/1.0 200 OK\r\nContent-Type: %s\r\nContent-Length: %d\r\nConnection: close\r\n\r\n' % (ctype.encode(), len(body)) + body)
            await w.drain()
        except Exception as e:
            print('  http error', e)
        finally:
            w.close()

    def announce(self, q, peer_ip, my_ip=None):
        f = {}
        for part in q.split('&'):
            k, _, v = part.partition('='); f[k] = urllib.parse.unquote_to_bytes(v)
        if f.get('info_hash') != self.pay.ih: return benc({'failure reason': 'unknown torrent'})
        port = int(f.get('port', b'0')); left = int(f.get('left', b'0'))
        ev = f.get('event', b'').decode()
        self.event('announce', peer='%s:%d' % (peer_ip, port), event=ev or '-', left=left,
                   downloaded=int(f.get('downloaded', b'0')), uploaded=int(f.get('uploaded', b'0')))
        key = (peer_ip, port)
        if ev == 'stopped': self.announced.pop(key, None)
        else: self.announced[key] = (time.time(), left)
        me = socket.inet_aton(my_ip if my_ip and not my_ip.startswith('127.') else self.ip)
        peers = b''.join(me + struct.pack('>H', s['port']) for s in self.seeders)
        for (ip, p), (t, _) in list(self.announced.items()):  # other boards, as a real tracker would
            if (ip, p) != key and time.time() - t < 600: peers += socket.inet_aton(ip) + struct.pack('>H', p)
        return benc({'interval': self.a.interval, 'min interval': 10, 'peers': peers,
                     'complete': len(self.seeders), 'incomplete': sum(1 for _, l in self.announced.values() if l)})

    def stats(self, q):
        f = urllib.parse.parse_qs(q)
        if 'reset' in f:
            for s in self.seeders: s.update(sent=0, requests=0, rejected=0)
        since = int(f.get('since', ['0'])[0]); evs, nxt = self.ev_since(since)
        return dict(t=time.time(), name=self.pay.name, infohash=self.pay.ih.hex(), total=self.pay.total, next=nxt, events=evs,
                    peers=[{k: s[k] for k in ('port', 'kind', 'rate', 'sent', 'conns', 'requests', 'inflight', 'rejected')}
                           | dict(partial=s['have'] is not None) for s in self.seeders])

    async def report(self):
        last = {s['port']: 0 for s in self.seeders}; lt = time.monotonic()
        while True:
            await asyncio.sleep(2)
            now = time.monotonic(); dt = now - lt; lt = now; tot = 0; parts = []
            for s in self.seeders:
                d = s['sent'] - last[s['port']]; last[s['port']] = s['sent']; tot += d
                if s['conns'] or d: parts.append('%d %s q%d' % (s['port'] % 100, human(d / dt, '/s').replace(' ', ''), s['inflight']))
            if tot or any(s['inflight'] for s in self.seeders):
                print('[%7.1f] sent %s  | %s' % (time.time() - self.t0, human(tot / dt, '/s'), '  '.join(parts)))

def cmd_serve(a):
    path = a.torrent or newest_torrent()
    pay = Payload(load_torrent(path), a.data); pay.check()
    sw = Swarm(a, pay)
    loop = asyncio.new_event_loop()
    loop.run_until_complete(sw.start())
    try: loop.run_forever()
    except KeyboardInterrupt: print()

# ---- bench: drives the board ------------------------------------------------------------------

class SerialBoard:
    """A board running examples/bench, over its USB serial port: it keeps working while the Wi-Fi is down.
    Commands (examples/bench/src/main.cpp): j state, A<do> <gid>, R1/R0 run log, L<n> its lines,
    w drop the Wi-Fi, and a magnet link on a line of its own adds it."""
    def __init__(self, port):
        import termios, threading, tty
        self.fd = os.open(port, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
        import fcntl
        tty.setraw(self.fd); at = termios.tcgetattr(self.fd); at[4] = at[5] = termios.B115200
        at[2] |= termios.CLOCAL | termios.CREAD; termios.tcsetattr(self.fd, termios.TCSANOW, at)
        # The board's USB serial ignores what comes in until the host raises DTR.
        fcntl.ioctl(self.fd, getattr(termios, 'TIOCMBIS', 0x8004746c), struct.pack('I', 0x002 | 0x004)); time.sleep(0.3)
        self.cv = threading.Condition(); self.lines = deque(maxlen=200000); self.count = 0
        threading.Thread(target=self._read, daemon=True).start()
        os.write(self.fd, b'\n'); time.sleep(0.5)  # the first line after opening the port gets lost

    def _read(self):
        import select
        buf = b''
        while True:
            if not select.select([self.fd], [], [], 0.5)[0]: continue
            try: buf += os.read(self.fd, 65536)
            except BlockingIOError: continue
            *done, buf = buf.split(b'\n')
            with self.cv:
                for l in done: self.lines.append(l.rstrip(b'\r').decode('utf-8', 'replace')); self.count += 1
                self.cv.notify_all()

    def drop_wifi(self):
        """Drops the board's Wi-Fi link, as a bad access point would ('w'); it rejoins by itself."""
        self._send('w', lambda l: l.startswith('[net] dropping'))

    def _send(self, cmd, until, timeout=5):
        """Sends a command line; returns the lines from then until one for which until(line) is true."""
        with self.cv: start = self.count
        os.write(self.fd, cmd.encode() + b'\n'); end = time.time() + timeout; got = []
        with self.cv:
            while True:
                first = self.count - len(self.lines)
                new = [l for i, l in enumerate(self.lines) if first + i >= start + len(got)]
                for l in new:
                    got.append(l)
                    if until(l): return got
                left = end - time.time()
                if left <= 0: raise RuntimeError('no answer from the board to %r' % cmd[:20])
                self.cv.wait(left)

    def state(self):
        for tries in (1, 2):
            try: return json.loads(self._send('j', lambda l: l.startswith('[state] '), 3)[-1][8:])
            except (RuntimeError, ValueError):
                if tries == 2: raise
    def act(self, gid, what): self._send('A%s %s' % (what, gid), lambda l: l.startswith('[act]'))
    def runlog_on(self, tag, max_s):
        l = self._send('R1 %d %s' % (max_s, tag), lambda l: l.startswith('[runlog] n='))[-1]
        f = dict(x.split('=') for x in l.split()[1:]); return int(f['n']), int(f['ms'])
    def runlog_off(self): self._send('R0', lambda l: l.startswith('[runlog] stopped'))
    def runlog_get(self, n):
        got = self._send('L%d' % n, lambda l: l.startswith('[runlog-end') or l.startswith('[runlog-none'), 120)
        if got[-1].startswith('[runlog-none'): raise RuntimeError('the board has no run %d' % n)
        return ('\n'.join(l for l in got if l[:2] in ('S,', 'T,', 'E,', '# ')) + '\n').encode()
    def add_magnet(self, uri): os.write(self.fd, uri.encode() + b'\n')

def swarm_stats(url, q=''):
    with urllib.request.urlopen(url.rstrip('/') + '/stats' + q, timeout=3) as r: return json.loads(r.read())

def retry(what, fn, secs):
    end = time.time() + secs; delay = 1
    while True:
        try: return fn()
        except Exception as e:
            if time.time() > end: print('  %s: gave up (%s)' % (what, e)); return None
            print('  %s: %s, trying again' % (what, e)); time.sleep(delay); delay = min(delay * 2, 15)

def pct(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(p / 100 * (len(xs) - 1))))] if xs else 0

def parse_board_log(text):
    S, T, E = [], [], []
    for line in text.splitlines():
        f = line.split(',')
        try:
            if f[0] == 'S': S.append(dict(ms=int(f[1]), down=int(f[2]), up=int(f[3]), heap=int(f[4]), heap_min=int(f[5]), psram=int(f[6]), rssi=int(f[7]), wifi=int(f[8])))
            elif f[0] == 'T': T.append(dict(ms=int(f[1]), gid=f[2], state=f[3], done=int(f[4]), total=int(f[5]), peers=int(f[6]), down=int(f[7]), up=int(f[8])))
            elif f[0] == 'E': E.append(dict(ms=int(f[1]), text=','.join(f[2:])))
        except (IndexError, ValueError): pass
    return S, T, E

def cmd_bench(a):
    os.makedirs(RUNS, exist_ok=True)
    board = SerialBoard(a.serial)
    before = board.state()
    ip = a.board_ip or before.get('ip') or '192.168.1.1'  # the board's address: the route to it picks this computer's
    my_ip = a.ip or lan_ip(ip)
    swarm = a.swarm or 'http://127.0.0.1:%d' % a.port
    tracker = 'http://%s:%d/announce' % (my_ip, a.port)
    path = a.torrent or newest_torrent(); t = load_torrent(path)
    name = t['info']['name'].decode(); total = sum(f['length'] for f in t['info']['files']) if 'files' in t['info'] else t['info']['length']
    st = swarm_stats(swarm)
    if st['infohash'] != infohash(t['info']).hex(): sys.exit('`serve` is seeding %s, not %s.' % (st['name'], name))
    stamp = time.strftime('%Y%m%d-%H%M%S'); tag = a.tag or stamp
    base = os.path.join(RUNS, stamp + ('-' + a.tag if a.tag else ''))
    print('Board %s (%s), swarm %s, tracker %s, torrent %s (%s)' % (a.serial, ip, swarm, tracker, name, human(total)))
    if not before.get('sd'): print('Warning: the board has no storage (no card, no RAM disk): the torrent will not start.')

    old = [x for x in before['list'] if x['name'] == name]
    if old:
        if not a.fresh: sys.exit('%s is already on the board: pass --fresh to delete it (and its files) first.' % name)
        for x in old: board.act(x['gid'], 'delete')
        for _ in range(30):
            time.sleep(1)
            if not [x for x in board.state()['list'] if x['name'] == name]: break
        before = board.state()
    known = {x['gid'] for x in before['list']}
    # The board's other torrents would hold the "running at once" slots (the new
    # one would wait behind them) and share its Wi-Fi: paused for the run, and
    # resumed after it, even if bench stops early.
    others = [] if a.keep_others else [x['gid'] for x in before['list'] if x['state'] in ('metadata', 'downloading', 'waiting', 'seeding')]
    if others:
        print('Pausing the board\'s %d other active torrents for the run' % len(others))
        for g in others: board.act(g, 'pause')
        def resume_others():
            if not others: return
            for g in others: retry('resuming %s' % g, lambda g=g: board.act(g, 'resume'), 30)
            print('Resumed the board\'s %d other torrents' % len(others)); others.clear()
        atexit.register(resume_others)

    ev_next = swarm_stats(swarm, '?reset=1')['next']
    t_a = time.time(); run_n, board_ms0 = board.runlog_on(tag, a.timeout + 300); t_b = time.time()
    mac0 = (t_a + t_b) / 2
    print('Board run log #%s started' % run_n)

    # By magnet link: the serial port can't carry the .torrent file. The magnet
    # names the tracker, and the board fetches the file list from the seeders.
    t_add = time.time()
    board.add_magnet(magnet_of(t, tracker))

    rows, events, gids, skipped = [], [], set(), set()
    first_peer = t_meta = t_first = t_done = None; seen_meta = False; gaps = 0; gap_runs = 0; in_gap = False
    last_sent = {}; live = open(base + '.live.csv', 'w')
    live.write('t,ok,state,done,total,peers,down,up,board_down,swarm_sent_bps,swarm_inflight,' +
               ','.join('p%d_bps' % p['port'] for p in st['peers']) + '\n')
    end = t_add + a.timeout; last_t = time.time(); t_drop = None; t_back = None; t_ipchange = None
    while time.time() < end:
        time.sleep(max(0, 1 - (time.time() - last_t))); now = time.time(); dt = now - last_t; last_t = now
        # The tracker's address is in the magnet: if this computer's LAN address changes
        # (a new DHCP lease, its Wi-Fi rejoining), the board can't announce any more
        # and the rest of the run measures nothing. Say so, loudly, in the summary.
        if t_ipchange is None and int(now - t_add) % 10 == 0:
            try: cur = a.ip or lan_ip(ip)
            except OSError: cur = None
            if cur and cur != my_ip:
                t_ipchange = now
                print('[%6.0fs] WARNING: this computer is now %s, not %s: the board can no longer reach the tracker; the rest of this run is void' % (now - t_add, cur, my_ip))
        if a.drop_at and t_drop is None and now - t_add >= a.drop_at:
            board.drop_wifi(); t_drop = time.time(); print('[%6.0fs] dropped the board\'s Wi-Fi' % (t_drop - t_add))
        item = None
        try:
            s = board.state(); ok = True
            new = [x for x in s['list'] if x['gid'] not in known]
            item = next((x for x in new if x['name'] == name), new[0] if new else None)
            if in_gap: in_gap = False
        except Exception:
            s = None; ok = False; gaps += 1
            if not in_gap: gap_runs += 1; in_gap = True
        try:
            sw = swarm_stats(swarm, '?since=%d' % ev_next); ev_next = sw['next']; events += sw['events']
        except Exception:
            sw = None
        per = []
        if sw:
            for p in sw['peers']:
                per.append((p['sent'] - last_sent.get(p['port'], 0)) / dt); last_sent[p['port']] = p['sent']
            # Back after the drop: the seeders send again, 5 s or more after it.
            if t_drop and t_back is None and now - t_drop > 5 and sum(per) > 0: t_back = now
            if first_peer is None and any(e['kind'] == 'connect' for e in events): first_peer = next(e['t'] for e in events if e['kind'] == 'connect')
        if item:
            gids.add(item['gid'])
            if item['state'] == 'metadata': seen_meta = True
            elif seen_meta and t_meta is None: t_meta = now
            if item.get('choosing') and item['gid'] not in skipped:
                board.act(item['gid'], 'skip'); skipped.add(item['gid'])
            if item['done'] > 0 and t_first is None: t_first = now
            if item['total'] and item['done'] >= item['total'] and item['state'] in ('seeding', 'done'): t_done = now
        live.write('%.3f,%d,%s,%s,%s,%s,%s,%s,%s,%.0f,%s,%s\n' % (
            now, ok, item['state'] if item else '', item['done'] if item else '', item['total'] if item else '',
            item['peers'] if item else '', item['down'] if item else '', item['up'] if item else '', s['down'] if s else '',
            sum(per), sum(p['inflight'] for p in sw['peers']) if sw else '', ','.join('%.0f' % x for x in per)))
        live.flush()
        if item:
            print('[%6.0fs] %-11s %5.1f%%  %s  %d peers  swarm %s' % (now - t_add, item['state'], 100 * item['done'] / max(1, item['total'] or total),
                  human(item['down'], '/s'), item['peers'], human(sum(per), '/s')))
        elif not ok:
            print('[%6.0fs] board not answering' % (now - t_add))
        if t_done: break
    live.close()
    if not t_done: print('Timed out after %d s.' % a.timeout)

    retry('stopping the run log', board.runlog_off, 300)
    raw = retry('fetching the run log', lambda: board.runlog_get(run_n), 300)
    S, T, E = parse_board_log(raw.decode('utf-8', 'replace')) if raw else ([], [], [])
    if raw:
        with open(base + '.board.csv', 'wb') as f: f.write(raw)
    with open(base + '.events.json', 'w') as f: json.dump(events, f, indent=0)
    with board.cv, open(base + '.serial.log', 'w') as f: f.write('\n'.join(board.lines) + '\n')
    at = lambda ms: mac0 + (ms - board_ms0) / 1000

    # Speed samples: the board log's (1 s, no gaps) if there is one, else the polls.
    mine = [x for x in T if any(g.startswith(x['gid']) or x['gid'].startswith(g) for g in gids)] if gids else []
    if mine:
        samples = [(at(x['ms']), x['down'], x['state']) for x in mine]; src = 'board log'
    else:
        import csv
        samples = [(float(r['t']), int(r['down']), r['state']) for r in csv.DictReader(open(base + '.live.csv')) if r['down']]
        src = 'polls'
    dl = [(tt, d) for tt, d, stt in samples if stt == 'downloading' and (t_first is None or tt >= t_first - 1) and (t_done is None or tt <= t_done)]
    downs = [d for _, d in dl]
    if dl and dl[-1][0] - dl[0][0] > 300: steady = [d for tt, d in dl if tt >= dl[-1][0] - 300]
    else: k = len(downs) // 10; steady = downs[k:len(downs) - k] if len(downs) >= 10 else downs
    stalls, stall_s, run = 0, 0, 0
    for d in downs:
        if d == 0: stall_s += 1; run += 1
        else:
            if run: stalls += 1
            run = 0
    if run: stalls += 1
    drops = [e for e in E if e['text'].startswith('wifi lost')]
    down_secs = sum(1 for x in S if not x['wifi'])
    sent = {p['port']: last_sent.get(p['port'], 0) for p in st['peers']}
    summ = dict(
        run=stamp, tag=a.tag, board=a.serial, board_ip=ip, torrent=name, size=total, mode='magnet', speed_from=src,
        complete=bool(t_done),
        time_to_first_peer=round(first_peer - t_add, 1) if first_peer else None,
        time_to_metadata=round(t_meta - t_add, 1) if t_meta else None,
        time_to_complete=round(t_done - t_add, 1) if t_done else None,
        mac_ip_changed_at=round(t_ipchange - t_add, 1) if t_ipchange else None,
        wifi_dropped_at=round(t_drop - t_add, 1) if t_drop else None,
        recovery_after_drop=round(t_back - t_drop, 1) if t_back else None,
        avg_kbps=round(total / (t_done - t_first) / KB, 1) if t_done and t_first and t_done > t_first else None,
        steady_kbps=round(statistics.mean(steady) / KB, 1) if steady else None,
        p10_kbps=round(pct(downs, 10) / KB, 1), p50_kbps=round(pct(downs, 50) / KB, 1), p90_kbps=round(pct(downs, 90) / KB, 1),
        stdev_kbps=round(statistics.pstdev(downs) / KB, 1) if downs else None,
        stalls=stalls, stall_secs=stall_s, poll_gaps=gap_runs, poll_gap_secs=gaps,
        paused_others=len(others), swarm_sent=sum(sent.values()), overhead=round(sum(sent.values()) / total, 3) if total else None,
        swarm_sent_by_port=sent,
        swarm_connects=sum(1 for e in events if e['kind'] == 'connect'), swarm_disconnects=sum(1 for e in events if e['kind'] == 'disconnect'),
        swarm_encrypted=sum(1 for e in events if e['kind'] == 'connect' and e.get('enc') == 'mse'),
        announces=sum(1 for e in events if e['kind'] == 'announce'),
        board_log_samples=len(S), rssi_min=min((x['rssi'] for x in S if x['wifi']), default=None),
        rssi_mean=round(statistics.mean([x['rssi'] for x in S if x['wifi']]), 1) if any(x['wifi'] for x in S) else None,
        rssi_max=max((x['rssi'] for x in S if x['wifi']), default=None), wifi_drops=len(drops), wifi_down_secs=down_secs,
        heap_free_min=min((x['heap'] for x in S), default=None), heap_min_ever=S[-1]['heap_min'] if S else None,
        psram_free_min=min((x['psram'] for x in S), default=None),
    )
    with open(base + '.summary.json', 'w') as f: json.dump(summ, f, indent=1)
    print('\n' + '\n'.join('  %-20s %s' % (k, v) for k, v in summ.items()))
    print('\nFiles: %s.{live.csv,board.csv,events.json,summary.json,serial.log}' % base)
    if a.cleanup:
        for g in gids: retry('deleting', lambda g=g: board.act(g, 'delete'), 30)
    if others: resume_others()

# ---- command line ----------------------------------------------------------------------------

def main():
    sys.stdout.reconfigure(line_buffering=True)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    m = sub.add_parser('make', help='make test data and its .torrent')
    m.add_argument('--size', default='512M'); m.add_argument('--piece', default='1M')
    m.add_argument('--files', type=int, default=1); m.add_argument('--seed', type=int, default=1)
    m.add_argument('--name'); m.add_argument('--public', action='store_true', help='not private: DHT and PEX stay on')
    m.add_argument('--force', action='store_true')
    m.add_argument('--ip', help="this computer's address on the LAN (found by itself)"); m.add_argument('--port', type=int, default=6969)
    s = sub.add_parser('serve', help='run the tracker and the seeders')
    s.add_argument('--torrent', help='default: the newest in .swarm/'); s.add_argument('--data', default=DATA)
    s.add_argument('--peers', type=int, default=8); s.add_argument('--mix', help='e.g. fast:4,slow:2,flaky:2 (overrides --peers)')
    s.add_argument('--rate', help='all seeders together, e.g. 4M (bytes/s)'); s.add_argument('--peer-rate', help='each fast/flaky seeder')
    s.add_argument('--slow-rate', default='100K'); s.add_argument('--latency', type=ms_arg, default=0.0, help='e.g. 40ms, before each block')
    s.add_argument('--partial', type=int, default=0, help='this many seeders hold only 60%% of the pieces')
    s.add_argument('--no-mse', action='store_true', help='refuse encrypted handshakes (aria2 then retries in plain)')
    s.add_argument('--interval', type=int, default=60, help='tracker announce interval, s')
    s.add_argument('--base-port', type=int, default=6890); s.add_argument('--seed', type=int, default=1)
    s.add_argument('--quiet', action='store_true'); s.add_argument('--ip'); s.add_argument('--port', type=int, default=6969)
    b = sub.add_parser('bench', help='add the torrent on a board running examples/bench and measure it')
    b.add_argument('--serial', required=True, help="the board's USB serial port, e.g. /dev/cu.usbmodem1101")
    b.add_argument('--board-ip', help="the board's address (default: what it says it has)")
    b.add_argument('--torrent', help='default: the newest in .swarm/')
    b.add_argument('--swarm', help='where serve runs (default this computer)'); b.add_argument('--ip', help="this computer's LAN address, for the tracker URL")
    b.add_argument('--port', type=int, default=6969)
    b.add_argument('--timeout', type=int, default=3600); b.add_argument('--tag', help='label for the run files')
    b.add_argument('--fresh', action='store_true', help='delete the torrent (and its files) on the board first')
    b.add_argument('--cleanup', action='store_true', help='delete it again at the end')
    b.add_argument('--keep-others', action='store_true', help="leave the board's other torrents running (by default they are paused for the run)")
    b.add_argument('--drop-at', type=int, metavar='SECS', help="drop the board's Wi-Fi this long after adding, and time how long until data flows again")
    a = ap.parse_args()
    {'make': cmd_make, 'serve': cmd_serve, 'bench': cmd_bench}[a.cmd](a)

if __name__ == '__main__':
    main()
