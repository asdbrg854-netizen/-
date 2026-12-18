#!/usr/bin/env python3
"""Builds the Warzone2100 Mobile launcher icons from the game's own emblem (icons/warzone2100.large.png).

Outputs (under platforms/android/app/src/main):
  res/mipmap-*dpi/ic_launcher.png, ic_launcher_round.png                         legacy icons
  res/mipmap-*dpi/ic_launcher_foreground.png / _background.png / _monochrome.png adaptive layers
  res/mipmap-anydpi-v26/ic_launcher.xml, ic_launcher_round.xml
  ic_launcher-playstore.png                                                      512x512 store icon
Run:  python3 platforms/android/tools/make_icon.py
"""
import os
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, '..', '..', '..'))
MAIN = os.path.join(REPO, 'platforms', 'android', 'app', 'src', 'main')
RES = os.path.join(MAIN, 'res')
EMBLEM = os.path.join(REPO, 'icons', 'warzone2100.large.png')   # the game's official "WZ 2100" emblem
S = 2048                      # working canvas; design units are 0..1024
K = S / 1024.0

# Emblem height in design units. The adaptive layer must keep the artwork inside the ~66dp safe circle
# (circumradius ~ 330 of 1024), the legacy squircle / round icons can use more of the canvas.
EMBLEM_H_ADAPTIVE = 520
EMBLEM_H_LEGACY = 700


def P(v):
    return int(round(v * K))


def lerp(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(len(a)))


def background():
    g = Image.new('RGB', (1, 256))
    for y in range(256):
        g.putpixel((0, y), lerp((44, 74, 108), (8, 16, 28), y / 255.0))
    bg = g.resize((S, S), Image.BILINEAR).convert('RGBA')
    glow = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse([P(180), P(180), P(844), P(844)], fill=(120, 190, 235, 70))
    glow = glow.filter(ImageFilter.GaussianBlur(P(90)))
    return Image.alpha_composite(bg, glow)


def load_emblem():
    if not os.path.exists(EMBLEM):
        raise SystemExit('missing ' + EMBLEM)
    e = Image.open(EMBLEM).convert('RGBA')
    box = e.split()[3].point(lambda v: 255 if v > 12 else 0).getbbox()
    return e.crop(box)


def place(emblem, height_design, mono=False):
    """Centre the emblem on a transparent S x S canvas at the given design height."""
    h = P(height_design)
    w = int(round(emblem.width * h / emblem.height))
    em = emblem.resize((w, h), Image.LANCZOS)
    if mono:
        # keep the bright parts (letters + frame), drop the dark panel, so the shape stays readable when tinted
        lum = em.convert('L')
        alpha = lum.point(lambda v: 255 if v > 165 else 0).filter(ImageFilter.MedianFilter(7)).filter(ImageFilter.GaussianBlur(P(1.2)))
        alpha = Image.composite(alpha, Image.new('L', em.size, 0), em.split()[3])
        em = Image.new('RGBA', em.size, (0, 0, 0, 255))
        em.putalpha(alpha)
    canvas = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    canvas.paste(em, ((S - w) // 2, (S - h) // 2), em)
    return canvas


def with_shadow(layer):
    a = layer.split()[3].filter(ImageFilter.GaussianBlur(P(14)))
    sh = Image.new('RGBA', layer.size, (0, 0, 0, 0))
    sh.putalpha(a.point(lambda v: int(v * 0.6)))
    off = Image.new('RGBA', layer.size, (0, 0, 0, 0))
    off.paste(sh, (0, P(10)))
    return Image.alpha_composite(off, layer)


def down(im, size):
    return im.resize((size, size), Image.LANCZOS)


def mask(size, shape):
    m = Image.new('L', (size * 4, size * 4), 0)
    d = ImageDraw.Draw(m)
    if shape == 'circle':
        d.ellipse([0, 0, size * 4 - 1, size * 4 - 1], fill=255)
    else:
        d.rounded_rectangle([0, 0, size * 4 - 1, size * 4 - 1], radius=int(size * 4 * 0.22), fill=255)
    return m.resize((size, size), Image.LANCZOS)


def main():
    emblem = load_emblem()
    bg = background()
    legacy_full = Image.alpha_composite(bg, with_shadow(place(emblem, EMBLEM_H_LEGACY)))
    fg = with_shadow(place(emblem, EMBLEM_H_ADAPTIVE))
    mono = place(emblem, EMBLEM_H_ADAPTIVE, mono=True)

    legacy = {'mdpi': 48, 'hdpi': 72, 'xhdpi': 96, 'xxhdpi': 144, 'xxxhdpi': 192}
    layers = {'mdpi': 108, 'hdpi': 162, 'xhdpi': 216, 'xxhdpi': 324, 'xxxhdpi': 432}
    for dens, n in legacy.items():
        d_dir = os.path.join(RES, 'mipmap-' + dens)
        os.makedirs(d_dir, exist_ok=True)
        sq = down(legacy_full, n); sq.putalpha(mask(n, 'square')); sq.save(os.path.join(d_dir, 'ic_launcher.png'))
        rd = down(legacy_full, n); rd.putalpha(mask(n, 'circle')); rd.save(os.path.join(d_dir, 'ic_launcher_round.png'))
        m = layers[dens]
        down(bg, m).convert('RGB').save(os.path.join(d_dir, 'ic_launcher_background.png'))
        down(fg, m).save(os.path.join(d_dir, 'ic_launcher_foreground.png'))
        down(mono, m).save(os.path.join(d_dir, 'ic_launcher_monochrome.png'))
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
    store = down(legacy_full, 512)
    store.putalpha(mask(512, 'square'))
    store.save(os.path.join(MAIN, 'ic_launcher-playstore.png'))
    print('icon files written under', MAIN)


if __name__ == '__main__':
    main()
