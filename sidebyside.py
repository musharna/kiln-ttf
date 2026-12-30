"""Chrome's drawing of the font (top) against the software drawing of the reference sampler (bottom)."""

import pathlib
import time

import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

import look
from sampler import parse, sample

m = dict(np.load("build/model.npz"))
CASES = [
    ("house", 8, 0),
    ("house", 8, 100),
    ("blue castle", 8, 45),
    ("black cat", 8, 200),
    ("red mushroom", 3, 0),
    ("red mushroom", 6, 290),
]
html = "<style>@font-face{font-family:K;src:url(Kiln.ttf)}body{margin:0;background:#faf8f3;width:1920px}span{font:320px/1.05 K;white-space:pre;float:left;width:320px;height:336px;overflow:clip}</style>"
for text, play, turn in CASES:
    html += f"<span style=\"font-variation-settings:'PLAY' {play},'TURN' {turn}\">{text}{' ' * 320}</span>"
page = pathlib.Path("build/side.html")
page.write_text(html)
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome")
    g = b.new_context(
        java_script_enabled=False, viewport={"width": 1920, "height": 336}
    ).new_page()
    t = time.time()
    g.goto(page.resolve().as_uri())
    g.wait_for_timeout(300)
    g.screenshot(path="build/side_font.png")
    print(round(time.time() - t, 1), "s for", len(CASES))
    b.close()
out = Image.new("RGB", (1920, 672), "#faf8f3")
out.paste(Image.open("build/side_font.png"), (0, 0))
for i, (text, play, turn) in enumerate(CASES):
    p = parse(text, m["prng"])
    v = sample(m, p, trace=True)[play].reshape(16, 16, 16)
    out.paste(look.draw(v, yaw=turn + 30, u=11.9, size=320), (320 * i, 336))
out.save("build/side.png")
