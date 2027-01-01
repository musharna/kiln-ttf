"""Compile build/model.npz into build/Kiln.ttf.

The font does all of it in ordinary shaping: reads the words, makes its own noise from the
rest of the text, runs 8 denoising steps on a 16x16x16 block grid, hides covered faces and
draws the blocks in color. TURN turns the camera, PLAY picks the denoising step."""

import sys
import time

import numpy as np
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont, newTable
from fontTools.ttLib.tables import otTables as T_
from fontTools.ttLib.tables.TupleVariation import TupleVariation
from fontTools.varLib import builder as VB

from ot import Layout, gdef, table
from sampler import CARRY, COLORS, DECK, GROUND_OF, IGNORED, NATURAL, OTHER, RIDE, SETTINGS, SUBJECTS
from sampler import K, T, U, char_values, word_values

t0 = time.time()
# --film: draw every frame at once in an 8 x 4 sheet (24 views, then steps 0-7) for CSS to slide through
FILM = "--film" in sys.argv
NAME = "KilnFilm" if FILM else "Kiln"
FRAMES, COLS, CELL_W, CELL_H = 24, 8, 2048, 2170
frame_at = lambda k: (k % COLS * CELL_W, -(k // COLS) * CELL_H) if FILM else (0, 0)
m = np.load("build/model.npz")
DIST, PICK, FIRST, PRNG, CONST, CODES = (
    m[k] for k in ("dist", "pick", "first", "prng", "const", "codes")
)
P, D = DIST.shape[1], PICK.shape[1]
I, A, W = range(1, 15), range(16), range(U)  # inner cells, all cells, noise levels
NS, NC = 12, 12

# ------------------------------------------------------------------ colors
PRIMARY = [
    "#d94a43",
    "#ee8434",
    "#f4c53d",
    "#5fa552",
    "#2f9c95",
    "#3f74c9",
    "#8558b8",
    "#ea85ab",
    "#f3efe6",
    "#3b3d4a",
    "#8f949e",
    "#8a5a3a",
]
FIXED = {2: "#f3e9d2", 3: "#875836", 4: "#549a4a", 5: "#34364a", 7: "#f5b335"}
GROUND = [
    "#86ba62",
    "#5b9bd8",
    "#e9cf94",
    "#eef3f8",
    "#a9adb5",
]  # grass, water, sand, snow, stone
FILL = PRIMARY + list(FIXED.values()) + GROUND
F_FIXED = {s: 12 + i for i, s in enumerate(FIXED)}
NF = len(FILL)
SHADE = [1.0, 0.84, 0.66, 0.74, 0.58]  # top, +x, -x, +z, -z

# ------------------------------------------------------------------ glyph names
letters = [chr(c) for c in range(32, 127)]
base = {c: "c%02x" % ord(c) for c in letters}
mk = {c: "m%02x" % ord(c) for c in letters}
narrow = {c: "v%02x" % ord(c) for c in letters}  # caption letters for long prompts
tiny = {c: "x%02x" % ord(c) for c in letters}  # and for very long ones
S = lambda x, s, a: f"s{x}.{s}.{a}"
nx = lambda x, u: f"n{x}.{u}"
pn = lambda p, u: f"p{p}.{u}"
Dg = lambda x, d: f"d{x}.{d}"
M = lambda x, s, b: f"M{x}.{s}.{b}"
V = lambda x, f, b: f"V{x}.{f}.{b}"
Tc = lambda x, f: f"T{x}.{f}"
Row, Top = (lambda h, z: f"R{h}.{z}"), (lambda h, z: f"Q{h}.{z}")
C = lambda c: f"k{c}"

# pattern glyphs: k = whole object, j = carrier, r = rider standing on layer n; each row is stored as two halves
C2 = lambda c: f"j{c}"
C3 = lambda c, n: f"r{c}.{n}"
decks = sorted(set(DECK))
grid = CODES.reshape(-1, 16, 16, 16)
owner = {C(c): (c, 0, 0, 15) for c in range(NS * 32)}  # glyph -> pattern number, lift, first layer, end layer
owner |= {C2(c): (CARRY + c, 0, 0, DECK[c // 16]) for c in range(NS * 16)}
owner |= {C3(c, n): (RIDE + c, n, n, 15) for c in range(NS * 16) for n in decks}
HALF = {"w": slice(1, 8), "y": slice(8, 15)}
halves = {"w": {}, "y": {}}
rowpat = {}
for side, cells in HALF.items():
    for g, (c, lift, lo, hi) in owner.items():
        for h in range(lo, hi):
            for z in I:
                key = grid[c, h - lift, z, cells].tobytes()
                n = halves[side].setdefault(key, len(halves[side]))
                rowpat[side, g, h, z] = f"{side}{n}"
Codes = list(owner)
Pats = {side: [f"{side}{i}" for i in range(len(v))] for side, v in halves.items()}

g_bases = (
    [base[c] for c in letters]
    + [narrow[c] for c in letters]
    + [tiny[c] for c in letters]
    + ["cut"]
    + [Row(h, z) for h in range(15) for z in I]
    + [Top(h, z) for h in range(15) for z in I]
)
# a, b = first object and its color; e, c = second object and its color; s = setting
tok = [f"{t}{i}" for t in "ae" for i in range(NS + 1)] + [f"{t}{i}" for t in "bc" for i in range(NC + 1)]
tok += [f"s{i}" for i in range(6)] + ["skip"]
hs = [f"h{j}.{v}" for j in range(3) for v in list(W) + ["N"]]
small = (
    ["X", "lead", "dead", "k0_", "j0_", "g0_"]
    + [f"g{i}" for i in range(5)]
    + [f"E{h}" for h in range(15)]
    + [f"I{x}" for x in I]
)
marks = (
    [mk[c] for c in letters]
    + tok
    + hs
    + small
    + Codes
    + [f"B{c}" for c in range(NS * 16)]
    + Pats["w"]
    + Pats["y"]
    + [S(x, s, a) for x in A for s in range(K) for a in range(7)]
    + [nx(x, u) for x in I for u in W]
    + [pn(p, u) for p in range(2, P) for u in W]
    + [Dg(x, d) for x in I for d in range(D)]
    + [M(x, s, b) for x in I for s in range(1, K) for b in range(16)]
    + [V(x, f, b) for x in I for f in range(NF) for b in range(16)]
    + [f"o{x}" for x in I]
    + [f"O{x}" for x in I]
    + [Tc(x, f) for x in I for f in range(NF)]
)
faces = ["top", "xp", "xm", "zp", "zm"]
SIDES = [(1, "xp"), (2, "xm"), (4, "zp"), (8, "zm")]
YAW0 = 30
F = lambda x, f, open_, k: f"F{x}.{f}.{open_}.{k}"  # a block in view k: open side faces, or 0 for the top
Z = lambda x, f, n: f"Z{x}.{f}.{n}"  # a whole block at step n
Y = lambda x, s, n: f"Y{x}.{s}.{n}"  # the same, color not known yet


def toward(k):
    """Bits of the side faces that point at the camera in view k."""
    a = np.radians(YAW0 + 360 * k / FRAMES)
    c, s = np.cos(a), np.sin(a)
    return sum(bit for bit, n in ((1, s), (2, -s), (4, c), (8, -c)) if n > 1e-6)


film = {}  # view or step -> its glyphs
if FILM:
    for k in range(FRAMES):
        masks = sorted({toward(k) & b for b in range(16)})  # 0 is the top
        film[k] = [F(x, f, b, k) for x in I for f in range(NF) for b in masks]
    for n in range(T):
        film[FRAMES + n] = [Z(x, f, n) for x in I for f in range(NF)]
    marks += [g for v in film.values() for g in v]
    marks += [Y(x, s, n) for x in I for s in (1, 6) for n in range(T)]
    faces = [f"{f}.{k}" for f in faces for k in range(FRAMES)] + ["lid"]
    faces += ["l" + v[c] for v in (base, narrow, tiny) for c in letters] + ["far"]
order = [".notdef"] + g_bases + ["pad"] + marks + faces
print("glyphs", len(order), "row patterns", len(Pats["w"]), len(Pats["y"]))
assert len(order) < 65536
open(f"build/{NAME}.glyphs.txt", "w").write("\n".join(order))
L = Layout(order)
r = L.rsub

# ------------------------------------------------------------------ 1. read the words
# HarfBuzz allows a font so much work per character, so the page adds thousands of padding characters. Fold them up
# first: every later rule would pay for walking past each one. Chrome 160 counts that work more strictly than others.
# Only U+2008 folds. iPhones paint no further than the line of text reaches, so they need wide padding: U+2007.
for _ in range(2):
    L.add(4, [L.liga({("pad",) * n: "pad" for n in (64, 32, 16)})])
L.add(1, [L.single({"pad": base[" "]})])
L.add(2, [L.multi({base[c]: [mk[c], base[c]] for c in letters})])
# more than 20 characters do not fit under the object: use narrow letters, tiny ones from 35, and none after the 52nd
wide, thin, small_ = (list(v.values()) for v in (base, narrow, tiny))
ink = [c for c in letters if c != " "]
L.add(
    8,
    [r({base[c]: "cut" for c in ink}, back=[wide] * 52)]
    + [r({base[c]: v[c] for c in ink}, back=[wide] * n) for v, n in ((tiny, 34), (narrow, 20))],
    flag=8,
)
L.add(8, [r(dict(zip(wide, small_)) | dict(zip(thin, small_)), ahead=[small_])], flag=8)
L.add(8, [r(dict(zip(wide, thin)), ahead=[thin])], flag=8)
low = lambda w: tuple(mk[c] for c in w)
words = {}
for w, i in SUBJECTS.items():
    words[low(w)] = words[low(w + "s")] = f"a{i + 1}"
for w, i in COLORS.items():
    words[low(w)] = f"b{i + 1}"
L.add(1, [L.single({mk[c]: mk[c.lower()] for c in letters if c.isupper()})])
for w in IGNORED:
    words[low(w)] = "skip"
for w, i in SETTINGS.items():
    words[low(w)] = f"s{i + 1}"
# a whole-word test first: letters inside longer words must not match, so words are matched with their edges
alnum = [mk[c] for c in "abcdefghijklmnopqrstuvwxyz0123456789"]
single = {k[0]: v for k, v in words.items() if len(k) == 1}
multi = {k: v for k, v in words.items() if len(k) > 1}


def chain(word, sub):
    """Contextual ligature: apply lookup `sub` at `word` unless a letter or digit touches it."""
    out = []
    for back, ahead in (([alnum], []), ([], [alnum])):
        s = T_.ChainContextSubst()
        s.Format = 3
        s.BacktrackCoverage = [L.cov(c) for c in back]
        s.BacktrackGlyphCount = len(back)
        s.InputCoverage = [L.cov([g]) for g in word]
        s.InputGlyphCount = len(word)
        s.LookAheadCoverage = [L.cov(c) for c in ahead]
        s.LookAheadGlyphCount = len(ahead)
        s.SubstLookupRecord = []
        s.SubstCount = 0
        out.append(s)
    s = T_.ChainContextSubst()
    s.Format = 3
    s.BacktrackCoverage = []
    s.BacktrackGlyphCount = 0
    s.LookAheadCoverage = []
    s.LookAheadGlyphCount = 0
    s.InputCoverage = [L.cov([g]) for g in word]
    s.InputGlyphCount = len(word)
    q = T_.SubstLookupRecord()
    q.SequenceIndex = 0
    q.LookupListIndex = sub
    s.SubstLookupRecord = [q]
    s.SubstCount = 1
    out.append(s)
    return out


helper = []
lig = L.add(4, [L.liga(multi)], skip_bases=True)
helper.append(lig)
one = L.add(1, [L.single(single)], skip_bases=True)
helper.append(one)
L.add(
    6,
    [
        s
        for w in sorted(words, key=lambda w: -len(w))
        for s in chain(w, lig if len(w) > 1 else one)
    ],
    skip_bases=True,
)

def slot(found, h=("N",) * 3):
    """What every word or character turns into: one glyph per thing the prompt can say."""
    return [found.get(t, f"{t}0") for t in "abecs"] + [f"h{j}.{h[j]}" for j in range(3)]


seq = {}
for c in letters:
    if c.isupper():
        continue
    v = char_values(c)
    seq[mk[c]] = slot({}, [v[j] for j in range(3)])
for i in range(1, NS + 1):
    seq[f"a{i}"] = slot({"a": f"a{i}"}, word_values(i - 1))
for i in range(1, NC + 1):
    seq[f"b{i}"] = slot({"b": f"b{i}"})
for i in range(1, 6):
    seq[f"s{i}"] = slot({"s": f"s{i}"})
seq[mk[" "]] = ["dead"]  # spaces carry nothing, so padding stays cheap
seq["skip"] = slot({})
L.add(2, [L.multi(seq)])
As, Bs = [f"a{i}" for i in range(NS + 1)], [f"b{i}" for i in range(NC + 1)]
Es, C2s = [f"e{i}" for i in range(NS + 1)], [f"c{i}" for i in range(NC + 1)]
Ss = [f"s{i}" for i in range(6)]
# every object after the first is a carrier; of several colors in a row the first counts; then see which object it is for
L.add(8, [r(dict(zip(As[1:], Es[1:])), back=[As[1:]])], only=As[1:])
said = As[1:] + Es[1:] + Bs[1:]
L.add(8, [r({b: "b0" for b in Bs[1:]}, back=[Bs[1:]])], only=said)
to_c = dict(zip(Bs[1:], C2s[1:]))
L.add(8, [r(to_c, back=[Es[1:]]), r(to_c, back=[As[1:]], ahead=[Es[1:]])], only=said)
Hs = [[f"h{j}.{v}" for v in list(W) + ["N"]] for j in range(3)]
for st in (As, Bs, Es, C2s, Ss):
    L.add(8, [r({st[0]: g}, ahead=[[g]]) for g in st[1:]], only=st, skip_bases=True)
for j in range(3):
    f = lambda v: f"h{j}.{v}"
    L.add(
        8,
        [
            r(
                {**{f(x): f((x + int(PRNG[j][v])) % U) for x in W}, f("N"): f(v)},
                ahead=[[f(v)]],
            )
            for v in W
        ],
        only=Hs[j],
        skip_bases=True,
    )
for st in [As, Bs, Es, C2s, Ss] + Hs:
    L.add(8, [r({g: "dead" for g in st}, back=[st])], only=st, skip_bases=True)
L.add(1, [L.single({f"h{j}.N": f"h{j}.0" for j in range(3)})])

# ------------------------------------------------------------------ 2. lay out the tape and make noise
L.add(2, [L.multi({a: ["X", a] for a in As[1:]})])
tape = ["lead"]  # never deleted: Apple's engine keeps a stub when the first glyph of a run is
for h in range(15):
    for z in A:
        inner = z in I
        if inner:
            tape += [Row(h, z), "k0_", "k0_"]
        for x in A:
            tape += (
                [f"I{x}", nx(x, CONST[h * 256 + z * 16 + x])]
                if inner and x in I
                else [S(x, 0, 0)]
            )
        if inner:
            tape += ["k0_"] + (["g0_"] if h == 0 else []) + ["b0"]
    tape += [f"E{h}", "j0_", "c0"]
L.add(2, [L.multi({"X": tape})])
NX = [nx(x, u) for x in I for u in W]
for j in range(3):
    L.add(
        8,
        [
            r(
                {nx(x, u): nx(x, (u + int(PRNG[j][v])) % U) for x in I for u in W},
                ahead=[[nx(x, v) for x in I] + [f"h{j}.{v}"]],
            )
            for v in W
        ],
        only=NX + Hs[j],
    )

# ------------------------------------------------------------------ 3. subject + style -> what each block probably is
e1 = Es[1:]
on = lambda n: [f"e{k + 1}" for k in range(NS) if DECK[k] == n]
L.add(
    8,
    [
        r(
            {f"a{k + 1}": C3(k * 16 + v, n) for k in range(NS)},
            ahead=[Bs, on(n), C2s, Ss, Hs[0], Hs[1], [f"h2.{v}", f"h2.{v + 16}"]],
        )
        for n in decks
        for v in range(16)
    ]
    + [
        r(
            {f"a{k + 1}": C(k * 32 + v) for k in range(NS)},
            ahead=[Bs, ["e0"], C2s, Ss, Hs[0], Hs[1], [f"h2.{v}"]],
        )
        for v in W
    ],
)
of = lambda ks: [g for g, (c, *_) in owner.items() if g[0] != "j" and (c // 32 if c < CARRY else (c - RIDE) // 16) in ks]
having = lambda table, n: [k for k in range(NS) if table[k] == n]
L.add(8, [r({"b0": f"b{n + 1}"}, back=[of(having(NATURAL, n))]) for n in sorted(set(NATURAL))])
# a carrier takes its other color when its natural one would match the rider
L.add(
    8,
    [
        r({"c0": f"c{OTHER[k] + 1}"}, back=[[f"e{k + 1}"], [f"b{NATURAL[k] + 1}"]])
        for k in range(NS)
    ]
    + [r({"c0": f"c{n + 1}"}, back=[[f"e{k + 1}" for k in having(NATURAL, n)]]) for n in sorted(set(NATURAL))],
)
Bc = [f"B{c}" for c in range(NS * 16)]
L.add(
    8,
    [
        r({f"e{k + 1}": Bc[k * 16 + v] for k in range(NS)}, ahead=[C2s, Ss, Hs[0], [f"h1.{v}", f"h1.{v + 16}"]])
        for v in range(16)
    ],
)
# send the carrier and its color to the end of every layer, keep them only where the rider's feet are
L.add(8, [r({"j0_": g}, ahead=[[g]]) for g in Bc], only=["j0_"] + Bc)
L.add(8, [r({"c0": g}, ahead=[[g]]) for g in C2s[1:]], only=C2s)
L.add(8, [r({Bc[c]: C2(c) for c in range(NS * 16) if DECK[c // 16] == n}, back=[[f"E{n - 1}"]]) for n in decks])
L.add(8, [r(dict(zip(C2s[1:], Bs[1:])), back=[[C2(c) for c in range(NS * 16)]])])
# every row then takes the nearest pattern and color above it
L.add(8, [r({"k0_": g}, ahead=[[g]]) for g in Codes], only=["k0_"] + Codes)
L.add(8, [r({"b0": b}, ahead=[[b]]) for b in Bs[1:]], only=Bs)
Gs = [f"g{n}" for n in range(5)]
L.add(8, [r({"g0_": g}, ahead=[[g, Ss[n + 1]]]) for n, g in enumerate(Gs)], only=["g0_"] + Gs + Ss[1:])
stands = lambda n: [g for g, (c, *_) in owner.items() if c < RIDE and (c // 32 if c < CARRY else (c - CARRY) // 16) in having(GROUND_OF, n)]
L.add(8, [r({"g0_": g}, back=[stands(n)]) for n, g in enumerate(Gs)])
for side, before in (("y", [Codes]), ("w", [])):
    L.add(
        8,
        [
            r({g: rowpat[side, g, h, z] for g in Codes if (side, g, h, z) in rowpat}, back=before + [[Row(h, z)]])
            for h in range(15)
            for z in I
        ],
    )
for side, x0 in (("y", 8), ("w", 1)):  # right half first: it still has to count the cells on its left
    arr = np.stack([np.frombuffer(b, np.uint8) for b in halves[side]])
    L.add(
        8,
        [
            r(
                {nx(x, u): pn(p, u) for u in W},
                back=[[nx(y, u) for u in W] for y in range(x - 1, 0, -1)]
                + [[Pats[side][i] for i in np.flatnonzero(arr[:, x - x0] == p)]],
            )
            for x in range(x0, x0 + 7)
            for p in range(2, P)
            if (arr[:, x - x0] == p).any()
        ],
        only=Pats[side] + NX,
    )
noise_is = lambda us: (
    [nx(x, u) for x in I for u in us] + [pn(p, u) for p in range(2, P) for u in us]
)
L.add(
    8,
    [
        r(
            {f"I{x}": S(x, s, 0) for x in I},
            ahead=[noise_is(np.flatnonzero(FIRST == s))],
        )
        for s in range(K)
        if (FIRST == s).any()
    ],
)

# ------------------------------------------------------------------ 4. eight denoising steps
SS = [S(x, s, a) for x in A for s in range(K) for a in range(7)]
full = [S(x, s, a) for x in A for s in range(1, K) for a in range(7)]
inc = lambda xs, n: {
    S(x, s, a): S(x, s, a + n) for x in xs for s in range(K) for a in range(7 - n)
}
groups = [[x for x in I if (x - 1) // 3 == k] for k in range(5)]


def count(xs, near, only):
    """Add the filled neighbors found on both sides at one distance."""
    return L.add(
        8,
        [
            r(inc(xs, 2), back=near, ahead=near),
            r(inc(xs, 1), back=near),
            r(inc(xs, 1), ahead=near),
        ],
        only=only,
    )


is_p = lambda p: [nx(x, u) for x in I for u in W] if p == 1 else [pn(p, u) for u in W]
steps = []
for t in range(T - 1, -1, -1):
    ids = []
    for d in (1, 16):
        ids.append(count(I, [SS] * (d - 1) + [full], SS))
    for xs in groups:
        col = [S(x, s, a) for x in xs for s in range(K) for a in range(7)]
        ids.append(
            count(xs, [col] * (16 * len(xs) - 1) + [[g for g in col if ".0." not in g]], col)
        )
    if FILM:  # keep a picture of this step (not blocks with six neighbors); later rules skip it
        n = T - 1 - t
        pic = lambda x, s: Z(x, F_FIXED[s], n) if s in F_FIXED else Y(x, s, n)
        seen = [S(x, s, a) for x in I for s in range(1, K) for a in range(6)]
        split = lambda g: [int(v) for v in g[1:].split(".")]
        L.add(2, [L.multi({g: [pic(*split(g)[:2]), g] for g in seen})])
    ids.append(
        L.add(
            8,
            [
                r(
                    {
                        S(x, s, a): Dg(x, int(DIST[t, p, s, a]))
                        for x in I
                        for s in range(K)
                        for a in range(7)
                    },
                    ahead=[is_p(p)],
                )
                for p in range(1, P)
            ],
        )
    )
    ids.append(
        L.add(
            8,
            [
                r(
                    {
                        Dg(x, d): S(x, int(PICK[t, d, u]), 0)
                        for x in I
                        for d in range(D)
                    },
                    ahead=[noise_is([u])],
                )
                for u in W
            ]
            + [
                r(
                    {S(x, 0, a): S(x, 0, 0) for x in I for a in range(1, 7)}
                )
            ],
        )
    )
    steps.append(ids)

# ------------------------------------------------------------------ 5. hide covered faces, color, draw
L.add(1, [L.single({S(x, s, 0): M(x, s, 0) for x in I for s in range(1, K)})])
Ms = [M(x, s, b) for x in I for s in range(1, K) for b in range(16)]
E0 = [S(x, 0, 0) for x in A]
line = Ms + E0
for bit, d, side in (
    (1, 1, "ahead"),
    (2, 1, "back"),
    (4, 16, "ahead"),
    (8, 16, "back"),
):
    L.add(
        8,
        [
            r(
                {
                    M(x, s, b): M(x, s, b | bit)
                    for x in I
                    for s in range(1, K)
                    for b in range(16)
                    if not b & bit
                },
                **{side: [line] * (d - 1) + [Ms]},
            )
        ],
        only=line,
    )
L.add(
    1,
    [
        L.single(
            {
                M(x, s, b): V(x, f, b)
                for x in I
                for s, f in F_FIXED.items()
                for b in range(16)
            }
        )
    ],
)
for s, slots, f0 in ((1, Bs[1:], 0), (6, [f"g{i}" for i in range(5)], NF - 5)):
    todo = [M(x, s, b) for x in I for b in range(16)]
    done = [[V(x, f0 + i, b) for x in I for b in range(16)] for i in range(len(slots))]
    L.add(
        8,
        [r(dict(zip(todo, done[i])), ahead=[[q] + done[i]]) for i, q in enumerate(slots)],
        only=todo + slots + [g for d in done for g in d] + (["b0"] + Bs[1:] if s == 6 else []),
    )
# ground-colored noise above the ground layer, seen only in the early steps
L.add(1, [L.single({M(x, 6, b): V(x, NF - 5, b) for x in I for b in range(16)})])
L.add(
    2,
    [
        L.multi(
            {
                f"E{h}": [g for z in I for g in [Top(h, z)] + [f"o{x}" for x in I]]
                for h in range(15)
            }
        )
    ],
)
for xs in groups:
    n = len(xs)
    solid = [V(x, f, b) for x in xs for f in range(NF) for b in range(16)]
    ts = [g for x in xs for g in [f"o{x}", f"O{x}"] + [Tc(x, f) for f in range(NF)]]
    col = solid + [S(x, 0, 0) for x in xs] + ts
    far = [col] * (15 * n - 1) + [solid]
    covered = [r({f"o{x}": f"o{x}" for x in xs}, ahead=far)] if FILM else []  # a block sits on it
    L.add(8, covered + [r({f"o{x}": f"O{x}" for x in xs}, back=far)], only=col)
    L.add(
        8,
        [
            r(
                {f"O{x}": Tc(x, f) for x in xs},
                back=[col] * (15 * n - 1) + [[V(x, f, b) for x in xs for b in range(16)]],
            )
            for f in range(NF)
        ],
        only=col,
    )

if FILM:
    views = {}
    for x in I:
        for f in range(NF):
            views[Tc(x, f)] = [F(x, f, 0, k) for k in range(FRAMES)]
            for b in range(16):
                out = [F(x, f, toward(k) & ~b, k) for k in range(FRAMES) if toward(k) & ~b]
                if out:
                    views[V(x, f, b)] = out
    L.add(2, [L.multi(views)])
    for s, slots, f0 in ((1, Bs[1:], 0), (6, [f"g{i}" for i in range(5)], NF - 5)):
        todo = [Y(x, s, n) for x in I for n in range(T)]
        done = [[Z(x, f0 + i, n) for x in I for n in range(T)] for i in range(len(slots))]
        L.add(
            8,
            [r(dict(zip(todo, done[i])), ahead=[[q] + done[i]]) for i, q in enumerate(slots)],
            only=todo + slots + [g for d in done for g in d] + (["b0"] + Bs[1:] if s == 6 else []),
        )
    L.add(1, [L.single({Y(x, 6, n): Z(x, NF - 5, n) for x in I for n in range(T)})])
    # Chrome draws at most 32,768 glyphs per run, so delete the scratch glyphs
    done = E0 + NX + [pn(p, u) for p in range(2, P) for u in W] + [f"o{x}" for x in I] + ["dead"]
    done += [V(x, f, 15) for x in I for f in range(NF)]
    L.add(2, [L.multi({g: [] for g in done})])

stepids = [i for s in steps for i in s]
always = [i for i in range(len(L.lookups)) if i not in helper]
variations = [
    (
        (1, (n - 0.5 - T) / T, (n + 0.5 - T) / T),
        [i for i in always if i not in {j for s in steps[n:] for j in s}],
    )
    for n in range(T)
]
print("lookups", len(L.lookups), round(time.time() - t0, 1))

# ------------------------------------------------------------------ geometry (linear in cos/sin, so it interpolates cleanly)
EM, u, q, cx, cy, NY = 2048, 76, 0.70711, 1024, 742, 24
ang = [np.radians(YAW0 + 360 * i / NY) for i in range(NY + 1)]
support = [
    {"TURN": ((i - 1) / NY, i / NY, min((i + 1) / NY, 1))} for i in range(1, NY + 1)
]
items, index = [], {}


def anchor(fn):
    pts = [tuple(int(round(v)) for v in fn(np.cos(a), np.sin(a))) for a in ang]
    if tuple(pts) not in index:
        an = T_.Anchor()
        an.Format = 3
        an.XCoordinate, an.YCoordinate = pts[0]
        for j, dev in enumerate(("XDeviceTable", "YDeviceTable")):
            items.append([p[j] - pts[0][j] for p in pts[1:]])
            setattr(an, dev, VB.buildVarDevTable(len(items) - 1))
        index[tuple(pts)] = an
    return index[tuple(pts)]


def fixed(fn, k):
    """Anchor for one frame of the sheet."""
    n = k if k < FRAMES else 0
    a = np.radians(YAW0 + 360 * n / FRAMES)
    an = T_.Anchor()
    an.Format = 1
    an.XCoordinate, an.YCoordinate = (int(round(v)) for v in fn(np.cos(a), np.sin(a)))
    return an


def attach(drawn, place):
    """Mark-to-base table: every block is placed at column x of its row."""
    mb = T_.MarkBasePos()
    mb.Format = 1
    mb.ClassCount = 1
    mb.MarkCoverage = G.cov(drawn)
    mb.MarkArray = T_.MarkArray()
    mb.MarkArray.MarkRecord = []
    mx = {x: place(lambda c, s: (-u * (x - 8) * c, u * q * (x - 8) * s)) for x in I}
    for g in mb.MarkCoverage.glyphs:
        rec = T_.MarkRecord()
        rec.Class = 0
        rec.MarkAnchor = mx[int(g[1:].split(".")[0])]
        mb.MarkArray.MarkRecord.append(rec)
    mb.MarkArray.MarkCount = len(mb.MarkArray.MarkRecord)
    mb.BaseCoverage = G.cov([g(h, z) for g in (Row, Top) for h in range(15) for z in I])
    mb.BaseArray = T_.BaseArray()
    mb.BaseArray.BaseRecord = []
    for g in mb.BaseCoverage.glyphs:
        h, z = (int(v) for v in g[1:].split("."))
        h += g[0] == "Q"
        rec = T_.BaseRecord()
        rec.BaseAnchor = [
            place(lambda c, s: (cx - u * (z - 8) * s, cy + u * q * (h - (z - 8) * c)), True)
        ]
        mb.BaseArray.BaseRecord.append(rec)
    mb.BaseArray.BaseCount = len(mb.BaseArray.BaseRecord)
    return mb


G = Layout(order)
G.sets, G._setix = L.sets, L._setix
if FILM:
    subs = []
    for k, drawn in film.items():
        dx, dy = frame_at(k)

        def place(fn, is_base=False, k=k, dx=dx, dy=dy):
            move = lambda c, s: (fn(c, s)[0] + dx * is_base, fn(c, s)[1] + dy * is_base)
            return fixed(move, k)

        subs.append(attach(drawn, place))
    G.add(4, subs, ext=9)
else:
    drawn = [V(x, f, b) for x in I for f in range(NF) for b in range(16)]
    drawn += [Tc(x, f) for x in I for f in range(NF)]
    G.add(4, [attach(drawn, lambda fn, is_base=False: anchor(fn))], ext=9)
store = None if FILM else VB.buildVarStore(
    VB.buildVarRegionList(support, ["TURN", "PLAY"]),
    [VB.buildVarData(list(range(NY)), items, optimize=False)],
)

e = 0.06


def face(name, a):
    c, s = np.cos(a), np.sin(a)
    pr = lambda dx, dz, dh: (u * (dx * c - dz * s), u * q * (dh - dx * s - dz * c))
    if name == "top":
        return [pr(-e, -e, 0), pr(1 + e, -e, 0), pr(1 + e, 1 + e, 0), pr(-e, 1 + e, 0)]
    if name[0] == "x":
        X, n = (1, s) if name[1] == "p" else (0, -s)
        ends = [(X, -e), (X, 1 + e)]
    else:
        Z, n = (1, c) if name[1] == "p" else (0, -c)
        ends = [(-e, Z), (1 + e, Z)]
    if n < 1e-6:
        ends = [ends[0], ends[0]]  # facing away: zero width
    a0, a1 = ends
    return [pr(*a0, -e), pr(*a1, -e), pr(*a1, 1), pr(*a0, 1)]


fb = FontBuilder(EM, isTTF=True)
fb.setupGlyphOrder(order)
fb.setupCharacterMap({ord(c): base[c] for c in letters} | {0xA0: base[" "], 0x2007: base[" "], 0x2008: "pad"})
glyf, adv, blank = {}, {}, TTGlyphPen(None).glyph()
for g in order:
    glyf[g], adv[g] = blank, 0
from fontTools.pens.recordingPen import DecomposingRecordingPen

for file, size, names in (("DejaVuSansMono", 165, base), ("DejaVuSansCondensed", 122, narrow), ("DejaVuSansCondensed", 80, tiny)):
    src = TTFont(f"/usr/share/fonts/truetype/dejavu/{file}.ttf")
    gs, cmap, sc = src.getGlyphSet(), src.getBestCmap(), size / src["head"].unitsPerEm
    for c, name in names.items():
        rp = DecomposingRecordingPen(gs)
        gs[cmap[ord(c)]].draw(rp)
        pen = TTGlyphPen(None)
        rp.replay(TransformPen(pen, (sc, 0, 0, sc, 0, 0)))
        glyf[name] = pen.glyph()
        if FILM and c != " ":  # repeat the caption in every frame; "far" makes browsers repaint the whole sheet
            glyf["l" + name] = glyf[name]
            pen = TTGlyphPen(set(order))
            for k in range(FRAMES + T):
                pen.addComponent("l" + name, (1, 0, 0, 1, *frame_at(k)))
            pen.addComponent("far", (1, 0, 0, 1, 0, 0))
            glyf[name] = pen.glyph()
        adv[name] = round(gs[cmap[ord(c)]].width * sc)


def outline(*shapes):
    pen = TTGlyphPen(None)
    for pts in shapes:
        pen.moveTo(pts[0])
        [pen.lineTo(p) for p in pts[1:]]
        pen.closePath()
    return pen.glyph(dropImpliedOnCurves=False)


rounded = lambda pts: [tuple(int(round(v)) for v in p) for p in pts]
var = {}
if FILM:
    for k in range(FRAMES):
        for f in ("top", "xp", "xm", "zp", "zm"):
            glyf[f"{f}.{k}"] = outline(rounded(face(f, ang[k])))
    # no overhang toward the camera, or a pale line shows on the block's sides
    c, s = np.cos(ang[0]), np.sin(ang[0])
    lid = [(-e, -e), (1, -e), (1, 1), (-e, 1)]
    glyf["lid"] = outline(rounded([(u * (x * c - z * s), u * q * (1 - x * s - z * c)) for x, z in lid]))
    x, y = COLS * CELL_W - 2, frame_at(FRAMES + T - 1)[1]
    glyf["far"] = outline([(0, 1900), (1, 1900), (1, 1901)], [(x, y), (x + 1, y), (x + 1, y + 1)])
else:
    for f in faces:
        pts = [rounded(face(f, a)) for a in ang]
        glyf[f] = outline(pts[0])
        assert len(glyf[f].coordinates) == 4, f
        var[f] = [
            TupleVariation(
                support[i - 1],
                [(a[0] - b[0], a[1] - b[1]) for a, b in zip(pts[i], pts[0])] + [(0, 0)] * 4,
            )
            for i in range(1, NY + 1)
        ]
fb.setupGlyf(glyf)
# side bearing must equal the outline's left edge, or renderers shift the outline
fb.setupHorizontalMetrics({g: (adv[g], getattr(glyf[g], "xMin", 0) or 0) for g in order})
fb.setupHorizontalHeader(ascent=2060, descent=-60)
fb.setupNameTable(
    {
        "copyright": "Kiln: Copyright (c) 2026 Jaret Arnold, MIT License. Caption letters: DejaVu fonts, "
        "Copyright (c) 2003 by Bitstream, Inc. All Rights Reserved. Bitstream Vera is a trademark of Bitstream, Inc.",
        "familyName": NAME,
        "styleName": "Regular",
        "licenseDescription": open("LICENSE-DejaVu.txt").read(),
        "licenseInfoURL": "https://github.com/musharna/kiln-ttf",
    }
)
fb.setupOS2(sTypoAscender=2060, sTypoDescender=-60, usWinAscent=2060, usWinDescent=60)
fb.setupPost(keepGlyphNames=False)
if not FILM:
    fb.setupFvar([("TURN", 0, 0, 360, "Turn"), ("PLAY", 0, T, T, "Step")], [])
    fb.font["gvar"] = gv = newTable("gvar")
    gv.version = 1
    gv.reserved = 0
    gv.variations = {g: var.get(g, []) for g in order}
hexv = lambda h: tuple(int(h[i : i + 2], 16) for i in (1, 3, 5))
fb.setupCPAL(
    [
        [
            tuple(min(1, v / 255 * s) for v in hexv(h)) + (1.0,)
            for h in FILL
            for s in SHADE
        ]
    ]
)
layers = {}
if FILM:
    for k in range(FRAMES):
        for g in film[k]:
            x, f, b, _ = (int(v) for v in g[1:].split("."))
            sides = [(f"{n}.{k}", f * 5 + 1 + i) for i, (bit, n) in enumerate(SIDES) if b & bit]
            layers[g] = sides or [(f"top.{k}", f * 5)]
    for n in range(T):
        for g in film[FRAMES + n]:
            f = int(g.split(".")[1])
            layers[g] = [("xp.0", f * 5 + 1), ("zp.0", f * 5 + 3), ("lid", f * 5)]
else:
    for x in I:
        for f in range(NF):
            layers[Tc(x, f)] = [("top", f * 5)]
            for b in range(16):
                l = [
                    (faces[1 + i], f * 5 + 1 + i)
                    for i, bit in enumerate((1, 2, 4, 8))
                    if not b & bit
                ]
                if l:
                    layers[V(x, f, b)] = l
fb.setupCOLR(layers, version=0)
fb.font["GSUB"] = table("GSUB", L, "rlig", always, None if FILM else variations)
fb.font["GPOS"] = table("GPOS", G, "mark", [0])
fb.font["GDEF"] = gdef(L, g_bases + ["pad"], marks, store)
fb.font.cfg["fontTools.otlLib.optimize.gpos:COMPRESSION_LEVEL"] = 0
print("tables", round(time.time() - t0, 1))
fb.save(f"build/{NAME}.ttf")
print("saved", round(time.time() - t0, 1))
f = TTFont(f"build/{NAME}.ttf")
f.flavor = "woff2"
f.save(f"build/{NAME}.woff2")
import os

print(
    {p: os.path.getsize(p) for p in (f"build/{NAME}.ttf", f"build/{NAME}.woff2")},
    "tape",
    len(tape),
    round(time.time() - t0, 1),
)
