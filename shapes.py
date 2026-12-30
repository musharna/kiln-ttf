"""Procedural 16x16x16 training objects. Arrays are [h, z, x]; the front faces +z."""
import numpy as np

N = 16
EMPTY, PRIMARY, CREAM, BROWN, GREEN, DARK, GROUND, YELLOW = range(8)
H, Z, X = np.meshgrid(np.arange(N), np.arange(N) - 7.5, np.arange(N) - 7.5, indexing="ij")
R = np.hypot(X, Z)


def ball(cx, cz, ch, rx, rz=None, rh=None):
    rz, rh = rz or rx, rh or rx
    return ((X - cx) / rx) ** 2 + ((Z - cz) / rz) ** 2 + ((H - ch) / rh) ** 2 <= 1


def box(x0, x1, z0, z1, h0, h1):
    return (X >= x0) & (X <= x1) & (Z >= z0) & (Z <= z1) & (H >= h0) & (H <= h1)


def ground(r, v):
    a = np.arctan2(Z, X)
    edge = r.uniform(6.0, 6.9) + r.uniform(0, 0.5) * np.sin(a * r.integers(2, 5) + r.uniform(0, 6))
    v[(H == 0) & (R <= edge)] = GROUND


def mushroom(r, v):
    stem, sr, cr, ch = r.integers(6, 9), r.uniform(1.6, 2.5), r.uniform(4.2, 5.6), r.uniform(3, 4.6)
    v[(R <= sr) & (H >= 1) & (H <= stem + 1)] = CREAM
    cap = (H >= stem + 1) & ((R / cr) ** 2 + ((H - stem - 1) / ch) ** 2 <= 1)
    v[cap] = PRIMARY
    o = r.uniform(0, 6.3)
    for i in range(5):
        a = o + i * 1.257
        px, pz = 0.72 * cr * np.cos(a), 0.72 * cr * np.sin(a)
        v[cap & (np.hypot(X - px, Z - pz) <= 1.1)] = CREAM
    v[cap & (R <= 1.2)] = CREAM


def tree(r, v):
    t = r.integers(3, 6)
    v[(R <= r.uniform(0.8, 1.6)) & (H >= 1) & (H <= t + 2)] = BROWN
    if r.random() < 0.5:
        w, top = r.uniform(4.5, 6.3), r.integers(12, 15)
        k = (H - t) / (top - t)
        v[(H >= t) & (H <= top) & (R <= w * (1 - k) + 0.8 - 1.0 * ((H - t) % 3 == 2))] = PRIMARY
    else:
        w = r.uniform(3.4, 4.6)
        v[ball(0, 0, t + w + 0.5, w + 1, w + 1, w)] = PRIMARY
        for _ in range(3):
            a = r.uniform(0, 6.3)
            v[ball(2.6 * np.cos(a), 2.6 * np.sin(a), t + w + r.uniform(-1, 1.5), 2.8)] = PRIMARY
    v[H > 14] = EMPTY


def cactus(r, v):
    top, w = r.integers(9, 14), r.uniform(1.5, 2.3)
    v[(R <= w) & (H >= 1) & (H <= top)] = PRIMARY
    for s in (-1, 1):
        if r.random() < 0.88:
            h, e, up = r.integers(3, 7), r.uniform(4, 5.6), r.integers(2, 6)
            v[(np.abs(Z) <= 1) & (X * s >= 0) & (X * s <= e) & (np.abs(H - h) <= 0.6)] = PRIMARY
            v[(np.abs(Z) <= 1) & (np.abs(X * s - e) <= 1) & (H >= h) & (H <= h + up)] = PRIMARY
    if r.random() < 0.6:
        v[(R <= 1.3) & (H == top + 1)] = YELLOW


def flower(r, v):
    t, n, pr = r.integers(6, 9), r.integers(5, 8), r.uniform(1.7, 2.3)
    v[(R <= 0.8) & (H >= 1) & (H <= t)] = GREEN
    for s in (-1, 1):
        h = r.integers(2, 5)
        v[(np.abs(Z) <= 1) & (X * s > 0) & (X * s <= 3.6) & (np.abs(H - h - X * s / 3) <= 0.6)] = GREEN
    o = r.uniform(0, 6.3)
    for i in range(n):
        a = o + 6.283 * i / n
        v[ball(3.3 * np.cos(a), 3.3 * np.sin(a), t + 1.6 + r.uniform(0, 0.4), pr, pr, 1.2)] = PRIMARY
    v[(R <= 1.8) & (np.abs(H - t - 2) <= 1)] = YELLOW


def house(r, v):
    w, d, h = r.integers(3, 6) + 0.5, r.integers(3, 5) + 0.5, r.integers(4, 7)
    v[box(-w, w, -d, d, 1, h)] = CREAM
    for k in range(int(d) + 2):
        v[(np.abs(X) <= w + 0.5) & (np.abs(Z) <= d + 1 - k) & (H == h + 1 + k)] = PRIMARY
    v[box(-1, 1, d, d, 1, 3)] = BROWN
    for s in (-1, 1):
        if w > 3.6:
            v[(np.abs(X * s - (w - 1)) < 0.6) & (Z == d) & (H >= 3) & (H <= 4)] = DARK
        v[(X * s == w) & (np.abs(Z) <= 1) & (H >= 3) & (H <= 4)] = DARK
    if r.random() < 0.7:
        s = r.choice([-1, 1])
        v[(np.abs(X * s - 2.5) < 0.6) & (np.abs(Z + 1.5) < 0.6) & (H > h) & (H <= h + int(d) + 3)] = BROWN


def castle(r, v):
    w, h, th = 4.5, r.integers(4, 7), r.integers(7, 10)
    wall = (np.maximum(np.abs(X), np.abs(Z)) <= w) & (np.maximum(np.abs(X), np.abs(Z)) >= w - 1)
    v[wall & (H >= 1) & (H <= h)] = CREAM
    v[wall & (H == h + 1) & ((X + Z) % 2 == 0)] = CREAM
    keep = r.random() < 0.5
    if keep:
        v[box(-1.5, 1.5, -1.5, 1.5, 1, th)] = CREAM
        for k in range(3):
            v[(np.maximum(np.abs(X), np.abs(Z)) <= 2.5 - k) & (H == th + 1 + k)] = PRIMARY
    for sx in (-1, 1):
        for sz in (-1, 1):
            q = np.hypot(X - sx * 4.5, Z - sz * 4.5)
            v[(q <= 1.7) & (H >= 1) & (H <= th - keep)] = CREAM
            for k in range(3):
                v[(q <= 2.2 - 0.8 * k) & (H == th + 1 + k - keep)] = PRIMARY
    v[box(-1, 1, w - 1, w, 1, 3)] = DARK


def rocket(r, v):
    w, top = r.uniform(2.0, 2.6), r.integers(9, 11)
    v[(R <= w) & (H >= 3) & (H <= top)] = CREAM
    for k in range(4):
        v[(R <= w - w * k / 4) & (H == top + 1 + k)] = PRIMARY
    v[(R <= w) & (H == 4)] = PRIMARY
    v[(R <= w - 0.4) & (H >= 1) & (H <= 2)] = YELLOW
    fl, fh = w + r.uniform(1.6, 2.6), r.integers(4, 6)
    for dx, dz in ((1, 0), (0, 1), (-1, 0), (0, -1)):
        u, q = X * dx + Z * dz, np.abs(X * dz) + np.abs(Z * dx)
        v[(q <= 0.6) & (u > w - 0.5) & (u <= fl) & (H >= 1) & (H <= fh - (u - w))] = PRIMARY
    side = (R <= w) & (np.maximum(np.abs(X), np.abs(Z)) > w - 1)
    v[side & (np.minimum(np.abs(X), np.abs(Z)) <= 0.6) & (np.abs(H - top + 1.5) <= 0.6)] = DARK


def car(r, v):
    l, w, h = r.integers(5, 7) + 0.5, r.integers(2, 4) + 0.5, r.integers(4, 6)
    v[box(-l, l, -w, w, 2, h)] = PRIMARY
    a, b = -l + r.integers(1, 4), l - r.integers(2, 5)
    v[box(a, b, -w + 1, w - 1, h + 1, h + 2)] = DARK
    v[box(a, b, -w + 1, w - 1, h + 3, h + 3)] = PRIMARY
    for s in (-1, 1):
        for x in (-l + 2, l - 2):
            v[(np.hypot(X - x, H - 2) <= 1.6) & (Z * s >= w) & (Z * s <= w + 1)] = DARK
        v[(X == l) & (Z * s == w) & (H == h - 1)] = YELLOW


def duck(r, v):
    """Seen from the side: the head points to -x."""
    b, hh = r.uniform(2.8, 3.6), r.uniform(8.6, 10.2)
    v[ball(1, 0, 3.4, b + 1.6, b, 2.7)] = PRIMARY
    v[(X > 3.5) & (X <= 6.6) & (np.abs(Z) <= 1.6) & (np.abs(H - X - 0.5) <= 1)] = PRIMARY
    v[(np.abs(X + 2.5) <= 1.1) & (np.abs(Z) <= 1.1) & (H > 4) & (H < hh)] = PRIMARY
    v[ball(-2.5, 0, hh, 2.1, 2.1, 2.2)] = PRIMARY
    v[(np.abs(Z) <= 1.1) & (X < -4) & (X >= -6.6) & (np.abs(H - hh + 0.4) <= 0.6)] = YELLOW
    front = (np.abs(X + 3) < 0.6) & (np.abs(H - hh - 0.6) <= 0.5)
    for side in (-1, 1):
        z = (Z * side)[front & (v == PRIMARY)].max(initial=0)
        v[front & (Z * side == z)] = DARK


def cat(r, v):
    w, l, leg = r.integers(1, 3) + 0.5, r.uniform(4, 5.5), r.integers(2, 5)
    v[(np.abs(X) <= w) & (Z >= -l) & (Z <= 3) & (H > leg) & (H <= leg + 4)] = PRIMARY
    v[(np.abs(X) <= w + 0.1) & (np.abs(X) >= w - 0.9) & ((np.abs(Z + l - 1) <= 0.8) | (np.abs(Z - 2) <= 0.8)) & (H >= 1) & (H <= leg)] = PRIMARY
    c = leg + 5
    v[(np.abs(X) <= 2.6) & (Z >= 1.5) & (Z <= 5.5) & (H >= c - 1) & (H <= c + 3)] = PRIMARY
    v[(np.abs(np.abs(X) - 2) <= 0.6) & (np.abs(Z - 3) <= 0.6) & (H >= c + 4) & (H <= c + 5)] = PRIMARY
    v[(np.abs(np.abs(X) - 1.5) < 0.2) & (Z == 5.5) & (H == c + 2)] = DARK
    v[(np.abs(X) <= 0.6) & (Z == 5.5) & (H <= c + 1) & (H >= c)] = CREAM
    up = r.integers(3, 6)
    v[(np.abs(X) <= 0.6) & (Z < -l + 0.5) & (Z >= -l - 1) & (H >= leg + 3) & (H <= leg + 3 + up)] = PRIMARY


def boat(r, v):
    l, m = r.uniform(5, 6.6), r.integers(11, 15)
    for h in range(1, 4):
        v[(np.abs(X) / (l - 3 + h) + (Z / (1.4 + 0.7 * h)) ** 2 <= 1) & (H == h)] = BROWN
    v[(np.abs(X) < 0.6) & (np.abs(Z) < 0.6) & (H >= 3) & (H <= m)] = BROWN
    s = r.choice([-1, 1])
    k = (m - H) / (m - 5)
    v[(np.abs(Z) < 0.6) & (H >= 5) & (H <= m) & (X * s > 0.6) & (X * s <= 0.8 + (l - 0.8) * k)] = PRIMARY
    if r.random() < 0.7:
        v[(np.abs(Z) < 0.6) & (H >= 5) & (H <= m - 2) & (X * s < -0.6) & (-X * s <= (l - 1.5) * k)] = CREAM


def snowman(r, v):
    a, b, c = r.uniform(3.4, 4.3), r.uniform(2.6, 3.1), r.uniform(2.2, 2.6)
    h2 = a * 1.6 + b * 0.4
    neck = min(np.round(h2 + b * 0.75), 8)
    v[ball(0, 0, a * 0.85, a)] = CREAM
    v[ball(0, 0, h2, b)] = CREAM
    v[(R <= c) & (H > neck) & (H <= neck + 3)] = CREAM
    v[(R <= c + 0.6) & (H == neck)] = PRIMARY
    v[(X == 1.5) & (Z == np.floor(b) + 0.5) & (H < neck) & (H >= neck - r.integers(2, 4))] = PRIMARY
    front = Z == Z[(R <= c)].max()
    v[(np.abs(X) == 1.5) & (R <= c) & (Z >= 1.5) & (H == neck + 2)] = DARK
    v[front & (np.abs(X) == 0.5) & (H == neck + 1)] = YELLOW
    v[(np.abs(X) == 0.5) & (Z > 1) & (Z <= c + 1.2) & (H == neck + 1)] = YELLOW
    v[(R <= c + 0.3) & (H == neck + 4)] = DARK
    v[(R <= 1.6) & (H > neck + 4) & (H <= neck + 4 + r.integers(1, 3))] = DARK


SUBJECTS = [mushroom, tree, cactus, flower, house, castle, rocket, car, duck, cat, boat, snowman]
NAMES = [f.__name__ for f in SUBJECTS]


def make(k, seed):
    r = np.random.default_rng([k, seed])
    v = np.zeros((N, N, N), np.uint8)
    SUBJECTS[k](r, v)
    g = np.zeros_like(v)
    ground(r, g)
    v[0] = g[0]
    v[15] = 0
    v[:, [0, 15]] = 0
    v[:, :, [0, 15]] = 0
    return v
