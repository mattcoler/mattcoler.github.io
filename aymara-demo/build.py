"""Cut Aymara diphones from eSpeak NG's Quechua voice. Needs espeak-ng and numpy."""
import json, numpy as np
from es import synth, rate

# key (shown in unit labels) -> (eSpeak phoneme code, number of phoneme events)
V = {v: ('%' + v, 1) for v in 'aiueo'}                          # unstressed
V.update({s: ("'" + v, 1) for s, v in zip('áíúéó', 'aiueo')})   # stressed
C = {}
for k, c in [('p','p'),('t','t'),('ch','tS'),('k','k'),('q','q')]:
    C[k] = (c, 1); C[k + 'h'] = (c + 'h', 2); C[k + "'"] = (c + '`?', 2)
C.update({k: (c, 1) for k, c in [('s','s'),('x','X'),('h','h'),('l','l'),('ll','l^'),('m','m'),('n','n'),('ñ','n^'),('w','w'),('y','j'),('r','*')]})
P = {**V, **C}
STOP = {k for k in C if k.rstrip("h'") in ('p','t','ch','k','q')}

def at(ms): return int(ms * rate / 1000)
def cut_point(k, ev, i, n):
    """Where a phone is split: inside the closure for stops, else halfway."""
    start, end = ev[i][1], ev[i + n][1]
    return at(max(start - 20, 0)) if k in STOP else at((start + end) / 2)

units, out, pos, bad = {}, [], 0, []
def ulaw(x):
    x = np.clip(x.astype(np.int32), -32635, 32635); s = np.where(x < 0, 0x80, 0); m = np.abs(x) + 0x84
    e = np.floor(np.log2(m)).astype(np.int32) - 7
    return (~(s | (e << 4) | ((m >> (e + 3)) & 15)) & 255).astype(np.uint8)
def unpause(w, ev):
    """eSpeak puts a break after i before another vowel; splice it out."""
    for i in range(len(ev) - 3):
        if ev[i][0] == '':
            t0, t1 = ev[i][1], ev[i + 1][1]
            w = np.concatenate((w[:at(t0)], w[at(t1):]))
            return w, ev[:i] + [(n, t - (t1 - t0)) for n, t in ev[i + 1:]]
    return w, ev

def add(name, x):
    global pos
    units[name] = [pos, len(x)]; out.append(ulaw(x)); pos += len(x)

for a, (ca, na) in P.items():
    w, ev = synth(f'[[{ca}]]'); add(a, w[:at(ev[-1][1])])              # phone on its own
    w, ev = synth(f'[[{ca}t%a]]')                                        # pau-a
    add('pau-' + a, w[:cut_point(a, ev, 0, na)])
    w, ev = synth(f'[[t%a{ca}]]')                                        # a-pau
    if len(ev) != 2 + na + 2: bad.append((a, ev))
    add(a + '-pau', w[cut_point(a, ev, 2, na):])
    for b, (cb, nb) in P.items():
        w, ev = unpause(*synth(f'[[t%a{ca}{cb}t%a]]'))
        if len(ev) != 2 + na + nb + 4:
            if (a, b) != ('r', 'r'): bad.append((a + '-' + b, ev))
            x = w[cut_point(a, ev, 2, na):ev[3][1] * rate // 1000]   # eSpeak merges r r
        else:
            x = w[cut_point(a, ev, 2, na):cut_point(b, ev, 2 + na, nb)]
        add(a + '-' + b, x)

json.dump({'rate': rate, 'units': units}, open('data/units.json', 'w'), separators=(',', ':'))
def save():
    np.concatenate(out).tofile('data/units.bin')

# example words: a whole-word eSpeak rendering to compare against
import g2p
examples = []
for word, gloss in g2p.EXAMPLES:
    phones = g2p.phones(word)
    w, ev = synth('[[' + ''.join(P[p][0] for p in phones) + ']]')
    add('word:' + word, w)
    examples.append([word, gloss])
save()
json.dump({'rate': rate, 'units': units, 'examples': examples}, open('data/units.json', 'w'), ensure_ascii=False, separators=(',', ':'))
short = [k for k, v in units.items() if v[1] < at(15)]
print(len(P), 'phones;', len(units), 'units;', round(pos / rate, 1), 's; unexpected:', len(bad), bad[:6], '; very short:', len(short), short[:8])
