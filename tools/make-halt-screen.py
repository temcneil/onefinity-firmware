#!/usr/bin/env python3
# Renders the "Safe to turn off the power" panel shown on the controller's
# screen after a shutdown, in the framebuffer pixel formats the Pi uses.
# Output: scripts/halt-screen/panel-<format>.z (zlib-compressed raw rows),
# plus panel.png for checking. Needs Pillow and the Inter font (build machine only).
import sys, zlib, os
from PIL import Image, ImageDraw, ImageFont

W, H = 1000, 420
BG = (28, 27, 34)
OUT = sys.argv[1] if len(sys.argv) > 1 else 'scripts/halt-screen'
FONT = '/usr/share/fonts/opentype/inter/Inter-%s.otf'

img = Image.new('RGB', (W, H), BG)
d = ImageDraw.Draw(img)
big = ImageFont.truetype(FONT % 'SemiBold', 58)
mid = ImageFont.truetype(FONT % 'Regular', 28)

# green circle with a check mark
cx, cy, r = W // 2, 95, 62
d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(76, 175, 80))
d.line([(cx - 30, cy + 2), (cx - 8, cy + 26), (cx + 34, cy - 24)], fill=(255, 255, 255), width=14, joint='curve')

def center(y, text, font, fill):
    w = d.textlength(text, font=font)
    d.text(((W - w) / 2, y), text, font=font, fill=fill)

center(185, 'Safe to turn off the power', big, (255, 255, 255))
center(275, 'The controller has shut down.', mid, (200, 198, 210))
center(318, 'Turn it off at the power switch. To start again,', mid, (200, 198, 210))
center(356, 'turn the power off, then back on.', mid, (200, 198, 210))

os.makedirs(OUT, exist_ok=True)
img.save(os.path.join(OUT, 'panel.png'))
px = img.load()

def pack(fmt):
    out = bytearray()
    for y in range(H):
        for x in range(W):
            r, g, b = px[x, y]
            if fmt == 'bgrx32': out += bytes((b, g, r, 0))
            elif fmt == 'rgbx32': out += bytes((r, g, b, 0))
            else:
                v = ((r >> 3) << 11 | (g >> 2) << 5 | (b >> 3)) if fmt == 'rgb565' \
                    else ((b >> 3) << 11 | (g >> 2) << 5 | (r >> 3))
                out += bytes((v & 0xff, v >> 8))
    return bytes(out)

for fmt in ('bgrx32', 'rgbx32', 'rgb565', 'bgr565'):
    with open(os.path.join(OUT, 'panel-%s.z' % fmt), 'wb') as f:
        f.write(zlib.compress(pack(fmt), 9))
with open(os.path.join(OUT, 'panel.size'), 'w') as f: f.write('%d %d %d %d %d\n' % ((W, H) + BG))
