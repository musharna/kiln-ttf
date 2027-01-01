# Kiln.ttf

A text-to-3D diffusion model inside a font. Type `cat on a boat` and the font builds one out of blocks.

**[Try it](https://musharna.github.io/kiln-ttf/)** on a computer or a phone. The page has no JavaScript.
It is also one offline file: save `index.html` and open it.

![Blocks turning from noise into a cat on a boat, then rotating](demo.gif)

Inspired by [Neuron.ttf](https://github.com/M4cs/Neuron.ttf) by Max Bridgland, which does this for 2D images. No code is shared.

## What the font does

1. Finds object, color and place words. The object words and all unknown characters become the random seed.
2. Expands the first letter into a 16×16×16 grid and fills it with noise.
3. Runs 8 denoising steps. Each block looks at its six neighbors, its place in the object, and one random draw.
4. Hides covered faces and places the rest as colored glyphs.

Everything is standard OpenType: GSUB for the model, GPOS and gvar for the 3D view, COLR for color. There are two fonts, in `build/`:

- `Kiln.ttf` draws one object. Axes: `PLAY` (0–8) stops after that many steps, `TURN` (0–360) rotates it.
- `KilnFilm.ttf`, used by the page, draws all 32 frames at once as an 8×4 sheet: 24 views, then steps 0–7.
  CSS slides the sheet behind a window, so any typed text is animated.

12 objects: mushroom, tree, cactus, flower, house, castle, rocket, car, duck, cat, boat, snowman.
12 colors: red, orange, yellow, green, teal, blue, purple, pink, white, black, gray, brown.
6 places: grass, water, beach, snow, road, moon. A place only changes the ground.

`red duck on a blue castle`: the first object stands on the second, and each color goes with the object after it.

## Model

Two small networks trained on procedurally generated shapes (`shapes.py`, `parts.py`). One predicts what each block
probably is for an object and one of 32 style variants (16 in combinations); the other predicts the clean block from the noisy
one. Their outputs are rounded into lookup tables, and the tables become font rules.

For combinations it learned each object twice more: as a carrier with a flat top, and as a half-size rider.
The font puts the rider's pattern on top of the carrier's, then denoises both together, so any of the 144 pairs works.
The denoiser was trained on random pairs as well as single objects.

## Limits

- Tested in Chrome 158, Chromium 161 and Firefox 162 on Linux, in Chrome set up as an Android phone, and in Safari's engine on a Mac
  and in an iPhone simulator. Not yet tried on a real phone. WebKit on Linux (GNOME Web) puts the blocks in the wrong places.
- The page can take several seconds to load, and a change can take a few seconds on a phone.
- Safari hands the font each piece of text separately, so typed words never meet their padding. There the page offers
  only the word lists, which reach the font as one string through a CSS list marker.
- Chrome caps the work a font may do per character, so the words need trailing spaces. Chrome up to 159 needs about 600.
  Chrome 160 counts more strictly and needs about 16,500 punctuation spaces (U+2008), which the font folds up before it starts.
  The page adds 24,000 with CSS. In a plain text box, add them by hand.
- The animation holds still while the prompt is being edited.
- It knows 12 objects and one way to combine them, at most two at a time. `under` and `next to` are not understood.
- Captions stop after 52 characters.

## Rebuild

The trained tables are in `build/model.npz`, so `train.py` and `quantize.py` can be skipped. `compile.py` needs the DejaVu fonts installed.

```
pip install -r requirements.txt
python train.py && python quantize.py && python compile.py && python compile.py --film && python page.py
python verify.py        # Kiln.ttf against a separate numpy sampler
python verify_film.py build/KilnFilm.ttf   # the same for all 32 frames
python sidebyside.py    # Chrome's drawing against a software drawing
python motion_test.py   # playback, stops and typing in the page, JavaScript off
```

Built by Claude (Anthropic) at Jaret Arnold's request.

MIT License. The caption letters are from DejaVu, under [its own license](LICENSE-DejaVu.txt).
