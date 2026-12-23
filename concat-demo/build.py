#!/usr/bin/env python3
"""Unpack the Festival kal_diphone group file (LPC + mu-law residual) into
data/units.bin + data/units.json, and CMUdict into data/dict.json.
Needs: festvox-kallpc16k (apt), numpy, scipy, cmudict (pip)."""
import json, re, struct
import numpy as np, cmudict
from scipy.signal import lfilter, lfiltic

SRC = '/usr/share/festival/voices/english/kal_diphone/group/kallpc16k.group'
d = open(SRC, 'rb').read()
p = d.index(b'EST_Header_End\n') + 15
index = []
for _ in range(1619):
    e = d.index(b'\n', p); index.append(d[p:e].decode().split()); p = e + 1
base = p

def ulaw_decode(b):
    u = ~np.frombuffer(b, np.uint8) & 0xFF
    t = (((u & 0x0F).astype(np.int32) << 3) + 0x84) << ((u >> 4) & 7)
    return np.where(u & 0x80, 0x84 - t, t - 0x84).astype(np.float64)

def ulaw_encode(x):
    x = np.clip(np.round(x), -32635, 32635).astype(np.int32)
    sign = np.where(x < 0, 0x80, 0); m = np.abs(x) + 0x84
    exp = np.floor(np.log2(m)).astype(np.int32) - 7
    return (~(sign | (exp << 4) | ((m >> (exp + 3)) & 0x0F)) & 0xFF).astype(np.uint8)

out, units, pos = [], {}, 0
for name, toff, soff, mid in index:
    t0, s0, mid = base + int(toff), base + int(soff), int(mid)
    h = d.index(b'EST_Header_End\n', t0) + 15
    hdr = d[t0:h].decode()
    n = int(re.search(r'NumFrames (\d+)', hdr)[1]); ch = int(re.search(r'NumChannels (\d+)', hdr)[1])
    order = '<' if 'ByteOrder 01' in hdr else '>'
    f = np.frombuffer(d, order + 'f4', n * (ch + 2), h).reshape(n, ch + 2)
    times, coefs = f[:, 0], f[:, 3:]          # time, break flag, lpc_0, a1..a16
    assert d[s0:s0 + 4] == b'.snd'
    off, size = struct.unpack('>II', d[s0 + 4:s0 + 12])
    res = ulaw_decode(d[s0 + off:s0 + off + size])
    ends = np.minimum(np.round(times * 16000).astype(int), len(res)); ends[-1] = len(res)
    y, hist, start = np.zeros(len(res)), np.zeros(16), 0
    for i, end in enumerate(ends):
        if end <= start: continue
        a = np.concatenate(([1.0], -coefs[i].astype(np.float64)))
        y[start:end] = lfilter([1.0], a, res[start:end], zi=lfiltic([1.0], a, hist))[0]
        hist = np.concatenate((y[start:end][::-1], hist))[:16]
        start = end
    units[name] = [pos, len(y), int(ends[max(mid - 1, 0)])]
    out.append(ulaw_encode(y)); pos += len(y)
    assert np.isfinite(y).all()
np.concatenate(out).tofile('data/units.bin')
json.dump(units, open('data/units.json', 'w'), separators=(',', ':'))
words = {w: ' '.join(v[0]) for w, v in cmudict.dict().items() if re.fullmatch(r"[a-z][a-z'\-]*", w)}
json.dump(words, open('data/dict.json', 'w'), separators=(',', ':'))
print(len(units), 'units', pos / 16000, 's;', len(words), 'words')
