#!/usr/bin/env python3
"""Draws the boot splash (scripts/splash/splash.png) in the touchscreen's look.

Uses Onefinity's own logo from the stock firmware, with its grey lettering
lightened so it reads on the dark background. Run by hand when the design
changes (needs Pillow, plus Inter as TTF: see --font); the PNG is committed.
"""
import argparse
from PIL import Image, ImageDraw, ImageFont

BG = (0x1c, 0x1a, 0x22)
TEXT = (0xec, 0xe9, 0xf2)
MUTED = (0xa8, 0xa3, 0xb3)
LINE = (0x4a, 0x45, 0x55)

ap = argparse.ArgumentParser()
ap.add_argument('--logo', default='src/resources/images/onefinity_logo.png')
ap.add_argument('--font', default='/tmp/inter-400.ttf')
ap.add_argument('--bold', default='/tmp/inter-600.ttf')
ap.add_argument('--out', default='scripts/splash/splash.png')
ap.add_argument('--size', default='1366x768')
a = ap.parse_args()
W, H = [int(v) for v in a.size.split('x')]

logo = Image.open(a.logo).convert('RGBA')
px = logo.load()
for y in range(logo.height):
    for x in range(logo.width):
        r, g, b, al = px[x, y]
        if al and abs(r - g) < 12 and abs(g - b) < 12 and r < 140:  # grey lettering
            px[x, y] = TEXT + (al,)
lw = int(W * 0.56)
logo = logo.resize((lw, int(logo.height * lw / logo.width)), Image.LANCZOS)

img = Image.new('RGB', (W, H), BG)
d = ImageDraw.Draw(img)
ly = int(H * 0.30)
img.paste(logo, ((W - lw) // 2, ly), logo)

def centred(text, y, font, fill):
    w = d.textlength(text, font=font)
    d.text(((W - w) / 2, y), text, font=font, fill=fill)

y = ly + logo.height + 46
d.line([(W / 2 - 60, y), (W / 2 + 60, y)], fill=LINE, width=2)
centred('Starting up\u2026', y + 26, ImageFont.truetype(a.bold, 26), TEXT)
centred('Unofficial build. Not made or supported by Onefinity.', H - 54,
        ImageFont.truetype(a.font, 17), MUTED)
img.save(a.out, optimize=True)
print('wrote', a.out)
