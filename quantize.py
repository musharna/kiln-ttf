"""Turn the denoiser's probabilities into 32-level lookup tables: build/raw.npz -> build/model.npz."""
import numpy as np
from sklearn.cluster import KMeans
from sampler import CARRY, DECK, RIDE, K, T, U

D = 176
z = np.load('build/raw.npz'); out = z['out'].astype(float); codes = z['codes']; noise = z['noise']
P = out.shape[1]; rng = np.random.default_rng(7)


def levels(p):
    """Probabilities -> whole counts out of 32 (largest remainder), then the state each level selects."""
    f = p * U; n = np.floor(f).astype(int); short = U - n.sum(-1)
    order = np.argsort(-(f - n), -1)
    for i in range(len(p)): n[i, order[i, :short[i]]] += 1
    return np.stack([np.repeat(np.arange(K), r) for r in n]).astype(np.uint8)


# the last step commits: sharpen it so doubtful blocks do not survive as strays
last = out[0] ** 2.5; out[0] = last / last.sum(-1, keepdims=True)
BG = 1                                             # prior code "background, noise only"
dist = np.zeros((T, P, K, 7), np.uint8); cents = []; err = []
for t in range(T):
    f = out[t].reshape(-1, K); n = D - 1 - K * 7
    uniq = np.unique(np.round(np.delete(out[t], [0, BG], 0).reshape(-1, K), 3), axis=0)
    km = KMeans(min(n, len(uniq)), n_init=1, random_state=t).fit(np.sqrt(uniq))
    lab = km.predict(np.sqrt(f)).reshape(P, K, 7) + 1 + K * 7
    lab[BG] = np.arange(1, K * 7 + 1).reshape(K, 7)          # background keeps exact rows
    lab[f[:, 0].reshape(P, K, 7) > .999] = 0; lab = lab.ravel()
    cent = np.stack([f[lab == d].mean(0) if (lab == d).any() else np.eye(K)[0] for d in range(D)])
    dist[t] = lab.reshape(P, K, 7); cents.append(levels(cent)); err.append(np.abs(cent[lab] - f).sum(1).mean() / 2)
first = levels(noise[None])[0][rng.permutation(U)]
# Every block keeps one 5-bit draw, reshuffled per step. Choose shuffles that let the noise thin out evenly.
beta = z['beta']; pick = np.zeros((T, D, U), np.uint8); cur = first.copy(); shown = [(cur > 0).sum()]
for t in range(T - 1, -1, -1):
    goal = U * (1 - noise[0]) * (beta[t - 1] if t else 0); best = None
    for _ in range(4000):
        perm = rng.permutation(U); nxt = [cents[t][dist[t, BG, cur, a], perm] for a in range(3)]
        cost = sum(abs((v > 0).sum() - goal) for v in nxt) - .25 * len(set(nxt[1][nxt[1] > 0]))
        if best is None or cost < best[0]: best = cost, perm, nxt[1]
    pick[t] = cents[t][:, best[1]]; cur = best[2]; shown.append((cur > 0).sum())
print('background blocks still showing, of 32 draws, by step:', shown)
prng = np.stack([rng.permutation(U) for _ in range(3)]).astype(np.uint8)
const = rng.integers(0, U, 4096).astype(np.uint8)
# mirrored left to right (the model only counts neighbors), so the tape runs back to front in the first view
codes = codes.reshape(-1, 16, 16, 16)[..., ::-1].reshape(codes.shape)

# A font holds 65,535 glyphs and every distinct half row costs one, so merge the closest rare half rows.
LIMIT = 9700
apart = np.stack([np.abs(out - out[:, [i]]).sum(-1).mean((0, 2, 3)) / 2 for i in range(P)])  # how differently two codes behave
grid = codes.reshape(-1, 16, 16, 16).copy()
top = np.full(len(grid), 15); top[CARRY:RIDE] = np.repeat(DECK, 16); top[RIDE:] = 15 - min(DECK)
used = np.arange(16)[None] < top[:, None]                                          # layers the font can reach
for cells in (slice(1, 8), slice(8, 15)):
    part = grid[used][:, 1:15, cells]; rows, where, n = np.unique(part.reshape(-1, 7), axis=0, return_inverse=True, return_counts=True)
    rank = np.argsort(-n, kind='stable'); rows, n = rows[rank], n[rank]; where = np.argsort(rank)[where.ravel()]
    gap = lambda i, k: sum(apart[rows[i, c]][rows[:k, c]] for c in range(7))       # to every more common row
    near = np.array([gap(i, i).min() if i else np.inf for i in range(len(rows))])
    drop = np.zeros(len(rows), bool); drop[np.argsort(near * n)[:max(0, len(rows) - LIMIT)]] = True
    keep = np.flatnonzero(~drop); to = np.arange(len(rows))
    for i in np.flatnonzero(drop): to[i] = keep[np.argmin(gap(i, len(rows))[keep])]
    new = rows[to[where]]; print('half rows', len(rows), '->', len(keep), '; blocks with a changed code:', (new != part.reshape(-1, 7)).mean().round(4),
                                 '; mean change in behavior of those:', apart[new, part.reshape(-1, 7)][new != part.reshape(-1, 7)].mean().round(3))
    part[:] = new.reshape(part.shape); full = grid[used]; full[:, 1:15, cells] = part; grid[used] = full
codes = grid.reshape(codes.shape)
np.savez_compressed('build/model.npz', dist=dist, pick=pick, first=first, prng=prng, const=const, codes=codes)
print('mean probability moved by table rounding, per step:', np.round(err, 4))
