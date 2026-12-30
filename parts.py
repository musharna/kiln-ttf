"""Training shapes for combinations ("cat on a boat"): carriers with a flat top, and half-size riders.

A carrier fills layers 1 to DECK-1. A rider is drawn from layer 0 and later lifted to the carrier's DECK."""

import numpy as np

from sampler import DECK
from shapes import BROWN, CREAM, DARK, EMPTY, GREEN, N, PRIMARY, YELLOW, H, R, X, Z, ball, box, ground



def spots(r, v, cap, radius, size):
    o = r.uniform(0, 6.3)
    for i in range(5):
        a = o + i * 1.257
        v[cap & (np.hypot(X - radius * np.cos(a), Z - radius * np.sin(a)) <= size)] = CREAM


# ---------------------------------------------------------------- carriers
def mushroom(r, v):
    w = r.uniform(4.2, 5.2)
    v[(R <= r.uniform(2.2, 3)) & (H >= 1) & (H <= 4)] = CREAM
    cap = np.zeros_like(H, bool)
    for h, k in zip(range(5, 8), (1, 0.94, 0.75)):
        cap |= (H == h) & (R <= w * k)
    v[cap] = PRIMARY
    spots(r, v, cap, w * 0.8, 1.2)


def tree(r, v):
    v[(R <= r.uniform(1.6, 2.3)) & (H >= 1) & (H <= 4)] = BROWN
    w = r.uniform(3.9, 4.8)
    for h, k in zip(range(4, 8), (0.8, 1, 0.95, 0.75)):
        v[(H == h) & (R <= w * k)] = PRIMARY


def cactus(r, v):
    w = r.uniform(2, 2.6)
    v[(R <= w) & (H >= 1) & (H <= 7)] = PRIMARY
    for s in (-1, 1):
        h, e = r.integers(3, 5), r.uniform(4.4, 5.5)
        v[(np.abs(Z) <= 1) & (X * s >= 0) & (X * s <= e) & (H == h)] = PRIMARY
        v[(np.abs(Z) <= 1) & (np.abs(X * s - e) <= 1) & (H >= h) & (H <= h + r.integers(1, 4))] = PRIMARY


def flower(r, v):
    v[(R <= 0.8) & (H >= 1) & (H <= 5)] = GREEN
    for s in (-1, 1):
        v[(np.abs(Z) <= 1) & (X * s > 0) & (X * s <= 3.6) & (np.abs(H - 2 - X * s / 3) <= 0.6)] = GREEN
    n, o = r.integers(5, 8), r.uniform(0, 6.3)
    for i in range(n):
        a = o + 6.283 * i / n
        v[(np.hypot(X - 3.6 * np.cos(a), Z - 3.6 * np.sin(a)) <= r.uniform(1.8, 2.2)) & (H >= 5) & (H <= 6)] = PRIMARY
    v[(R <= 2.2) & (H >= 5) & (H <= 6)] = YELLOW


def house(r, v):
    w, d = r.integers(4, 6) + 0.5, r.integers(3, 5) + 0.5
    v[box(-w, w, -d, d, 1, 4)] = CREAM
    for k in range(3):
        v[(np.abs(X) <= w + 0.5) & (np.abs(Z) <= d + 1 - k) & (H == 5 + k)] = PRIMARY
    v[box(-1, 1, d, d, 1, 3)] = BROWN
    for s in (-1, 1):
        v[(np.abs(X * s - (w - 1)) < 0.6) & (Z == d) & (H >= 2) & (H <= 3)] = DARK
        v[(X * s == w) & (np.abs(Z) <= 1) & (H >= 2) & (H <= 3)] = DARK


def castle(r, v):
    w, q = r.integers(4, 6) + 0.5, np.maximum(np.abs(X), np.abs(Z))
    v[(q <= w) & (q >= w - 1) & (H >= 1) & (H <= 4)] = CREAM
    v[(q <= w) & (q >= w - 1) & (H == 5) & ((X + Z) % 2 == 0)] = CREAM
    v[(q <= 2.5) & (H >= 1) & (H <= 5)] = CREAM
    v[(q <= 2.5) & (H == 6)] = PRIMARY
    for sx in (-1, 1):
        for sz in (-1, 1):
            t = np.hypot(X - sx * w, Z - sz * w)
            v[(t <= 1.5) & (H >= 1) & (H <= 5)] = CREAM
            v[(t <= 1.5) & (H >= 5) & (H <= 6)] = PRIMARY
    v[box(-1, 1, w - 1, w, 1, 3)] = DARK


def rocket(r, v):
    w = r.uniform(2.3, 3.1)
    v[(R <= w - 0.6) & (H == 1)] = YELLOW
    v[(R <= w) & (H >= 2) & (H <= 6)] = CREAM
    v[(R <= w) & ((H >= 6) | (H == 2))] = PRIMARY
    fl = w + r.uniform(1.6, 2.6)
    for dx, dz in ((1, 0), (0, 1), (-1, 0), (0, -1)):
        u, q = X * dx + Z * dz, np.abs(X * dz) + np.abs(Z * dx)
        v[(q <= 0.6) & (u > w - 0.5) & (u <= fl) & (H >= 1) & (H <= 5 - (u - w))] = PRIMARY
    side = (R <= w) & (np.maximum(np.abs(X), np.abs(Z)) > w - 1)
    v[side & (np.minimum(np.abs(X), np.abs(Z)) <= 0.6) & (H >= 4) & (H <= 5)] = DARK


def car(r, v):
    l, w = r.integers(5, 7) + 0.5, r.integers(2, 4) + 0.5
    v[box(-l, l, -w, w, 1, 3)] = PRIMARY
    a, b = -l + r.integers(1, 3), l - r.integers(2, 4)
    v[box(a, b, -w + 1, w - 1, 4, 4)] = DARK
    v[box(a, b, -w + 1, w - 1, 5, 5)] = PRIMARY
    for s in (-1, 1):
        for x in (-l + 2, l - 2):
            v[(np.abs(X - x) <= 1) & (H >= 1) & (H <= 2) & (Z * s >= w) & (Z * s <= w + 1)] = DARK
        v[(X == -l) & (Z * s == w) & (H == 3)] = YELLOW


def duck(r, v):
    w = r.uniform(2.7, 3.5)
    for h, k in zip(range(1, 6), (0.8, 1, 1, 1, 0.8)):
        v[(((X - 0.8) / (w + 1.6)) ** 2 + (Z / w) ** 2 <= k * k) & (H == h)] = PRIMARY
    v[(np.abs(X + 4) <= 1.6) & (np.abs(Z) <= 1.6) & (H >= 2) & (H <= 5)] = PRIMARY
    v[(X < -5.4) & (np.abs(Z) <= 1) & (H >= 2) & (H <= 3)] = YELLOW
    v[(X == -4.5) & (np.abs(Z) == 1.5) & (H == 4)] = DARK
    v[(X >= 4.5) & (X <= 6.5) & (np.abs(Z) <= 1) & (H >= 4) & (H <= 5)] = PRIMARY


def cat(r, v):
    w, l = r.integers(1, 3) + 0.5, r.uniform(4, 5.5)
    v[(np.abs(X) <= w) & (Z >= -l) & (Z <= 2) & (H >= 3) & (H <= 6)] = PRIMARY
    v[(np.abs(X) <= w) & (np.abs(X) >= w - 1) & ((np.abs(Z + l - 1) <= 0.8) | (np.abs(Z - 1) <= 0.8)) & (H >= 1) & (H <= 2)] = PRIMARY
    v[(np.abs(X) <= 2.5) & (Z >= 2) & (Z <= 5.5) & (H >= 2) & (H <= 5)] = PRIMARY
    v[(np.abs(X) <= 2.5) & (np.abs(X) >= 1.5) & (np.abs(Z - 4) <= 0.6) & (H == 6)] = PRIMARY
    v[(np.abs(X) == 1.5) & (Z == 5.5) & (H == 4)] = DARK
    v[(np.abs(X) <= 0.6) & (Z == 5.5) & (H >= 2) & (H <= 3)] = CREAM
    v[(np.abs(X) <= 0.6) & (Z < -l) & (Z >= -l - 1.2) & (H >= 4) & (H <= 6)] = PRIMARY


def boat(r, v):
    l, b = r.uniform(5.6, 6.6), r.uniform(2.6, 3.6)
    hull = lambda k, m: (np.abs(X) / (l * k)) ** 1.7 + (np.abs(Z) / (b * m)) ** 2 <= 1
    for h, k in zip((1, 2, 3), (0.85, 0.95, 1)):
        v[hull(k, k) & (H == h)] = PRIMARY
    v[hull(0.8, 0.66) & (H == 3)] = BROWN  # deck


def snowman(r, v):
    a = r.uniform(3.5, 4.5)
    for h, k in zip(range(1, 5), (0.9, 1, 0.95, 0.75)):
        v[(R <= a * k) & (H == h)] = CREAM
    v[(R <= 2.6) & (H >= 5) & (H <= 7)] = CREAM
    v[(R <= 3.2) & (H == 4)] = PRIMARY
    v[(np.abs(X) == 1.5) & (Z >= 1.5) & (R <= 2.6) & (H == 6)] = DARK
    v[(np.abs(X) == 0.5) & (Z > 1) & (Z <= 3.6) & (H == 5)] = YELLOW


CARRIERS = [mushroom, tree, cactus, flower, house, castle, rocket, car, duck, cat, boat, snowman]


# ---------------------------------------------------------------- riders, seven layers at most
def r_mushroom(r, v):
    w = r.uniform(2.7, 3.6)
    v[(R <= 1.2) & (H <= 2)] = CREAM
    cap = np.zeros_like(H, bool)
    for h, k in zip((3, 4, 5), (1, 0.9, 0.55)):
        cap |= (H == h) & (R <= w * k)
    v[cap] = PRIMARY
    spots(r, v, cap, w * 0.75, 0.75)


def r_tree(r, v):
    v[(R <= 0.8) & (H <= 1)] = BROWN
    w = r.uniform(2.6, 3.6)
    for h, k in zip(range(2, 7), r.choice([[1, 0.85, 0.65, 0.45, 0.25], [0.75, 1, 1, 0.85, 0.5]])):
        v[(R <= max(w * k, 0.8)) & (H == h)] = PRIMARY


def r_cactus(r, v):
    v[(R <= 1.2) & (H <= 6)] = PRIMARY
    for s in (-1, 1):
        h = r.integers(1, 4)
        v[(np.abs(Z) <= 0.6) & (X * s >= 0) & (X * s <= 2.6) & (H == h)] = PRIMARY
        v[(np.abs(Z) <= 0.6) & (X * s == 2.5) & (H >= h) & (H <= h + r.integers(1, 3))] = PRIMARY
    if r.random() < 0.6:
        v[(R <= 0.8) & (H == 6)] = YELLOW


def r_flower(r, v):
    v[(R <= 0.8) & (H <= 4)] = GREEN
    s = r.choice([-1, 1])
    v[(np.abs(Z) <= 0.6) & (X * s > 0) & (X * s <= 2.6) & (H == 2)] = GREEN
    w = r.uniform(2.6, 3.3)
    v[((np.abs(X) <= 1) | (np.abs(Z) <= 1)) & (R <= w) & (H >= 5) & (H <= 5)] = PRIMARY
    v[((np.abs(X) <= 1) | (np.abs(Z) <= 1)) & (R <= w) & (R > w - 1) & (H == 6)] = PRIMARY
    v[(R <= 0.8) & (H >= 5) & (H <= 6)] = YELLOW


def r_house(r, v):
    w, d = r.integers(2, 4) + 0.5, 2.5
    v[box(-w, w, -d, d, 0, 2)] = CREAM
    for k in range(3):
        v[(np.abs(X) <= w) & (np.abs(Z) <= d + 0.6 - k) & (H == 3 + k)] = PRIMARY
    v[box(-0.5, 0.5, d, d, 0, 1)] = BROWN
    v[(X == r.choice([-1.5, 1.5])) & (Z == r.choice([-1.5, 1.5])) & (H >= 3) & (H <= r.integers(5, 7))] = BROWN
    v[(np.abs(X) == w) & (np.abs(Z) <= 0.6) & (H == 1)] = DARK


def r_castle(r, v):
    q = np.maximum(np.abs(X), np.abs(Z))
    t = r.integers(4, 6)
    v[(q <= 2.5) & (H <= 2)] = CREAM
    v[(q <= 2.5) & (q >= 2) & (H == 3) & ((X + Z) % 2 == 0)] = CREAM
    corner = (np.abs(np.abs(X) - 2.5) <= 0.5 * 2) & (np.abs(np.abs(Z) - 2.5) <= 1) & (np.minimum(np.abs(X), np.abs(Z)) >= 1.5)
    v[corner & (H <= t - 1)] = CREAM
    v[corner & (H == t)] = PRIMARY
    v[(np.abs(X) == 2.5) & (np.abs(Z) == 2.5) & (H == t + 1)] = PRIMARY
    v[(np.abs(X) <= 0.6) & (Z == 2.5) & (H <= 1)] = DARK
    k = r.integers(2, 6)
    v[(R <= 0.8) & (H <= k)] = CREAM
    v[(R <= 0.8) & (H == k + 1)] = PRIMARY


def r_rocket(r, v):
    w = r.choice([1.6, 1.6, 2.2])
    v[(R <= w) & (H >= 1) & (H <= 4)] = CREAM
    v[(R <= w) & (H == 5)] = PRIMARY
    v[(R <= 0.8) & (H == 6)] = PRIMARY
    v[(R <= 0.8) & (H == 0)] = YELLOW
    for dx, dz in ((1, 0), (0, 1), (-1, 0), (0, -1)):
        u, q = X * dx + Z * dz, np.abs(X * dz) + np.abs(Z * dx)
        v[(q <= 0.6) & (u > 1) & (u <= 2.6) & (H <= 1)] = PRIMARY
    v[(np.minimum(np.abs(X), np.abs(Z)) <= 0.6) & (np.maximum(np.abs(X), np.abs(Z)) >= 1.5) & (R <= w) & (H == 3)] = DARK


def r_car(r, v):
    l, w = r.integers(3, 5) + 0.5, 1.5
    v[box(-l, l, -w, w, 1, 2)] = PRIMARY
    a, b = -l + r.integers(1, 3), l - r.integers(1, 3)
    v[box(a, b, -w, w, 3, 3)] = DARK
    v[box(a, b, -w, w, 4, 4)] = PRIMARY
    v[(np.abs(np.abs(X) - l + 1.5) <= 0.6) & (np.abs(Z) >= w) & (np.abs(Z) <= w + 1) & (H <= 1)] = DARK
    v[(X == -l) & (np.abs(Z) == w) & (H == 2)] = YELLOW


def r_duck(r, v):
    w = r.uniform(1.7, 2.4)
    for h, k in zip((0, 1, 2), (0.85, 1, 0.85)):
        v[(((X - 0.6) / (w + 1.2)) ** 2 + (Z / w) ** 2 <= k * k) & (H == h)] = PRIMARY
    v[(X >= 2.5) & (X <= 4) & (np.abs(Z) <= 0.6) & (H >= 2) & (H <= 3)] = PRIMARY
    v[(np.abs(X + 1.5) <= 1) & (np.abs(Z) <= 1.5) & (H >= 3) & (H <= 5)] = PRIMARY
    v[(np.abs(X + 1.5) <= 0.6) & (np.abs(Z) <= 0.6) & (H == 6)] = PRIMARY
    v[(X < -2.5) & (X >= -4.6) & (np.abs(Z) <= 0.6) & (H == 4)] = YELLOW
    v[(X == -1.5) & (np.abs(Z) == 1.5) & (H == 5)] = DARK


def r_cat(r, v):
    l = r.integers(2, 4) + 0.5
    v[(np.abs(X) <= 1.5) & (Z >= -l) & (Z <= 1) & (H >= 1) & (H <= 3)] = PRIMARY
    v[(np.abs(X) == 1.5) & ((Z == -l) | (Z == 0.5)) & (H == 0)] = PRIMARY
    v[(np.abs(X) <= 1.6) & (Z >= 0.5) & (Z <= 3.5) & (H >= 2) & (H <= 5)] = PRIMARY
    v[(np.abs(X) == 1.5) & (Z == 1.5) & (H == 6)] = PRIMARY
    v[(np.abs(X) == 1.5) & (Z == 3.5) & (H == 4)] = DARK
    v[(np.abs(X) <= 0.6) & (Z == 3.5) & (H == 3)] = CREAM
    v[(X == 0.5) & (Z == -l - 1) & (H >= 2) & (H <= r.integers(4, 6))] = PRIMARY


def r_boat(r, v):
    l = r.uniform(3.4, 4.6)
    v[(np.abs(X) <= l - 1) & (np.abs(Z) <= 1) & (H == 0)] = BROWN
    v[(np.abs(X) <= l) & (np.abs(Z) <= 1.6) & (np.abs(X) + np.abs(Z) <= l + 0.6) & (H == 1)] = BROWN
    v[(R <= 0.8) & (X > 0) & (H >= 2) & (H <= 6)] = BROWN
    s = r.choice([-1, 1])
    v[(np.abs(Z) <= 0.6) & (X * s > 0.6) & (X * s <= 0.6 + (7 - H) * 0.75) & (H >= 2) & (H <= 6)] = PRIMARY


def r_snowman(r, v):
    a = r.uniform(2.6, 3.2)
    v[(R <= a) & (H <= 1)] = CREAM
    v[(R <= 2.6) & (H == 2)] = PRIMARY
    v[(R <= 2.2) & (H >= 3) & (H <= 5)] = CREAM
    v[(np.abs(X) == 1.5) & (Z == 1.5) & (H == 4)] = DARK
    v[(X == 0.5) & (Z >= 1.5) & (Z <= 2.6) & (H == 3)] = YELLOW
    v[(R <= r.choice([0.8, 1.6])) & (H == 6)] = DARK
    s = r.choice([-1, 1])
    v[(X * s >= 2.5) & (X * s <= 4) & (Z == 0.5) & (H == 1)] = BROWN


RIDERS = [r_mushroom, r_tree, r_cactus, r_flower, r_house, r_castle, r_rocket, r_car, r_duck, r_cat, r_boat, r_snowman]


def trim(v):
    v[15] = EMPTY
    v[:, [0, 15]] = EMPTY
    v[:, :, [0, 15]] = EMPTY
    return v


def carrier(k, seed):
    r = np.random.default_rng([100 + k, seed])
    v, g = np.zeros((N, N, N), np.uint8), np.zeros((N, N, N), np.uint8)
    CARRIERS[k](r, v)
    ground(r, g)
    v[0] = g[0]
    v[DECK[k]:] = EMPTY
    return trim(v)


def rider(k, seed):
    r = np.random.default_rng([200 + k, seed])
    v = np.zeros((N, N, N), np.uint8)
    RIDERS[k](r, v)
    v[7:] = EMPTY
    v = v[:, :, ::-1] if r.random() < 0.5 else v  # half of them face the other way
    return trim(v.copy())


def stack(top, bottom, k):
    """Put rider array `top` on carrier array `bottom` of subject k."""
    v = bottom.copy()
    v[DECK[k]:15] = top[: 15 - DECK[k]]
    return v


if __name__ == "__main__":
    import look

    pairs = [(9, 10), (8, 5), (4, 0), (11, 7), (10, 8), (6, 9), (5, 4), (0, 11), (1, 6), (2, 1), (3, 2), (7, 3)]
    flip = lambda v: v[:, :, ::-1]
    look.sheet(
        [
            [flip(carrier(k, 1)) for k in range(12)],
            [flip(rider(k, 1)) for k in range(12)],
            [flip(stack(rider(a, 3), carrier(b, 3), b)) for a, b in pairs],
        ],
        "build/parts.png", yaw=30, u=6.4, size=165,
    )
