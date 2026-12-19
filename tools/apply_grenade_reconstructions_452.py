#!/usr/bin/env python3
"""Render our own colour illustrative reconstructions for the 55 black-and-white grenade drawings (catalog 452).

In the «Гранаты» category 55 cards have only a black-and-white outline drawing from TM 43-0001-28
(the 56th, M433, already has a colour photo). The user asked to make our own colour "photo-like"
renderings instead of mere line drawings — without copying the original drawing or claiming the
colours reproduce authentic paint.

The renderer builds a solid of revolution from the outline's silhouette:

1. the drawing's lines are thresholded and the object region is flood-filled from the image border
   (outside = background), giving a mask; small morphological opening removes thin dimension lines;
2. morphological closing joins narrow gaps (some drawings have hatched bands), the largest
   components are kept;
3. for each row the silhouette gives a radius about the vertical axis, the height field is
   `sqrt(r^2 - x^2)` — the same as a lathe-turned object;
4. a simple 3D shading model (key light top-left, soft fill, slight specular and rim light) paints
   it in a conditional matte material colour (olive drab by default; blue for cards whose own text
   says the standard finish is blue; light aluminium for the solid-aluminium practice rounds);
5. the result is placed on a neutral studio background with a soft shadow, 1024×1024.

The reconstruction is added as position 0 (thumbnail); the source drawing stays at position 1.
Each caption says the image is an illustrative reconstruction, not a photograph and not a working
drawing; markings and stamps are not reproduced; the colour is conditional.

No internet request is made, nothing is copied from the drawings except the silhouette shape; the
source licence of the drawing (US Army, public domain) is already recorded in its own caption.
"""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, PARA, write_short_report

ROOT = Path(__file__).resolve().parents[1]
VERSION = 452
SQLITE_PIN = (3, 45, 1)
TODAY = '2026-12-19'
WORK = ROOT / 'build/catalog452-renders'

OLIVE = (95, 100, 70)
DARK_GREEN = (72, 82, 58)
BLUE = (72, 98, 138)
ALUMINIUM = (198, 198, 194)

# карточки, где силуэт с чертежа простой выборкой разорван (размерные линии, штриховка)
FALLBACK = {
    'ordnance-v29-ga-0141',  # M713
    'ordnance-v29-ga-0142',  # M715
    'ordnance-v29-ga-0143',  # M716
    'ordnance-v29-ga-0150',  # M22
    'ordnance-v29-ga-0151',  # M22A2
    'ordnance-v29-ga-0164',  # M47
    'ordnance-v29-ga-0175',  # M33
}

# переворот силуэта после ориентации (нос должен смотреть вверх)
FLIP = {
    'ordnance-v29-ga-0141',
    'ordnance-v29-ga-0142',
    'ordnance-v29-ga-0143',
}


def mask_direct(path, op=5):
    a = np.array(Image.open(path).convert('L'))
    ink = a < 160
    w = ~ink
    lab, _ = ndimage.label(w)
    border = set(lab[0, :]) | set(lab[-1, :]) | set(lab[:, 0]) | set(lab[:, -1])
    border.discard(0)
    bg = np.isin(lab, list(border))
    solid = ~bg
    l2, n2 = ndimage.label(solid)
    s2 = ndimage.sum(solid, l2, range(1, n2 + 1))
    solid = l2 == int(np.argmax(s2)) + 1
    solid = ndimage.binary_fill_holes(solid)
    solid = ndimage.binary_opening(solid, structure=np.ones((op, op)))
    solid = ndimage.binary_closing(solid, structure=np.ones((25, 1)))
    solid = ndimage.binary_closing(solid, structure=np.ones((1, 25)))
    l3, n3 = ndimage.label(solid)
    s3 = ndimage.sum(solid, l3, range(1, n3 + 1))
    if n3:
        solid = np.isin(l3, [i + 1 for i in range(n3) if s3[i] >= s3.max() * 0.2])
    solid = ndimage.binary_fill_holes(solid)
    ys, xs = np.where(solid)
    return solid[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def mask_dilated(path, k=3, op=11):
    a = np.array(Image.open(path).convert('L'))
    ink = a < 160
    dil = ndimage.binary_dilation(ink, iterations=k)
    w = ~dil
    lab, _ = ndimage.label(w)
    border = set(lab[0, :]) | set(lab[-1, :]) | set(lab[:, 0]) | set(lab[:, -1])
    border.discard(0)
    bg = np.isin(lab, list(border))
    solid = ~bg
    solid = ndimage.binary_erosion(solid, iterations=k)
    solid = ndimage.binary_opening(solid, structure=np.ones((op, op)))
    l2, n2 = ndimage.label(solid)
    s2 = ndimage.sum(solid, l2, range(1, n2 + 1))
    if n2:
        solid = np.isin(l2, [i + 1 for i in range(n2) if s2[i] >= s2.max() * 0.02])
    solid = ndimage.binary_fill_holes(solid)
    ys, xs = np.where(solid)
    return solid[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def orient(mask, flip=False):
    h, w = mask.shape
    if w > h:
        mask = np.rot90(mask, 1).copy()
    if flip:
        mask = np.rot90(mask, 2).copy()
    # нос (узкая часть) должен быть сверху
    top = mask[:len(mask) // 4].sum()
    bot = mask[-len(mask) // 4:].sum()
    if top > bot:
        mask = np.rot90(mask, 2).copy()
    return mask


def profiles(mask, sigma=2.0):
    h, w = mask.shape
    r = np.zeros(h)
    cx = np.zeros(h)
    for y in range(h):
        row = np.where(mask[y])[0]
        if len(row) < 2:
            continue
        cx[y] = (row.min() + row.max()) / 2.0
        r[y] = min(row.max() - cx[y], cx[y] - row.min()) + 0.5
    if r.max() == 0:
        return r, cx
    idx = np.arange(h)
    ok = r > 0
    r = np.interp(idx, idx[ok], r[ok])
    cx = np.interp(idx, idx[ok], cx[ok])
    r = np.maximum(ndimage.gaussian_filter1d(r, sigma), 0.6)
    cx = ndimage.gaussian_filter1d(cx, sigma)
    return r, cx


def lathe(mask, r, cx):
    h = np.zeros(mask.shape, dtype=float)
    H, W = mask.shape
    for y in range(H):
        x = np.arange(W) - cx[y]
        sel = np.abs(x) <= r[y]
        h[y, sel] = np.sqrt(np.maximum(0.0, r[y] ** 2 - x[sel] ** 2))
    rest = mask & (h == 0)
    if rest.any():
        d = ndimage.distance_transform_edt(rest)
        cap = 4.0
        h[rest] = np.sqrt(np.maximum(0.0, 1.0 - (1.0 - np.clip(d[rest], 0, cap) / cap) ** 2)) * cap
    return h


def shade(mask, h, colour, metal):
    gy, gx = np.gradient(h)
    n = np.dstack([-gx, -gy, np.ones_like(h)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    L = np.array([-0.45, -0.5, 0.74]); L /= np.linalg.norm(L)
    L2 = np.array([0.6, -0.15, 0.6]); L2 /= np.linalg.norm(L2)
    V = np.array([0, 0, 1.0])
    H = L + V; H /= np.linalg.norm(H)
    diff = np.clip((n * L).sum(axis=2), 0, 1)
    diff2 = np.clip((n * L2).sum(axis=2), 0, 1)
    spec = np.clip((n * H).sum(axis=2), 0, 1) ** (60 if metal > 0.3 else 14)
    base = np.array(colour, dtype=float) / 255.0
    light = 0.30 + 0.58 * diff + 0.16 * diff2
    img = base[None, None, :] * light[:, :, None]
    img += spec[:, :, None] * (0.55 * metal + 0.05) * (0.55 + 0.45 * base[None, None, :])
    rim = np.clip(1 - n[:, :, 2], 0, 1) * 0.22
    img += rim[:, :, None] * base[None, None, :] * 0.35
    return np.clip(img, 0, 1)


def compose(mask, rgb, canvas=1024, pad=0.11):
    H, W = mask.shape
    target = int(canvas * (1 - 2 * pad))
    scale = min(target / W, target / H)
    nh, nw = max(1, int(H * scale)), max(1, int(W * scale))
    img = Image.fromarray((rgb * 255).astype('uint8')).resize((nw, nh), Image.Resampling.LANCZOS)
    m = Image.fromarray((mask * 255).astype('uint8')).resize((nw, nh), Image.Resampling.LANCZOS)
    grad = np.linspace(0, 1, canvas)[:, None, None]
    top = np.array([0.875, 0.875, 0.865]); bot = np.array([0.785, 0.785, 0.775])
    bg = np.broadcast_to(top[None, None, :] * (1 - grad) + bot[None, None, :] * grad, (canvas, canvas, 3))
    out = Image.fromarray((bg * 255).astype('uint8'))
    x0 = (canvas - nw) // 2; y0 = (canvas - nh) // 2
    shadow = Image.new('L', (canvas, canvas), 0)
    sh = m.resize((max(1, int(nw * 1.12)), max(1, int(nh * 0.055))))
    shadow.paste(sh, (x0 - int(nw * 0.06), y0 + nh - int(nh * 0.018)))
    shadow = shadow.filter(ImageFilter.GaussianBlur(20))
    dark = Image.new('RGB', (canvas, canvas), (70, 70, 70))
    out = Image.composite(dark, out, shadow.point(lambda v: int(v * 0.42)))
    out.paste(img, (x0, y0), m)
    return out


def colour_for(card):
    text = (card.get('summary', '') + ' ' + card['body'][:600]).lower()
    if 'цельным из алюминия' in text or 'алюминиевый снаряд' in text:
        return ALUMINIUM, 0.75
    if 'синяя окраска' in text or 'синее' in text or 'синий корпус' in text:
        return BLUE, 0.1
    if 'тёмно-зелёный корпус' in text:
        return DARK_GREEN, 0.1
    return OLIVE, 0.15


def mask_m33(size=480):
    """M33 — сфера с запалом сверху и пробкой снизу; чертёж пересечён выносками, строится по размерам."""
    h = w = size
    yy = np.arange(h)[:, None]
    xx = np.arange(w)[None, :]
    cx = w / 2.0
    d = 63.5 / 89.7 * h
    r = d / 2.0
    ball_top = h - d * 0.95
    mask = (yy < ball_top) & (np.abs(xx - cx) <= 0.20 * d)
    cy = ball_top + r
    mask = mask | (((xx - cx) ** 2 + (yy - cy) ** 2) <= r * r)
    mask = mask | ((yy > h - 0.09 * h) & (np.abs(xx - cx) <= 0.30 * r))
    return mask


def render_card(card):
    if card['id'] == 'ordnance-v29-ga-0175':
        mask = mask_m33()
    else:
        path = str(ASSETS / card['images'][0]['localPath'])
        if card['id'] in FALLBACK:
            mask = mask_dilated(path)
        else:
            mask = mask_direct(path)
        mask = orient(mask, flip=card['id'] in FLIP)
    r, cx = profiles(mask)
    h = lathe(mask, r, cx)
    colour, metal = colour_for(card)
    rgb = shade(mask, h, colour, metal)
    return compose(mask, rgb)


def caption(card):
    return (f"{card['title']} — иллюстративная реконструкция наружного вида по наружному "
            f"рисунку и размерам. Не фотография и не рабочий чертёж; маркировка, надписи и "
            f"клейма не воспроизводятся, цвет условный.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    cards = {card['id']: card for card in data['cards']}
    targets = [c for c in data['cards']
               if c['categoryId'] == 'grenades'
               and all(i['id'].startswith('exterior') for i in c['images'])
               and c['id'] != 'ordnance-v29-ga-0129']

    WORK.mkdir(parents=True, exist_ok=True)
    rendered = []
    for card in targets:
        img = render_card(card)
        out = WORK / (card['id'] + '.png')
        img.save(out)
        rendered.append((card, out))
    print('рендеров:', len(rendered))
    if not args.apply:
        print(NL + 'сухой прогон: изображения в build/catalog452-renders, каталог не изменён')
        return 0

    for card, out in rendered:
        stem = 'reconstruction-v452-' + card['id'].replace('ordnance-v29-', '')
        raster = Image.open(out).convert('RGB')
        raster.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
        full_rel = 'images/%s.webp' % stem
        thumb_rel = 'thumbs/%s.webp' % stem
        full = ASSETS / full_rel
        thumb = ASSETS / thumb_rel
        raster.save(full, 'WEBP', quality=88, method=6)
        miniature = raster.copy()
        miniature.thumbnail((256, 256), Image.Resampling.LANCZOS)
        miniature.save(thumb, 'WEBP', quality=84, method=6)

        for existing in card['images']:
            existing['position'] = existing.get('position', 0) + 1
        card['images'].insert(0, {
            'id': stem,
            'localPath': full_rel,
            'caption': caption(card),
            'width': raster.width,
            'height': raster.height,
            'position': 0,
            'thumbnailPath': thumb_rel,
        })
        card['thumbnailPath'] = thumb_rel
        card['verifiedAt'] = TODAY
        print('%-30s %-30s %dx%d' % (card['id'], stem, raster.width, raster.height))

    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'reconstructions': len(rendered), 'catalogVersion': VERSION,
              'cards': len(data['cards']),
              'images': sum(len(c.get('images') or []) for c in data['cards']),
              'shortArticlesLeft': len(short)}
    if sqlite3.sqlite_version_info > SQLITE_PIN:
        result['database'] = (f'skipped: SQLite {sqlite3.sqlite_version} is newer than the '
                              '3.45.1 pin; run tools/build_database_wsl.sh')
        print(result['database'], file=sys.stderr)
    else:
        result['build'] = build(PRODUCTION_CATALOG, PRODUCTION_DATABASE)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
