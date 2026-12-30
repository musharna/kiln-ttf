"""Plain software preview of a voxel grid (same camera as the font). Used for checking only."""
import numpy as np
from PIL import Image, ImageDraw
BASE = {1: (214, 62, 58), 2: (244, 236, 218), 3: (134, 88, 54), 4: (84, 158, 74), 5: (52, 54, 70), 6: (126, 182, 92), 7: (246, 180, 52)}
def draw(v, yaw=30, u=9, size=260, base=BASE):
    im = Image.new('RGB', (size, size), (250, 248, 243)); d = ImageDraw.Draw(im)
    c, s = np.cos(np.radians(yaw)), np.sin(np.radians(yaw)); q = .7071
    P = lambda x, z, h: (size / 2 + u * (x * c - z * s), size * .80 + u * ((x * s + z * c) * q - h * q))
    for h in range(16):
        cells = [(z, x) for z in range(16) for x in range(16) if v[h, z, x]]
        for z, x in cells:
            for dx, dz, sh in ((1, 0, .80), (-1, 0, .66), (0, 1, .72), (0, -1, .58)):
                if dx * s + dz * c <= 0.001: continue
                if 0 <= x + dx < 16 and 0 <= z + dz < 16 and v[h, z + dz, x + dx]: continue
                X, Z = x - 8, z - 8
                a = [(X + (dx > 0), Z), (X + (dx > 0), Z + 1)] if dx else [(X, Z + (dz > 0)), (X + 1, Z + (dz > 0))]
                d.polygon([P(*a[0], h), P(*a[1], h), P(*a[1], h + 1), P(*a[0], h + 1)], fill=tuple(int(k * sh) for k in base[v[h, z, x]]))
        for z, x in cells:
            X, Z = x - 8, z - 8
            d.polygon([P(X, Z, h + 1), P(X + 1, Z, h + 1), P(X + 1, Z + 1, h + 1), P(X, Z + 1, h + 1)], fill=base[v[h, z, x]])
    return im
def sheet(rows, path, **k):
    ims = [[draw(v, **k) for v in r] for r in rows]; w = ims[0][0].width
    S = Image.new('RGB', (w * max(map(len, ims)), w * len(ims)), (250, 248, 243))
    for j, r in enumerate(ims):
        for i, im in enumerate(r): S.paste(im, (i * w, j * w))
    S.save(path)
if __name__ == '__main__':
    import shapes
    sheet([[shapes.make(k, s) for k in range(6)] for s in range(2)] + [[shapes.make(k, s) for k in range(6, 12)] for s in range(2)], 'build/shapes.png', yaw=-30, u=8, size=230)
