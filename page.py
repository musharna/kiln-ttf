"""Write index.html: one offline file, no JavaScript. The font draws 32 frames at once; CSS slides through them."""

import base64
import io
import re

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen

SPACE = chr(0x2007)  # Safari widens every glyph that comes from a normal space
# Trailing spaces buy the shaper enough budget: Chrome 160 needs about 16,500, older ones 600. The font folds them up first.
# Safari has no such budget, but wants words and padding as one string, as wide as the sheet of frames: it gets 1,200 plain spaces
SHORT, PAD = SPACE * 1200, chr(0x2008) * 24000
VIEWS, STEPS, COLS, ROW = 24, 8, 8, 2170 / 2048  # must match compile.py
font = base64.b64encode(open("build/KilnFilm.woff2", "rb").read()).decode()


def tall_font():
    """One blank glyph and a line as tall as the whole sheet: Safari paints text only as far as its line reaches."""
    fb, blank, low = FontBuilder(2048, isTTF=True), TTGlyphPen(None).glyph(), round(3 * ROW * 2048) + 60
    fb.setupGlyphOrder([".notdef", "space"])
    fb.setupCharacterMap({32: "space"})
    fb.setupGlyf({".notdef": blank, "space": blank})
    fb.setupHorizontalMetrics({".notdef": (99, 0), "space": (99, 0)})
    fb.setupHorizontalHeader(ascent=2060, descent=-low)
    fb.setupNameTable({"familyName": "Tall", "styleName": "Regular"})
    fb.setupOS2(sTypoAscender=2060, sTypoDescender=-low, usWinAscent=2060, usWinDescent=low)
    fb.setupPost()
    fb.font["head"].created = fb.font["head"].modified = 0
    fb.font.recalcTimestamp, fb.font.flavor, out = False, "woff2", io.BytesIO()
    fb.font.save(out)
    return base64.b64encode(out.getvalue()).decode()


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
# the same film as two numbers, for iPhones
slide = re.sub(r"transform:translate\((.*?),(.*?)\)", r"--x:\1;--y:\2", film).replace("film", "slide")

PROMPTS = "red duck on a castle,house on a mushroom,castle in the snow,rocket on a cat,snowman on a car,cat,flower on a cactus,boat on a duck,rocket on the moon,tree on a pink house"
tile = lambda text, delay: (
    f"""<span class="w" role="img" aria-label="{text}"><span class="m" style="animation-delay:{delay:.2f}s"><span class="k gen" style='--text:"{text.replace(' ', SPACE)}";--long:"{text.replace(' ', SPACE) + SHORT}"'></span></span></span>"""
)
tiles = "".join(tile(t, -(i * 1.7 % film_s)) for i, t in enumerate(PROMPTS.split(",")))
radio = lambda i, text, on="": (
    f'<input type="radio" name="v" id="{i}"{on}><label for="{i}">{text}</label>'
)
steps = "".join(radio(f"s{n}", n) for n in range(STEPS + 1))
turns = "".join(radio(f"t{n}", f"{n * 45}°") for n in range(8))
# When stopped, the sheet gives up its own layer: Chrome's layer ignores the first move after an animation ends.
stop = lambda i, frame: f"body:has(#{i}:checked) .hero .m:not(:focus-within){{animation:none;will-change:auto;{at(frame)}}}"
still = "".join(stop(f"s{n}", VIEWS + n if n < STEPS else 0) for n in range(STEPS + 1))
still += "".join(stop(f"t{n}", n * 3) for n in range(8))

# Word lists. Safari shapes every piece of text on its own, so the chosen words must reach the font as one string.
# A list marker is one: each choice adds to its number, and the counter style's "digits" are the words.
OBJECTS = "mushroom,tree,cactus,flower,house,castle,rocket,car,duck,cat,boat,snowman".split(",")
COLORS = "red,orange,yellow,green,teal,blue,purple,pink,white,black,gray,brown".split(",")
PLACES = {"grass": "on grass", "water": "on water", "beach": "at the beach", "snow": "in the snow", "road": "on the road", "moon": "on the moon"}
an = lambda w: ("an " if w[0] in "aeiou" else "a ") + w
LISTS = {  # id: (label, {shown choice: words}, first choice)
    "c1": ("Color", {"any color": ""} | {c: c + " " for c in COLORS}, "any color"),
    "o1": ("Object", {o: o for o in OBJECTS}, "cat"),
    "o2": ("Standing on", {"nothing": ""} | {an(o): o for o in OBJECTS}, "a boat"),
    "c2": ("Color of that", {"any color": " on a "} | {c: f" on {an(c)} " for c in COLORS}, "any color"),
    "p": ("Place", {"any place": ""} | {p: " " + words for p, words in PLACES.items()}, "any place"),
    "n": ("Version", {"1": ""} | {f"{n}": f" {n}" for n in range(2, 10)}, "1"),
}
chosen = lambda i, k: f"body:has(#{i} option:nth-child({k + 1}):checked)"
weight, digits, picked = 1, [], ""
for i in ("n", "p", "o2", "c2", "o1", "c1"):  # the sentence, last words first
    choices = LISTS[i][1]
    first = 0 if "" in choices.values() else 1
    for k, words in enumerate(choices.values(), first):
        picked += f"{chosen(i, k - first)}{{--{i}:{k * weight}}}"
        digits += [(k * weight, words)] if words else []
    weight *= len(choices) + first
picked += chosen("o2", 0) + "{--c2:0}" + chosen("o2", 0) + " label:has(#c2){opacity:.4}"  # standing on nothing: no "on a" either
digits = ",".join(f'{n} "{words.replace(" ", SPACE)}"' for n, words in sorted(digits, reverse=True))
# on phones the controls scroll under the picture: hide them beside it too
sides = "".join(f",{x}px 0 0 13px var(--bg)" for x in (0, 60, -60, 130, -130))
select = lambda i: (
    f'<label class="s"><span>{LISTS[i][0]}</span><select id="{i}">'
    + "".join(f"<option{' selected' if c == LISTS[i][2] else ''}>{c}</option>" for c in LISTS[i][1])
    + "</select></label>"
)

html = f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Kiln.ttf</title>
<style>
@font-face{{font-family:Tall;src:url(data:font/woff2;base64,{tall_font()}) format("woff2")}}
@font-face{{font-family:Kiln;src:url(data:font/woff2;base64,{font}) format("woff2")}}
:root{{--ink:#2f2d2a;--dim:#6f6a62;--bg:#faf8f3;--line:#ddd7cb;--pad:"{PAD}"}}
html{{-webkit-text-size-adjust:100%;text-size-adjust:100%}}
body{{margin:0 auto;max-width:1080px;padding:40px 24px 64px;background:var(--bg);color:var(--ink);font:17px/1.5 system-ui,sans-serif}}
h1{{font-size:38px;margin:0 0 6px;letter-spacing:-.02em}}h2{{font-size:20px;margin:52px 0 4px}}p{{margin:0 0 14px;max-width:64ch}}.dim{{color:var(--dim)}}
/* .w is the window, .m slides behind it, .k is the text: a sheet of 32 frames. Sliding .k itself would redo its layout */
.w{{display:block;position:relative;width:1em;height:1.055em;overflow:hidden;overflow:clip}}
.m{{display:block;width:{COLS}em;height:{4 * ROW:.3f}em;will-change:transform;animation:film {film_s:.2f}s step-end infinite}}
.k{{display:block;height:100%;font:1em/1.05 Kiln;white-space:nowrap}}
.row .gen::before{{content:var(--text) var(--pad)}}
.big::after{{content:var(--pad)}}
.row .w{{content-visibility:auto}}
{film}
.try{{display:flex;flex-wrap:wrap;gap:20px 32px;align-items:flex-start;margin-top:16px}}
/* the picture stays in view while its controls scroll */
.hero{{font-size:min(460px,100vw - 50px);margin:9px;position:sticky;top:12px;z-index:1;border-radius:1px;background:var(--bg);box-shadow:0 0 0 8px var(--bg),0 0 0 9px var(--line)}}
.hero.type{{background:linear-gradient(#fff,#fff) bottom/100% 13% no-repeat var(--bg)}}
@media(min-width:640px){{.hero{{font-size:min(460px,100vw - 386px,100vh - 48px);font-size:min(460px,100vw - 386px,100svh - 48px)}}}}
/* Enter and pasted text must stay on this one line, or the font loses its padding */
.k *{{all:unset!important;unicode-bidi:normal!important}}.k :is(br,img,picture,video,svg,table,iframe){{display:none!important}}
/* Styling ::first-letter makes Chrome shape the whole line again after every edit */
.big{{cursor:text;outline:0}}.big::first-letter{{color:#2f2d2b}}
{still}
{picked}
@counter-style words{{system:additive;range:0 infinite;additive-symbols:{digits};suffix:"{PAD}"}}
@counter-style short{{system:extends words;suffix:"{SHORT}"}}
.hero .gen{{display:list-item;list-style:words inside;counter-set:list-item calc(var(--c1) + var(--o1) + var(--c2) + var(--o2) + var(--p) + var(--n))}}
/* two ways to give the words: typing first with a mouse, lists first on touch screens. Only lists in Safari, where typed words and their padding would be two pieces */
.pick{{display:none}}
body:has(#other:checked) .type{{display:none}}body:has(#other:checked) .pick{{display:block}}
@media(pointer:coarse){{.type{{display:none}}.pick{{display:block}}body:has(#other:checked) .type{{display:block}}body:has(#other:checked) .pick{{display:none}}}}
@supports(font:-apple-system-body){{.row .gen::before{{content:var(--long)}}.hero .gen{{list-style-type:short}}.gen{{font-family:Tall,Kiln;line-height:{1.05 + 3 * ROW:.4f}}}body .type.type.type,.swap{{display:none}}body .pick.pick.pick{{display:block}}}}
/* while typing: show only the finished frame. The cursor stays with the words, and Chrome repaints all of a small box */
.try.try.try .hero .m:focus-within{{animation:none;transform:none;width:1em;height:1.055em;overflow:clip}}
.hero:focus-within{{box-shadow:0 0 0 8px var(--bg),0 0 0 10px #3f74c9}}
fieldset{{border:0;padding:0;margin:0 0 18px;min-width:0}}legend{{font-weight:600;margin-bottom:6px;padding:0}}
a{{color:inherit}}
input{{position:absolute;opacity:0}}input+label{{display:inline-block;min-width:26px;padding:5px 6px;margin:0 4px 4px 0;text-align:center;border:1px solid var(--line);border-radius:5px;cursor:pointer;background:#fff;font-size:15px}}
input[type=radio]:checked+label{{background:var(--ink);color:#fff;border-color:var(--ink)}}input:focus-visible+label{{outline:2px solid #3f74c9;outline-offset:1px}}
.more,body:has(#more:checked) .show,body:not(:has(#more:checked)) .hide{{display:none}}.swap{{margin:0 0 18px}}:is(.swap,.more) label{{padding:5px 10px}}
.lists{{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin:0 0 18px}}
.s span{{display:block;font-size:14px;color:var(--dim)}}
select{{width:100%;height:44px;padding:0 8px;font:17px system-ui,sans-serif;color:var(--ink);background:#fff;border:1px solid var(--line);border-radius:8px}}
.ctl{{flex:1;min-width:min(280px,100%);max-width:500px}}
.row{{display:grid;gap:14px 12px;grid-template-columns:repeat(auto-fill,minmax(196px,1fr));font-size:196px}}
@media(pointer:coarse){{input+label{{padding:10px 8px}}}}
@media(max-width:480px){{
body{{padding:20px 16px 48px}}h1{{font-size:30px}}h2{{margin-top:36px}}
.hero.w{{box-shadow:0 0 0 8px var(--bg),0 0 0 9px var(--line){sides}}}.hero:focus-within{{box-shadow:0 0 0 8px var(--bg),0 0 0 10px #3f74c9{sides}}}
.hero{{margin:9px auto;font-size:min(100vw - 50px,45vh);font-size:min(100vw - 50px,45svh)}}.ctl{{flex-basis:100%}}
.stops{{display:grid;grid-template-columns:repeat(9,1fr);gap:4px}}.stops.angles{{grid-template-columns:repeat(4,1fr)}}.stops label{{margin:0;min-width:0;padding:10px 0}}
.row{{grid-template-columns:1fr 1fr;gap:12px 8px;font-size:calc(50vw - 20px)}}.row .w:nth-child(n+5){{display:none}}
}}
/* the examples are most of the work, so touch screens draw them only when asked */
@media(max-width:480px),(max-height:480px),(pointer:coarse){{.more{{display:block}}body:not(:has(#more:checked)) .row{{display:none}}}}
@media(max-height:480px) and (min-width:640px){{body{{padding-top:12px}}h1{{font-size:24px;margin:0}}h1+p{{max-width:none;margin:0;font-size:14px}}.try{{margin-top:4px}}.hero{{font-size:min(460px,100vw - 386px,100vh - 90px);font-size:min(460px,100vw - 386px,100svh - 90px)}}}}
@media(max-width:370px){{.stops{{grid-template-columns:repeat(5,1fr)}}}}
/* iPhones paint a moving layer whole, and the sheet is too big for that. Moving it by numbers paints only the visible frame */
@property --x{{syntax:"<length>";inherits:false;initial-value:0px}}@property --y{{syntax:"<length>";inherits:false;initial-value:0px}}
{slide}
@supports(-webkit-touch-callout:none){{.w{{will-change:transform}}.m{{will-change:auto;animation-name:slide;transform:translate(var(--x),var(--y))}}}}
@media(prefers-reduced-motion:reduce){{.m{{animation:none}}}}
code{{background:#efeade;padding:1px 5px;border-radius:3px;font-size:.92em;white-space:nowrap}}
</style>
<h1>Kiln.ttf</h1><p>A text-to-3D diffusion model inside a font. Name an object, or one object on another, and the font builds it out of blocks. This page has no JavaScript.</p>
<div class="try">
<div class="w hero type"><div class="m"><div class="k big" contenteditable="true" spellcheck="false" autocapitalize="off" autocorrect="off" enterkeyhint="done" role="textbox" aria-label="Prompt">cat on a boat</div></div></div>
<div class="w hero pick" role="img" aria-label="The object made from the words you choose"><div class="m"><div class="k gen"></div></div></div>
<div class="ctl">
<div class="type"><p><b>Click or tap the words under the object and type.</b> Then click or tap outside the box to play it. Try <code>red duck on a blue castle</code>, <code>castle in the snow</code> or just <code>cat</code>. Add a number, like <code>cat 7</code>, for another version.</p>
<p><b>Objects:</b> {", ".join(OBJECTS)}<br><b>Colors:</b> {", ".join(COLORS)}<br><b>Places:</b> grass, water, beach, snow, road, moon</p></div>
<div class="pick"><p><b>Choose the words.</b> The font reads them and builds the object.</p>
<div class="lists">{"".join(select(i) for i in LISTS)}</div></div>
<p class="swap"><input type="checkbox" id="other"><label for="other"><span class="type">Choose from lists instead</span><span class="pick">Type instead</span></label></p>
<fieldset>{radio("play", "▶ Play", " checked")}</fieldset>
<fieldset><legend>Stop at a step (0 is noise, 8 is finished)</legend><div class="stops">{steps}</div></fieldset><fieldset><legend>Stop at an angle</legend><div class="stops angles">{turns}</div></fieldset></div></div>
<h2>Some of what it can build</h2><p class="dim">A diffusion model starts from random blocks and cleans them up a little at a time. The noise comes from the object's name and anything extra you type; the color does not change it. For <code>cat on a boat</code>, it puts the pattern for a small cat on top of the pattern for a boat, then cleans up both together.</p>
<p class="more"><input type="checkbox" id="more"><label for="more"><span class="show">Show examples</span><span class="hide">Hide examples</span></label></p>
<div class="row">{tiles}</div>
<h2>How it moves</h2><p>The font draws the 8 steps and 24 views of the finished object all at once, as one big sheet of frames. The page only slides that sheet behind a window.</p>
<p class="dim">The first load can take several seconds.</p>
<p class="dim">Inspired by <a href="https://github.com/M4cs/Neuron.ttf">Neuron.ttf</a> by Max Bridgland. Built by Claude (Anthropic) at Jaret Arnold's request. <a href="https://github.com/musharna/kiln-ttf">Code and fonts</a>. Caption letters are from DejaVu.</p>
</html>"""
open("index.html", "w").write(html)
print("index.html", len(html) // 1024, "KB; loop", round(film_s, 2), "s")
