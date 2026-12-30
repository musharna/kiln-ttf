"""Write index.html: one offline file, no JavaScript. The font draws 32 frames at once; CSS slides through them."""

import base64

# trailing spaces buy the shaper enough budget in today's Chrome (worst case measured: 600)
PAD = 1200
VIEWS, STEPS, COLS, ROW = 24, 8, 8, 2170 / 2048  # must match compile.py
font = base64.b64encode(open("build/KilnFilm.woff2", "rb").read()).decode()


def at(frame):
    """Slide the sheet so that this frame is in the window."""
    return f"transform:translate({-(frame % COLS)}em,{-(frame // COLS) * ROW:.4f}em)"


def keyframes(name, timeline):
    """Hold each (frame, seconds) in turn."""
    total, t, out = sum(s for _, s in timeline), 0, ""
    for frame, s in timeline:
        out += f"{100 * t / total:.3f}%{{{at(frame)}}}"
        t += s
    return f"@keyframes {name}{{{out}}}", total


noise = [(VIEWS + n, 0.24) for n in range(STEPS)]
turn = [(k, 0.09) for k in range(VIEWS)]
film, film_s = keyframes("film", noise + [(0, 0.8)] + turn * 2 + [(0, 0.6)])

PROMPTS = "red duck on a castle,house on a mushroom,castle in the snow,rocket on a cat,snowman on a car,cat,flower on a cactus,boat on a duck,rocket on the moon,tree on a pink house"
tile = lambda text, delay: (
    f'<span class="w"><span class="m" style="animation-delay:{delay:.2f}s"><span class="k">{text}</span></span></span>'
)
tiles = "".join(tile(t, -(i * 1.7 % film_s)) for i, t in enumerate(PROMPTS.split(",")))
radio = lambda i, text, on="": (
    f'<input type="radio" name="v" id="{i}"{on}><label for="{i}">{text}</label>'
)
steps = "".join(radio(f"s{n}", n) for n in range(STEPS + 1))
turns = "".join(radio(f"t{n}", f"{n * 45}°") for n in range(8))
stop = lambda i, frame: f"body:has(#{i}:checked) .hero .m:not(:focus-within){{{at(frame)}!important}}"
still = "".join(stop(f"s{n}", VIEWS + n if n < STEPS else 0) for n in range(STEPS + 1))
still += "".join(stop(f"t{n}", n * 3) for n in range(8))
html = f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Kiln.ttf</title>
<style>
@font-face{{font-family:Kiln;src:url(data:font/woff2;base64,{font}) format("woff2")}}
:root{{--ink:#2f2d2a;--dim:#6f6a62;--bg:#faf8f3;--line:#ddd7cb}}
body{{margin:0 auto;max-width:1080px;padding:40px 24px 64px;background:var(--bg);color:var(--ink);font:17px/1.5 system-ui,sans-serif}}
h1{{font-size:38px;margin:0 0 6px;letter-spacing:-.02em}}h2{{font-size:20px;margin:52px 0 4px}}p{{margin:0 0 14px;max-width:64ch}}.dim{{color:var(--dim)}}
/* .w is the window, .m slides behind it, .k is the text: a sheet of 32 frames. Sliding .k itself would redo its layout */
.w{{display:block;position:relative;width:1em;height:1.055em;overflow:clip}}
.m{{display:block;width:{COLS}em;height:{4 * ROW:.3f}em;will-change:transform;animation:film {film_s:.2f}s step-end infinite}}
.k{{display:block;height:100%;font:1em/1.05 Kiln;white-space:pre}}
.k::after{{content:"{" " * PAD}"}}
{film}
.try{{display:flex;flex-wrap:wrap;gap:20px 40px;align-items:center;margin-top:24px}}
.hero{{font-size:min(460px,88vw);outline:1px solid var(--line);outline-offset:8px;border-radius:4px;background:linear-gradient(#fff,#fff) bottom/100% 13% no-repeat}}
/* Styling ::first-letter makes Chrome shape the whole line again after every edit */
.big{{cursor:text;outline:0}}.big::first-letter{{color:#2f2d2b}}
{still}
/* while typing: show only the finished frame. The cursor stays with the words, and Chrome repaints all of a small box */
.try .hero .m:focus-within{{transform:none!important;width:1em;height:1.055em;overflow:clip}}
/* The animation always runs and stops only override it: without one, Chrome paints just the visible frame */
.hero:focus-within{{outline:2px solid #3f74c9}}
fieldset{{border:0;padding:0;margin:0 0 18px}}legend{{font-weight:600;margin-bottom:6px;padding:0}}
a{{color:inherit}}
input{{position:absolute;opacity:0}}label{{display:inline-block;min-width:26px;padding:5px 6px;margin:0 4px 4px 0;text-align:center;border:1px solid var(--line);border-radius:5px;cursor:pointer;background:#fff;font-size:15px}}
input:checked+label{{background:var(--ink);color:#fff;border-color:var(--ink)}}input:focus-visible+label{{outline:2px solid #3f74c9;outline-offset:1px}}
.ctl{{flex:1;min-width:280px;max-width:500px}}
.row{{display:grid;gap:14px 12px;grid-template-columns:repeat(auto-fill,minmax(196px,1fr));font-size:196px}}
@media(max-width:480px){{.row{{grid-template-columns:1fr 1fr;font-size:41vw}}}}
@media(prefers-reduced-motion:reduce){{.m{{animation:none}}}}
code{{background:#efeade;padding:1px 5px;border-radius:3px;font-size:.92em;white-space:nowrap}}
</style>
<h1>Kiln.ttf</h1><p>A text-to-3D diffusion model inside a font. Type an object, or one object on another, and the font builds it out of blocks. This page has no JavaScript.</p>
<div class="try"><div class="w hero"><div class="m"><div class="k big" contenteditable="plaintext-only" spellcheck="false" role="textbox" aria-label="Prompt">cat on a boat</div></div></div>
<div class="ctl"><p><b>Click the words under the object and type.</b> Then click anywhere else to play it. Try <code>red duck on a blue castle</code>, <code>castle in the snow</code> or just <code>cat</code>. Add a number, like <code>cat 7</code>, for another version.</p>
<p><b>Objects:</b> mushroom, tree, cactus, flower, house, castle, rocket, car, duck, cat, boat, snowman<br><b>Colors:</b> red, orange, yellow, green, teal, blue, purple, pink, white, black, gray, brown<br><b>Places:</b> grass, water, beach, snow, road, moon</p>
<fieldset>{radio("play", "▶ Play", " checked")}</fieldset>
<fieldset><legend>Stop at a step (0 is noise, 8 is finished)</legend>{steps}</fieldset><fieldset><legend>Stop at an angle</legend>{turns}</fieldset></div></div>
<h2>Some of what it can build</h2><p class="dim">A diffusion model starts from random blocks and cleans them up a little at a time. The noise comes from the object's name and anything extra you type; the color does not change it. For <code>cat on a boat</code>, it puts the pattern for a small cat on top of the pattern for a boat, then cleans up both together.</p>
<div class="row">{tiles}</div>
<h2>How it moves</h2><p>The font draws the 8 steps and 24 views of the finished object all at once, as one big sheet of frames. The page only slides that sheet behind a window.</p>
<p class="dim">Works best in Chrome on a computer. The first load can take several seconds.</p>
<p class="dim">Inspired by <a href="https://github.com/M4cs/Neuron.ttf">Neuron.ttf</a> by Max Bridgland. Built by Claude (Anthropic) at Jaret Arnold's request. <a href="https://github.com/musharna/kiln-ttf">Code and fonts</a>. Caption letters are from DejaVu.</p>
</html>"""
open("index.html", "w").write(html)
print("index.html", len(html) // 1024, "KB; loop", round(film_s, 2), "s")
