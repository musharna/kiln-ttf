"""Compare the font's blocks with the numpy sampler, for every prompt, at every step.

The last lines are controls: the same comparison must FAIL when the reference is given the
wrong seed or one changed table entry, otherwise the comparison is not testing anything."""
import sys, time
import numpy as np, uharfbuzz as hb
from fontTools.ttLib import TTFont
from sampler import parse, primary, sample, T, K

path = sys.argv[1] if len(sys.argv) > 1 else 'build/Kiln.ttf'
m = dict(np.load('build/model.npz'))
names = [l.rstrip('\n') for l in open(path.replace('.ttf', '.glyphs.txt'))]
face = hb.Face(open(path, 'rb').read())


def shape(text, play=T, yaw=0):
    f = hb.Font(face); f.set_variations({'PLAY': play, 'TURN': yaw})
    b = hb.Buffer(); b.add_str(text); b.guess_segment_properties(); t = time.time(); hb.shape(f, b)
    return [names[i.codepoint] for i in b.glyph_infos], time.time() - t, b


def grid(gl):
    """Fill color and hidden-face bits of every block, read back from the shaped glyphs (-1 = no block)."""
    v = np.full(4096, -1); mask = np.zeros(4096, int); tops = v.copy(); h = z = None
    for g in gl:
        if g[0] in 'RQ' and '.' in g: h, z = map(int, g[1:].split('.'))
        elif g[0] == 'V':
            x, f, b = map(int, g[1:].split('.')); i = h * 256 + z * 16 + x; v[i] = f; mask[i] = b
        elif g[0] == 'T': x, f = map(int, g[1:].split('.')); tops[h * 256 + z * 16 + x] = f
        elif g[0] in 'MIDdoO' and '.' in g: raise SystemExit(f'unfinished glyph {g}')
    return v, mask, tops


def fills(p, v):
    """The fill each block should get: main color of its layer, a fixed color, or the ground."""
    main = np.repeat(primary(p), 256); ground = np.where(np.arange(4096) < 256, 17 + p.ground, 17)
    return np.select([v == 0, v == 1, v == 6], [-1, main, ground], np.array([0, 0, 12, 13, 14, 15, 0, 16])[v])


def faces(x):
    v = (x > 0).reshape(16, 16, 16); p = np.pad(v, 1); c = p[1:-1, 1:-1, 1:-1]
    r = (p[1:-1, 1:-1, 2:] * 1 + p[1:-1, 1:-1, :-2] * 2 + p[1:-1, 2:, 1:-1] * 4 + p[1:-1, :-2, 1:-1] * 8) * c
    return r.ravel()


def compare(text, play=T, model=m, bump=0):
    p = parse(text, m['prng']); gl, dt, _ = shape(text, play)
    if p is None: return not any(g[0] in 'VT' for g in gl), dt, len(gl)
    p = p._replace(seed=[(p.seed[0] + bump) % 32, *p.seed[1:]])
    v, mask, tops = grid(gl); x = sample(model, p, trace=True)[play]; want = fills(p, x)
    return (v == want).all() and (mask == faces(x)).all() and (tops == want).all(), dt, len(gl)


PAIRS = ['cat on a boat', 'red duck on a blue castle', 'house on a green mushroom', 'snowman on yellow car 5', 'boat on duck',
         'purple rocket on a cat', 'castle on a pink house x', 'mushroom on a snowman', 'tree on a rocket', 'cactus on a tree', 'flower on cactus',
         'car on a flower', 'cat on a cat', 'castle in the snow', 'red house on water', 'cat on a red blue boat', 'cat on boat red', 'cat red on a boat',
         'red cat blue', 'red blue cat', 'cats riding boats at the beach', 'duck on a boat on a car', 'snow', 'rocket on a mushroom on the moon 9']


if __name__ == '__main__':
    texts = ['mushroom', 'red mushroom', 'Blue Trees', 'a green cactus 7', 'pink flower in june', 'house', 'purple castle #42', 'rocket!!',
             'the yellow car', 'duck', 'my black cat', 'white boat z9', 'snowman', 'cats', 'teal kitten hello', 'orange ship 3',
             'cathedral', 'carpet', 'nothing here', 'scared', 'grey house 100', 'MUSHROOM X'] + PAIRS
    bad = 0; times = []
    for x in texts:
        ok, dt, n = compare(x); times.append(dt); bad += not ok
        if not ok: print('MISMATCH', x)
    for n in range(T):
        ok = compare('red mushroom 5', n)[0] and compare('red cat on a boat', n)[0]; bad += not ok
        if not ok: print('MISMATCH at step', n)
    print(f'{len(texts)} prompts + {T} intermediate steps, {bad} mismatches; median {np.median(times) * 1000:.0f} ms, {n} steps, {compare("red mushroom")[2]} glyphs')
    ctl1 = compare('red mushroom', bump=1)[0]
    alt = {k: v.copy() for k, v in m.items()}
    alt['pick'][0] = (alt['pick'][0] + (alt['pick'][0] == 1)) % K
    ctl2 = compare('red mushroom', model=alt)[0]
    p = parse('cat on a boat', m['prng']); v = grid(shape('cat on a boat')[0])[0]; x = sample(m, p)
    ctl3 = (v == fills(p._replace(color=p.color2, color2=p.color), x)).all()     # colors swapped between the two objects
    print('controls (all must be False):', ctl1, ctl2, ctl3)
    sys.exit(bool(bad or ctl1 or ctl2 or ctl3))
