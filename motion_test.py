"""Play the page in Chrome with JavaScript off: frames really drawn, stops, and typing."""

import base64
import io
import pathlib
import sys
import time

import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright


def shot(g, name, clip=None):
    g.screenshot(path=f"build/{name}.png", clip=clip)
    return np.asarray(Image.open(f"build/{name}.png").convert("RGB")).astype(int)


def ink(a):
    """Colored pixels, and the rightmost one."""
    m = abs(a - [250, 248, 243]).sum(-1) > 60
    xs = np.flatnonzero(m.any(0))
    return int(m.sum()), int(xs.max()) if len(xs) else 0


r = {}
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome")
    g = b.new_context(
        java_script_enabled=False, viewport={"width": 1130, "height": 1250}
    ).new_page()
    t = time.time()
    url = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "index.html").resolve().as_uri()
    g.goto(url)
    shot(g, "m0")
    print("load", round(time.time() - t, 1), "s", flush=True)
    q = g.locator(".hero.type").bounding_box()
    x, y = int(q["x"]) + 2, int(q["y"]) + 2
    HERO = {"x": x, "y": y, "width": 450, "height": 392}
    c = g.context.new_cdp_session(g)
    got = []

    def on(f):
        got.append((f["metadata"]["timestamp"], f["data"]))
        c.send("Page.screencastFrameAck", {"sessionId": f["sessionId"]})

    c.on("Page.screencastFrame", on)
    c.send("Page.startScreencast", {"format": "png", "everyNthFrame": 1})
    g.wait_for_timeout(9000)
    c.send("Page.stopScreencast")
    box = (x, y, x + 450, y + 392)
    ims = [
        Image.open(io.BytesIO(base64.b64decode(d))).convert("RGB").crop(box)
        for _, d in got
    ]
    kinds = len({i.tobytes() for i in ims})
    gap = max(np.diff([t for t, _ in got]), default=9)
    print(
        f"{len(got)} frames in 9 s, {kinds} different hero pictures, longest gap {gap:.2f} s",
        flush=True,
    )
    for i in ["s0", "s3", "s6", "s8", "t2", "t5"]:
        g.click(f"label[for={i}]")
        r[i] = ink(shot(g, "st_" + i, HERO))
    g.click(".hero.type", position={"x": 200, "y": 460})
    g.keyboard.press("Control+A")
    g.keyboard.press("Backspace")
    r["empty"] = ink(shot(g, "ty0", HERO))
    for w in ["cat", " 7", " x"]:
        for ch in w:
            g.keyboard.press("Space" if ch == " " else ch)
        r["typed " + w.strip()] = ink(shot(g, "ty" + w.strip(), HERO))
    g.click("label[for=play]")
    g.wait_for_timeout(2600)
    shot(g, "m2")
    # The first stop after playing. Use whole screenshots, a moment after the press:
    # an immediate or cropped one makes Chrome redraw, which hides a stuck picture.
    stuck = []
    for wait in (2500, 4000, 6000):
        g = b.new_context(java_script_enabled=False, viewport={"width": 1366, "height": 768}).new_page()
        g.goto(url)
        g.wait_for_timeout(wait)
        shot(g, "playing")
        g.wait_for_timeout(300)
        g.click("label[for=s3]")
        g.wait_for_timeout(1500)
        q = g.locator(".hero.type").bounding_box()
        x, y = int(q["x"]) + 2, int(q["y"]) + 2
        first = shot(g, "first")
        for i in ("s0", "s3"):
            g.click(f"label[for={i}]")
            g.wait_for_timeout(600)
        wrong = abs(shot(g, "again") - first)[y : y + 392, x : x + 450].sum(-1) > 60
        stuck.append(round(float(wrong.mean()), 3))
        g.close()
    b.close()
print(r)
full = [v for k, v in r.items() if k != "empty"]
assert r["empty"][0] == 0 and min(v[0] for v in full) > 20000, "object missing"
assert min(v[1] for v in full) > 300, "object cut off"
assert kinds >= 28, "animation is not playing"
print("first stop after playing, share of pixels that are wrong", stuck)
assert max(stuck) < 0.01, "the first stop after playing shows another frame"
print("PASS")
