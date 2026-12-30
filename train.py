"""Train the two networks and write every decision they can make to build/model.npz.

1. prior:    (part, style) -> what each of the 4,096 blocks probably is
             parts are 12 whole objects, 12 carriers and 12 riders; a combination stacks a rider on a carrier
2. denoiser: (step, prior code, current block, filled neighbors) -> cleaner block
Both have small finite inputs, so they are evaluated here once and stored as tables."""
import sys, time
import numpy as np
import torch, torch.nn as nn, torch.nn.functional as F
from sklearn.cluster import KMeans, MiniBatchKMeans
from sklearn.decomposition import PCA
import parts, shapes
from sampler import CARRY, DECK, RIDE, neighbors

torch.set_num_threads(4); torch.manual_seed(0); rng = np.random.default_rng(0)
K, S, T, P, U = 8, len(shapes.NAMES), 8, 64, 32
SETS = [(shapes.make, 32, 1200, 0), (parts.carrier, 16, 600, CARRY), (parts.rider, 16, 600, RIDE)]
CODES = RIDE + S * 16
NOISE = np.array([.80, .04, .035, .025, .025, .025, .025, .025]); NOISE /= NOISE.sum()
BETA = np.linspace(.10, 1.0, T) ** 1.3          # chance a block is noise at step 1..T
t0 = time.time()



# styles: cluster each subject's examples
VV, cond, used = [], [], {}
for make, sty, per, start in SETS:
    for k in range(S):
        v = np.stack([make(k, s) for s in range(per)])
        f = np.stack([(v == j).reshape(per, 8, 2, 8, 2, 8, 2).mean((2, 4, 6), dtype=np.float32) for j in range(1, K)], -1)
        c = KMeans(sty, n_init=1, random_state=0).fit_predict(PCA(40, random_state=0).fit_transform(f.reshape(per, -1)))
        have = np.unique(c); used.update({start + k * sty + i: start + k * sty + (i if i in have else have[i % len(have)]) for i in range(sty)})
        # a style keeps only examples that nearly match its most typical one, or it would learn a blur of several shapes
        flat = v.reshape(per, 4096); keep = np.zeros(per, bool)
        for j in have:
            i = np.flatnonzero(c == j); w = flat[i][:, 256 * (start != RIDE):]     # the ground's ragged edge does not count
            gap = np.stack([(w != a).sum(1) for a in w]); mid = gap.mean(1).argmin(); keep[i[gap[mid] <= .06 * (w[mid] > 0).sum()]] = 1
        VV.append(flat[keep]); cond.append(start + k * sty + c[keep])
VV, cond = np.concatenate(VV), np.concatenate(cond)
members = [np.flatnonzero(cond == i) for i in range(CODES)]; have = np.array([len(i) > 0 for i in members])
print('data and styles', VV.shape, round(time.time() - t0, 1), 'styles without examples', sum(a != b for a, b in used.items()))



def draw(lo, hi, n):
    """Examples of patterns lo..hi-1, every style equally often."""
    return np.array([rng.choice(members[i]) for i in rng.choice(np.flatnonzero(have[lo:hi]) + lo, n)])


class Prior(nn.Module):
    def __init__(s, h=192):
        super().__init__()
        s.e = nn.Embedding(CODES, 128)
        s.f = nn.Sequential(nn.Linear(128, h), nn.GELU(), nn.Linear(h, h), nn.GELU(), nn.Linear(h, 4096 * K))
    def forward(s, c): return s.f(s.e(c)).view(-1, K, 16, 16, 16)


net = Prior(); steps = int(sys.argv[1]) if len(sys.argv) > 1 else 3500
opt = torch.optim.AdamW(net.parameters(), 2e-3); sch = torch.optim.lr_scheduler.OneCycleLR(opt, 4e-3, steps)
for i in range(steps):
    b = draw(0, CODES, 48)
    l = F.cross_entropy(net(torch.tensor(cond[b])), torch.tensor(VV[b]).long().view(-1, 16, 16, 16)); opt.zero_grad(); l.backward(); opt.step(); sch.step()
    if i % 400 == 0 or i == steps - 1: print(' prior', i, round(l.item(), 4), round(time.time() - t0, 1), flush=True)
with torch.no_grad():
    pr = torch.cat([F.softmax(net(torch.arange(i, i + 32)), 1) for i in range(0, CODES, 32)])
pr = pr.permute(0, 2, 3, 4, 1).reshape(CODES, 4096, K).numpy()

# prior codes: 0 = always empty, 1.. = clusters of the predicted distributions
edge = np.zeros((16, 16, 16), bool); edge[15] = 1; edge[:, [0, 15]] = 1; edge[:, :, [0, 15]] = 1; edge = edge.ravel()
flat = np.sqrt(pr[:, ~edge].reshape(-1, K)); busy = flat[:, 0] ** 2 < .985
km = MiniBatchKMeans(P - 2, random_state=0, n_init=3, batch_size=8192).fit(flat[busy][rng.integers(0, busy.sum(), 200000)])
code = np.ones(len(flat), int); code[busy] = km.predict(flat[busy]) + 2
codes = np.zeros((CODES, 4096), np.uint8); codes[:, ~edge] = code.reshape(CODES, -1)
codes = codes[[used[i] for i in range(CODES)]]      # a style without examples repeats a trained one
print('busy share', busy.mean().round(3), round(time.time() - t0, 1))


class Den(nn.Module):
    def __init__(s, h=128):
        super().__init__()
        s.t, s.p, s.s, s.a = nn.Embedding(T, h), nn.Embedding(P, h), nn.Embedding(K, h), nn.Embedding(7, h)
        s.f = nn.Sequential(nn.GELU(), nn.Linear(h, h), nn.GELU(), nn.Linear(h, h), nn.GELU(), nn.Linear(h, K))
    def forward(s, t, p, x, a): return s.f(s.t(t) + s.p(p) + s.s(x) + s.a(a))


den = Den(); opt = torch.optim.AdamW(den.parameters(), 3e-3); n2 = 3000
sch = torch.optim.lr_scheduler.OneCycleLR(opt, 6e-3, n2)
def batch(n):
    """Half whole objects, half a random rider on a random carrier."""
    b = draw(0, CARRY, n); x0, c = VV[b], codes[cond[b]]
    for i in range(n // 2):
        lo, hi = draw(CARRY, RIDE, 1)[0], draw(RIDE, CODES, 1)[0]; d = DECK[(cond[lo] - CARRY) // 16] * 256
        for out, src in ((x0, VV), (c, codes[cond[[lo, hi]]])):
            low, top = (src[lo], src[hi]) if src is VV else src
            out[i, :d], out[i, d:3840] = low[:d], top[:3840 - d]
    return x0, c


for i in range(n2):
    t = rng.integers(0, T, 24); x0, cc = batch(24)
    hit = (rng.random(x0.shape) < BETA[t][:, None]) & ~edge
    xt = np.where(hit, rng.choice(K, x0.shape, p=NOISE), x0).astype(np.uint8)
    a = neighbors(xt)
    pick = rng.random(x0.shape) < np.where(cc > 1, .6, .06); pick &= cc > 0
    tt = np.broadcast_to(t[:, None], x0.shape)[pick]
    q = [torch.tensor(np.ascontiguousarray(v[pick] if v.shape == x0.shape else v)).long() for v in (cc, xt, a)]
    l = F.cross_entropy(den(torch.tensor(tt.copy()).long(), *q), torch.tensor(x0[pick]).long())
    opt.zero_grad(); l.backward(); opt.step(); sch.step()
    if i % 500 == 0 or i == n2 - 1: print(' denoiser', i, round(l.item(), 4), round(time.time() - t0, 1), flush=True)

# evaluate everything the denoiser can ever see, then take the exact reverse step
g = np.stack(np.meshgrid(np.arange(T), np.arange(P), np.arange(K), np.arange(7), indexing='ij'), -1).reshape(-1, 4)
with torch.no_grad():
    lg = den(*[torch.tensor(g[:, j]) for j in range(4)]).numpy().astype(np.float64)
temp = np.linspace(.45, .9, T)[g[:, 0]][:, None]
x0p = np.exp((lg - lg.max(1, keepdims=True)) / temp); x0p /= x0p.sum(1, keepdims=True)
keep = 1 - BETA; prev = np.concatenate([[0], BETA[:-1]]); eye = np.eye(K)
out = np.zeros_like(x0p)
for t in range(T):
    m = g[:, 0] == t; xt = g[m, 2]
    al = 0 if t == T - 1 else keep[t] / (1 - prev[t])           # one-step survival chance
    like = al * eye[:, xt].T + (1 - al) * NOISE[xt][:, None]     # q(x_t | x_{t-1})
    pri = np.stack([(1 - prev[t]) * eye[j] + prev[t] * NOISE for j in range(K)])  # q(x_{t-1} | x_0)
    joint = pri[None] * like[:, None]; joint /= joint.sum(-1, keepdims=True) + 1e-30
    out[m] = (x0p[m][:, :, None] * joint).sum(1)
out[g[:, 1] == 0] = eye[0]
np.savez_compressed('build/raw.npz', out=out.reshape(T, P, K, 7, K).astype(np.float32), codes=codes, noise=NOISE, beta=BETA)
print('done', round(time.time() - t0, 1))
