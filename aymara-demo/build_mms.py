"""Cut diphones from Meta's Central Aymara voice (facebook/mms-tts-ayr, CC-BY-NC 4.0).
Put this next to render_mms.py and g2p.js, then:  python build_mms.py
Writes mms_units.zip (units.bin + units.json) for the demo page."""
import json, re, zipfile
import numpy as np, torch
from transformers import VitsModel, AutoTokenizer, set_seed

MODEL = "facebook/mms-tts-ayr"
STOPS = [k + s for k in ("p", "t", "ch", "k", "q") for s in ("", "h", "'")]
CONS = STOPS + ["s", "x", "h", "l", "ll", "m", "n", "ñ", "w", "y", "r"]
PLAIN = ["a", "i", "u", "e", "o"]
STRESSED = dict(zip("áíúéó", PLAIN))          # same letter, stressed position
PHONES = CONS + PLAIN + list(STRESSED)
UVULAR = {"q", "qh", "q'", "x"}


def spell(p, other=None):
    """Spelling to feed the model. [e o] next to a uvular are written i, u."""
    if p == "h":
        return "j"
    v = STRESSED.get(p, p)
    if v in ("e", "o") and other in UVULAR:
        return {"e": "i", "o": "u"}[v]
    return v


def carrier(a, b):
    """Word containing a-b, and which of its pieces they are. The model stresses the
    next-to-last vowel, so pad after an unstressed vowel to keep stress off it."""
    vowel = lambda p: p is not None and p not in CONS
    pieces = ([] if a is None else ["t", "a", spell(a, b)])
    ia = None if a is None else 2
    ib = None
    if b is not None:
        ib = len(pieces)
        pieces.append(spell(b, a))
    last = b if b is not None else a
    if vowel(a) and vowel(b):
        tail = ["t", "a"]
    elif b is None:                      # word-final
        tail = []
        if a in CONS:
            pieces = ["t", "a", "t", "a", spell(a)]; ia = 4
        elif a in STRESSED:
            pieces = [spell(a)]; ia = 0
        else:
            pieces = ["t", "a", "t", "a", spell(a)]; ia = 4
    else:
        stressed = a in STRESSED or b in STRESSED
        if a in CONS and b in CONS:
            tail = ["a"]
        elif vowel(last):                # CV, or a word-initial vowel
            tail = ["t", "a"] if stressed else ["t", "a", "t", "a"]
        elif vowel(a):                   # VC
            tail = ["a"] if stressed else ["a", "t", "a"]
        else:                            # word-initial consonant
            tail = ["a", "t", "a"]
    return pieces + tail, ia, ib


def load():
    return VitsModel.from_pretrained(MODEL).eval(), AutoTokenizer.from_pretrained(MODEL)


def main():
    model, tok = load()
    model.noise_scale, model.noise_scale_duration = 0.3, 0.3
    rate = model.config.sampling_rate
    seen, vocab = {}, tok.get_vocab()
    model.duration_predictor.register_forward_hook(lambda m, i, o: seen.update(logd=o))

    def speak(text):
        """Audio plus the (start, end) sample of every letter."""
        # Build the input by hand: a blank (id 0) around every letter. The library
        # tokenizer splits words wherever the letter it uses as blank occurs.
        ids = [0] * (2 * len(text) + 1)
        ids[1::2] = [vocab[c] for c in text]
        enc = {"input_ids": torch.tensor([ids])}
        set_seed(1)
        with torch.no_grad():
            wav = model(**enc).waveform[0].numpy()
        frames = torch.ceil(torch.exp(seen["logd"][0, 0]) / model.speaking_rate).numpy()
        edge = np.concatenate(([0], np.cumsum(frames))) * len(wav) / frames.sum()
        letters = range(1, len(ids), 2)
        # a blank between two letters is shared between them
        spans = [(int((edge[i - 1] + edge[i]) / 2) if i else int(edge[i]),
                  int((edge[i + 1] + edge[min(i + 2, len(ids))]) / 2)) for i in letters]
        return wav, spans

    def cut_point(wav, span, p):
        start, end = span
        if p not in STOPS:
            return (start + end) // 2
        # stops: cut at the quietest 10 ms in the first part, inside the closure
        n = rate // 100
        lo, hi = max(start - n, 0), max(start + (end - start) // 2, start + 1)
        best = min(range(lo, hi, n // 4), key=lambda i: float(np.sum(wav[i:i + n] ** 2)))
        return min(best + n // 2, len(wav))

    def segment(a, b):
        pieces, ia, ib = carrier(a, b)
        wav, spans = speak("".join(pieces))
        def span(i):
            first = sum(map(len, pieces[:i]))
            return spans[first][0], spans[first + len(pieces[i]) - 1][1]
        start = 0 if a is None else cut_point(wav, span(ia), a)
        end = len(wav) if b is None else cut_point(wav, span(ib), b)
        return wav[start:max(end, start + 1)]

    units, chunks, pos = {}, [], 0

    def add(name, x):
        nonlocal pos
        x = np.clip(x * 3.5 * 32767, -32635, 32635).astype(np.int32)     # gain, then mu-law
        sign, m = np.where(x < 0, 0x80, 0), np.abs(x) + 0x84
        e = np.floor(np.log2(m)).astype(np.int32) - 7
        chunks.append((~(sign | (e << 4) | ((m >> (e + 3)) & 15)) & 255).astype(np.uint8))
        units[name] = [pos, len(x)]
        pos += len(x)

    for n, p in enumerate(PHONES, 1):
        first, second = segment(None, p), segment(p, None)
        add("pau-" + p, first)
        add(p + "-pau", second)
        add(p, np.concatenate((first, second)))
        for q in PHONES:
            add(p + "-" + q, segment(p, q))
        print(f"{n}/{len(PHONES)}  {p}", flush=True)

    src = open("g2p.js", encoding="utf-8").read().split("EXAMPLES=")[1]
    examples = [[w, g] for _, w, g in re.findall(r"""\[(['"])(.+?)\1,'([^']+)'\]""", src)]
    for word, _ in examples:
        add("word:" + word, speak(word)[0])

    meta = json.dumps({"rate": rate, "units": units, "examples": examples},
                      ensure_ascii=False, separators=(",", ":"))
    with zipfile.ZipFile("mms_units.zip", "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("units.bin", np.concatenate(chunks).tobytes())
        z.writestr("units.json", meta.encode("utf-8"))
    print(f"Done: {len(units)} units, {len(examples)} words. Attach mms_units.zip.")


if __name__ == "__main__":
    main()
