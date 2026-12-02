"""Engrave the ambassadors' names into the white marble wall photo.

    python3 tools/name_wall/make_name_wall.py

Writes assets/amb_wall_<lang>.webp for every language below. The names are the same everywhere;
only the gold line at the bottom is translated. To add or fix a name, edit NAMES and run it again.
wall_clean.png is Martin's wall photo with the old symbols removed.
"""
import os
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
NAMES = ['Martin Siladi', 'Patricia Straková', 'Barbora', 'Robert Gaso', 'Simona Anka', 'Maria Toma',
         'Zuzana Bože', 'Karol Pitner', 'Katarína Havlíková', 'Monika Fabry']
HEAD = 'MILUJ · BALI'
GOLD = {'sk': 'Tu môže byť vaše meno', 'en': 'Your name could be here', 'es': 'Aquí puede estar tu nombre'}

# the wall plane: vanishing point far left on the horizon; this quad is where the old symbols were
QUAD = np.float32([[460, 335], [1290, 25], [1290, 1589], [460, 1170]])   # tl, tr, br, bl in the photo
PW, PH = 1400, 1290                                                         # the same area, seen flat
SS = 3                                                                      # supersampling for clean edges


def plane_layers(gold_text):
    """two masks drawn flat: the engraved names and the gilded line"""
    W, H = PW * SS, PH * SS
    names, gold = Image.new('L', (W, H), 0), Image.new('L', (W, H), 0)
    dn, dg = ImageDraw.Draw(names), ImageDraw.Draw(gold)
    bold = lambda s: ImageFont.truetype(os.path.join(HERE, 'CG-700-normal.ttf'), s * SS)
    ital = lambda s: ImageFont.truetype(os.path.join(HERE, 'CG-600-italic.ttf'), s * SS)

    def line(d, y, text, font, spacing=0):
        chars = list(text)
        widths = [font.getlength(c) + spacing * SS for c in chars]
        x = (W - (sum(widths) - spacing * SS)) / 2
        for c, cw in zip(chars, widths):
            d.text((x, y * SS), c, font=font, fill=255)
            x += cw

    y = 40
    line(dn, y, HEAD, bold(44), spacing=16); y += 112
    f = bold(72)
    for n in NAMES:
        line(dn, y, n.upper(), f, spacing=6); y += 90
    line(dn, y + 2, '·   ·   ·', bold(64)); y += 112
    line(dg, y, gold_text, ital(104))
    from PIL import ImageFilter
    return names.filter(ImageFilter.MaxFilter(5)), gold.filter(ImageFilter.MaxFilter(5))


def warp(mask, size):
    m = np.array(mask, dtype=np.float32) / 255
    src = np.float32([[0, 0], [PW * SS, 0], [PW * SS, PH * SS], [0, PH * SS]])
    H = cv2.getPerspectiveTransform(src, QUAD)
    big = cv2.warpPerspective(m, H, size, flags=cv2.INTER_AREA)
    return np.clip(big, 0, 1)


def shift(a, dx, dy):
    M = np.float32([[1, 0, dx], [0, 1, dy]])
    return cv2.warpAffine(a, M, (a.shape[1], a.shape[0]))


def engrave(wall, names, gold):
    out = wall.astype(np.float32)
    # names: a cut into the stone, shadow on the upper-left edge, warm light on the lower-right edge
    for mask, fill, rim in [(names, np.float32([70, 98, 128]), .55), (gold, None, .0)]:
        mk = cv2.GaussianBlur(mask, (0, 0), .6)
        inner_shadow = np.clip(mk - shift(mk, 2.2, 2.6), 0, 1)
        inner_light = np.clip(mk - shift(mk, -1.6, -1.8), 0, 1)
        if fill is not None:
            out = out * (1 - .7 * mk[..., None]) + fill * (.7 * mk[..., None])
            out = out * (1 - .45 * inner_shadow[..., None])
            out = out + (255 - out) * (.35 * inner_light[..., None])
        else:
            # gilded letters: vertical gold gradient, bright top edge, dark lower edge
            h = out.shape[0]
            ys, xs = np.nonzero(mk > .05)
            y0, y1 = ys.min(), ys.max()
            t = np.clip((np.arange(h, dtype=np.float32) - y0) / max(1, y1 - y0), 0, 1)[:, None, None]
            top, mid, bot = np.float32([120, 210, 245]), np.float32([40, 150, 205]), np.float32([20, 95, 150])   # BGR
            grad = np.where(t < .5, top + (mid - top) * (t / .5), mid + (bot - mid) * ((t - .5) / .5))
            out = out * (1 - mk[..., None] * .95) + grad * (mk[..., None] * .95)
            out = out * (1 - .35 * inner_shadow[..., None])
            out = out + (255 - out) * (.45 * inner_light[..., None])
    return np.clip(out, 0, 255).astype(np.uint8)


if __name__ == '__main__':
    wall = cv2.imread(os.path.join(HERE, 'wall_clean.png'))
    size = (wall.shape[1], wall.shape[0])
    for lang, text in GOLD.items():
        n, g = plane_layers(text)
        img = engrave(wall, warp(n, size), warp(g, size))
        rgb = Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
        out = os.path.join(ROOT, 'assets', f'amb_wall_{lang}.webp')
        rgb.save(out, 'WEBP', quality=80, method=6)
        print(out, os.path.getsize(out) // 1024, 'KB')
