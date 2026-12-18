#!/usr/bin/env python3
"""Generates the Warzone2100 Mobile launcher icon (original artwork, drawn with Pillow).

Outputs (under platforms/android/app/src/main):
  res/mipmap-*dpi/ic_launcher.png, ic_launcher_round.png      legacy icons
  res/mipmap-*dpi/ic_launcher_foreground.png / _background.png / _monochrome.png   adaptive layers
  res/mipmap-anydpi-v26/ic_launcher.xml, ic_launcher_round.xml
  ic_launcher-playstore.png                                    512x512 store icon
Run:  python3 platforms/android/tools/make_icon.py
"""
import os
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
MAIN = os.path.normpath(os.path.join(HERE, '..', 'app', 'src', 'main'))
RES = os.path.join(MAIN, 'res')
S = 2048           # working canvas (supersampled), design coordinates are 0..1024
K = S / 1024.0

def P(v): return int(round(v * K))

def lerp(a, b, t): return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(len(a)))

def gradient(size, c_top, c_bot, diagonal=False):
    g = Image.new('RGB', (1, 256))
    for y in range(256):
        g.putpixel((0, y), lerp(c_top, c_bot, y / 255.0))
    g = g.resize((size, size), Image.BILINEAR)
    if diagonal:
        g = g.rotate(-35, resample=Image.BICUBIC, expand=False)
    return g

def background():
    """Deep navy to steel blue with faint radar rings. Full bleed square."""
    bg = gradient(S, (38, 72, 108), (8, 16, 30)).convert('RGBA')
    ov = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    cx = cy = S // 2
    for r, a in ((150, 46), (260, 38), (370, 30), (480, 22), (590, 16), (700, 10)):
        d.ellipse([cx - P(r), cy - P(r), cx + P(r), cy + P(r)], outline=(120, 200, 230, a), width=P(5))
    # horizon glow behind the tank
    glow = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([P(150), P(600), P(874), P(880)], fill=(255, 140, 20, 70))
    glow = glow.filter(ImageFilter.GaussianBlur(P(55)))
    return Image.alpha_composite(Image.alpha_composite(bg, ov), glow)

def tank_shapes(mono=False):
    """Returns (layer, mask_only). Tank facing right + targeting ring, centred, inside the 66% safe zone."""
    layer = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    amber_hi, amber_lo = (255, 200, 60), (255, 112, 10)
    dark = (120, 52, 6)
    ink = (0, 0, 0) if mono else None

    def fill_color(shade):
        return (0, 0, 0, 255) if mono else shade

    # targeting ring with 4 ticks
    ring = (96, 214, 240, 255) if not mono else (0, 0, 0, 255)
    cx, cy, R = 512, 512, 345
    d.ellipse([P(cx - R), P(cy - R), P(cx + R), P(cy + R)], outline=ring, width=P(11))
    for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0)):
        x0, y0 = cx + dx * (R - 34), cy + dy * (R - 34)
        x1, y1 = cx + dx * (R + 26), cy + dy * (R + 26)
        d.line([P(x0), P(y0), P(x1), P(y1)], fill=ring, width=P(13))

    # tank body (design drawn around centre, shifted slightly down)
    ox, oy, sc = 512, 538, 0.92
    def T(x, y): return (P(ox + (x - 512) * sc), P(oy + (y - 512) * sc))
    def poly(pts, shade): d.polygon([T(*p) for p in pts], fill=fill_color(shade))
    def rrect(x0, y0, x1, y1, r, shade):
        a, b = T(x0, y0), T(x1, y1)
        d.rounded_rectangle([a[0], a[1], b[0], b[1]], radius=int(P(r) * sc), fill=fill_color(shade))
    def circle(x, y, r, shade):
        a, b = T(x - r, y - r), T(x + r, y + r)
        d.ellipse([a[0], a[1], b[0], b[1]], fill=fill_color(shade))

    # barrel + muzzle brake
    rrect(590, 478, 868, 512, 10, amber_hi)
    rrect(846, 466, 884, 524, 8, amber_lo)
    # turret
    poly([(398, 548), (426, 458), (470, 430), (596, 430), (640, 460), (668, 548)], amber_hi)
    # hull
    poly([(238, 618), (292, 548), (736, 548), (792, 618)], amber_lo)
    # hull top highlight
    if not mono:
        poly([(300, 560), (330, 548), (736, 548), (748, 560)], amber_hi)
    # tracks
    rrect(214, 598, 810, 716, 58, dark if not mono else (0, 0, 0))
    # road wheels (drawn as punch-outs so tracks read as tracks)
    for i in range(5):
        circle(290 + i * 111, 657, 38, amber_hi if not mono else (0, 0, 0))
        if not mono:
            circle(290 + i * 111, 657, 15, dark)
    # hatch
    circle(540, 436, 16, amber_lo)
    return layer

def white_shadow(layer):
    """Soft dark drop shadow so the amber reads on any background."""
    a = layer.split()[3].filter(ImageFilter.GaussianBlur(P(14)))
    sh = Image.new('RGBA', layer.size, (0, 0, 0, 0))
    sh.putalpha(a.point(lambda v: int(v * 0.55)))
    off = Image.new('RGBA', layer.size, (0, 0, 0, 0))
    off.paste(sh, (0, P(10)))
    return Image.alpha_composite(off, layer)

def down(im, size): return im.resize((size, size), Image.LANCZOS)

def squircle_mask(size, radius_frac=0.22):
    m = Image.new('L', (size * 4, size * 4), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, size * 4 - 1, size * 4 - 1], radius=int(size * 4 * radius_frac), fill=255)
    return m.resize((size, size), Image.LANCZOS)

def circle_mask(size):
    m = Image.new('L', (size * 4, size * 4), 0)
    ImageDraw.Draw(m).ellipse([0, 0, size * 4 - 1, size * 4 - 1], fill=255)
    return m.resize((size, size), Image.LANCZOS)

def main():
    bg = background()
    fg = white_shadow(tank_shapes())
    mono = tank_shapes(mono=True)
    full = Image.alpha_composite(bg, fg)

    legacy = {'mdpi': 48, 'hdpi': 72, 'xhdpi': 96, 'xxhdpi': 144, 'xxxhdpi': 192}
    layers = {'mdpi': 108, 'hdpi': 162, 'xhdpi': 216, 'xxhdpi': 324, 'xxxhdpi': 432}
    for dens in legacy:
        d_dir = os.path.join(RES, f'mipmap-{dens}')
        os.makedirs(d_dir, exist_ok=True)
        n = legacy[dens]
        sq = down(full, n); sq.putalpha(squircle_mask(n)); sq.save(os.path.join(d_dir, 'ic_launcher.png'))
        rd = down(full, n); rd.putalpha(circle_mask(n)); rd.save(os.path.join(d_dir, 'ic_launcher_round.png'))
        m = layers[dens]
        # adaptive layers are 108dp; the visible (safe) area is the centre 72dp, so scale the 1024 design
        # (whose artwork lives in the middle ~66%) into the middle 66% of the layer.
        def adaptive(src, bgmode=False):
            canvas = Image.new('RGBA', (S, S), (0, 0, 0, 0)) if not bgmode else None
            if bgmode:
                return down(src, m)
            inner = int(S * 0.84)
            small = src.resize((inner, inner), Image.LANCZOS)
            off = (S - inner) // 2
            canvas.paste(small, (off, off), small)
            return down(canvas, m)
        adaptive(bg, True).convert('RGB').save(os.path.join(d_dir, 'ic_launcher_background.png'))
        adaptive(fg).save(os.path.join(d_dir, 'ic_launcher_foreground.png'))
        adaptive(mono).save(os.path.join(d_dir, 'ic_launcher_monochrome.png'))
    any_dir = os.path.join(RES, 'mipmap-anydpi-v26')
    os.makedirs(any_dir, exist_ok=True)
    xml = '''<?xml version="1.0" encoding="utf-8"?>
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@mipmap/ic_launcher_background" />
    <foreground android:drawable="@mipmap/ic_launcher_foreground" />
    <monochrome android:drawable="@mipmap/ic_launcher_monochrome" />
</adaptive-icon>
'''
    for name in ('ic_launcher.xml', 'ic_launcher_round.xml'):
        open(os.path.join(any_dir, name), 'w', encoding='utf-8').write(xml)
    store = down(full, 512); store.putalpha(squircle_mask(512)); store.save(os.path.join(MAIN, 'ic_launcher-playstore.png'))
    print('icon files written under', MAIN)

if __name__ == '__main__':
    main()
