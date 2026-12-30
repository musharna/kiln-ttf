"""Check every frame of the sprite-sheet font against the numpy sampler: 24 views and 8 denoising steps.

The control must FAIL: the same frames compared with another prompt's object."""

import sys

import numpy as np

import verify as base
from sampler import parse, sample

PAD = " " * 2400


def drawn(text):
    out, h, z = {k: set() for k in range(32)}, None, None
    for g in base.shape(text + PAD)[0]:
        if g[0] in "RQ" and "." in g:
            h, z = map(int, g[1:].split("."))
        elif g[0] == "F":
            x, f, mask, k = map(int, g[1:].split("."))
            out[k].add((h, z, x, f, mask))
        elif g[0] == "Z":
            x, f, n = map(int, g[1:].split("."))
            out[24 + n].add((h, z, x, f))
        elif g[0] == "Y":
            sys.exit(f"block without a color: {g}")
    return out


def wanted(text):
    p = parse(text, base.m["prng"])
    steps = [v.reshape(16, 16, 16) for v in sample(base.m, p, trace=True)]
    fill = [base.fills(p, v.ravel()).reshape(16, 16, 16) for v in steps]
    out = {}
    for n in range(8):
        q = np.pad(steps[n], 1) > 0
        near = sum(
            np.roll(q, d, axis).astype(int) for axis in range(3) for d in (1, -1)
        )[1:-1, 1:-1, 1:-1]
        shown = np.argwhere((steps[n] > 0) & (near < 6))
        out[24 + n] = {(h, z, x, fill[n][h, z, x]) for h, z, x in shown}
    v = np.pad(steps[8], 1)
    for k in range(24):
        a = np.radians(30 + 15 * k)
        c_, s_ = np.cos(a), np.sin(a)
        got = set()
        for h, z, x in np.argwhere(steps[8]):
            f, mask = fill[8][h, z, x], 0
            for bit, dz, dx in ((1, 0, 1), (2, 0, -1), (4, 1, 0), (8, -1, 0)):
                if dx * s_ + dz * c_ > 1e-6 and not v[h + 1, z + 1 + dz, x + 1 + dx]:
                    mask |= bit
            if mask:
                got.add((h, z, x, f, mask))
            if not v[h + 2, z + 1, x + 1]:
                got.add((h, z, x, f, 0))
        out[k] = got
    return out


if __name__ == "__main__":
    texts = ["red mushroom", "blue castle 7", "house", "pink boat 3", "duck", "snowman x", "cat on a boat", "red duck on a blue castle", "house on a car in the snow"]
    bad = 0
    for t in texts:
        a, b = drawn(t), wanted(t)
        wrong = [k for k in b if a[k] != b[k]]
        bad += len(wrong)
        if wrong:
            k = wrong[0]
            print("MISMATCH", t, "frames", wrong, "extra", sorted(a[k] - b[k])[:3], "missing", sorted(b[k] - a[k])[:3])
    control = sum(drawn("duck")[k] == wanted("duck 5")[k] for k in range(32))
    glyphs = [len(base.shape(t + PAD)[0]) for t in texts]
    print(f"{len(texts)} prompts x 32 frames, {bad} wrong; control frames matching (must be 0): {control}; glyphs {max(glyphs)}")
    print(f"shaping {np.median([base.shape(t + PAD)[1] for t in texts]) * 1000:.0f} ms")
    sys.exit(bool(bad or control))
