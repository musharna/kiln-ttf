"""Reference sampler in numpy, independent of the font. The font must reproduce it exactly."""
import re
from collections import namedtuple
import numpy as np

Scene = namedtuple('Scene', 'object color carrier color2 ground seed')

K, T, U = 8, 8, 32
SUBJECTS = {'mushroom': 0, 'toadstool': 0, 'tree': 1, 'cactus': 2, 'flower': 3, 'house': 4, 'castle': 5, 'rocket': 6,
            'spaceship': 6, 'car': 7, 'duck': 8, 'bird': 8, 'cat': 9, 'kitten': 9, 'boat': 10, 'sailboat': 10, 'ship': 10,
            'snowman': 11}
COLORS = {'red': 0, 'orange': 1, 'yellow': 2, 'gold': 2, 'green': 3, 'teal': 4, 'blue': 5, 'purple': 6, 'violet': 6,
          'pink': 7, 'white': 8, 'black': 9, 'gray': 10, 'grey': 10, 'brown': 11}
NATURAL = [0, 3, 3, 7, 0, 5, 0, 5, 2, 1, 8, 0]   # color used when the prompt names none
OTHER = [6, 1, 4, 6, 4, 0, 1, 2, 8, 10, 0, 5]    # carrier color used when that would match the rider
SETTINGS = {'grass': 0, 'field': 0, 'meadow': 0, 'garden': 0, 'water': 1, 'sea': 1, 'ocean': 1, 'lake': 1, 'pond': 1,
            'sand': 2, 'beach': 2, 'desert': 2, 'snow': 3, 'snowy': 3, 'ice': 3, 'winter': 3, 'road': 4, 'street': 4, 'moon': 4}
GROUND_OF = [0, 0, 2, 0, 0, 0, 4, 4, 0, 0, 1, 3]
IGNORED = ['a', 'an', 'the', 'my', 'one', 'on', 'in', 'of', 'at', 'and', 'with', 'top', 'atop', 'riding', 'sitting', 'standing']
DECK = [8, 8, 8, 7, 8, 7, 8, 6, 6, 7, 4, 8]      # layer where a rider stands on each carrier
CARRY, RIDE = 384, 576                           # pattern numbers: 12 x 32 whole objects, 12 x 16 carriers, 12 x 16 riders
CHARS = 'abcdefghijklmnopqrstuvwxyz0123456789'


def neighbors(x):
    """How many of the six neighbors are filled. Works on the flat tape, like the font."""
    o = (x > 0).astype(np.uint8); a = np.zeros_like(o)
    for d in (1, 16, 256):
        a[..., d:] += o[..., :-d]; a[..., :-d] += o[..., d:]
    return a


def edge():
    e = np.zeros((16, 16, 16), bool); e[15] = 1; e[:, [0, 15]] = 1; e[:, :, [0, 15]] = 1
    return e.ravel()


def char_values(c):
    i = CHARS.index(c) + 1 if c in CHARS else 40
    return i % U, (i * 7 + 3) % U, (i * 13 + 5) % U


def word_values(k):
    """An object word seeds the noise too, so a plain "cat" and "tree" start differently."""
    return (k * 5 + 2) % U, (k * 11 + 7) % U, (k * 3 + 1) % U


def parse(text, prng):
    """Prompt -> Scene, with three 5-bit seeds made from the object words and every character that is not a known word."""
    words = re.findall(r'[a-z0-9]+|[^a-z0-9 ]', text.lower())
    order = []; ground = None; seedchars = []
    for w in words:
        s = w[:-1] if w.endswith('s') and w[:-1] in SUBJECTS else w
        if s in SUBJECTS:
            order.append(('object', SUBJECTS[s])); seedchars.append(SUBJECTS[s])
        elif w in COLORS:
            if not order or order[-1][0] == 'object': order.append(('color', COLORS[w]))
        elif w in SETTINGS: ground = SETTINGS[w] if ground is None else ground
        elif w not in IGNORED: seedchars += list(w)
    h = [0, 0, 0]
    for j in range(3):
        v = None
        for c in reversed(seedchars):
            x = (char_values(c) if isinstance(c, str) else word_values(c))[j]; v = x if v is None else (x + int(prng[j][v])) % U
        h[j] = v or 0
    # the second object carries the first; a color belongs to the object it precedes, or to the last one before it
    things = [i for i, o in enumerate(order) if o[0] == 'object']
    if not things: return None
    a = things[0]; e = things[1] if len(things) > 1 else None
    ca = [v for i, (o, v) in enumerate(order) if o == 'color' and (e is None or i < a)]
    ce = [v for i, (o, v) in enumerate(order) if o == 'color' and e is not None and i > a]
    s, s2 = order[a][1], None if e is None else order[e][1]
    color = ca[0] if ca else NATURAL[s]
    color2 = None if e is None else ce[0] if ce else OTHER[s2] if NATURAL[s2] == color else NATURAL[s2]
    return Scene(s, color, s2, color2, GROUND_OF[s if e is None else s2] if ground is None else ground, h)


def pattern(m, p):
    if p.carrier is None: return m['codes'][p.object * 32 + p.seed[2]]
    d = DECK[p.carrier] * 256; c = m['codes'][CARRY + p.carrier * 16 + p.seed[1] % 16].copy()
    c[d:3840] = m['codes'][RIDE + p.object * 16 + p.seed[2] % 16][:3840 - d]
    return c


def primary(p):
    """Main color of each layer."""
    return [p.color if p.carrier is None or h >= DECK[p.carrier] else p.color2 for h in range(16)]


def sample(m, p, trace=False):
    h = p.seed; e = edge(); u = m['const'].copy()
    for j in range(3):                                    # noise: a running mix from the end of the tape
        v = h[j]
        for i in np.flatnonzero(~e)[::-1]:
            v = (int(u[i]) + int(m['prng'][j][v])) % U; u[i] = v
    p = pattern(m, p)
    x = np.where(e, 0, m['first'][u]); frames = [x]
    for t in range(T - 1, -1, -1):
        d = m['dist'][t][p, x, neighbors(x)]
        x = np.where(e, 0, m['pick'][t][d, u]); frames.append(x)
    return frames if trace else x
