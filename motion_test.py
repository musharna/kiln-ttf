"""Play the page in Chrome with JavaScript off: frames really drawn, stops, and typing."""

import base64
import io
import pathlib
import time

import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

HERO = {"x": 26, "y": 178, "width": 450, "height": 392}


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
    g.goto(pathlib.Path("index.html").resolve().as_uri())
    shot(g, "m0")
    print("load", round(time.time() - t, 1), "s", flush=True)
    c = g.context.new_cdp_session(g)
    got = []

    def on(f):
        got.append((f["metadata"]["timestamp"], f["data"]))
        c.send("Page.screencastFrameAck", {"sessionId": f["sessionId"]})

    c.on("Page.screencastFrame", on)
    c.send("Page.startScreencast", {"format": "png", "everyNthFrame": 1})
    g.wait_for_timeout(9000)
    c.send("Page.stopScreencast")
    box = (26, 178, 476, 570)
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
    g.click(".hero", position={"x": 200, "y": 460})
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
    b.close()
print(r)
full = [v for k, v in r.items() if k != "empty"]
assert r["empty"][0] == 0 and min(v[0] for v in full) > 20000, "object missing"
assert min(v[1] for v in full) > 300, "object cut off"
assert kinds >= 28, "animation is not playing"
print("PASS")
