#!/usr/bin/env python3
"""Re-render the 55 grenade reconstructions with markings from the drawings and fix colours (catalog 453).

Batch 452 rendered flat colour bodies by silhouette. The user asked for more realistic, detailed
images with the stencilled markings if the drawing has them. This batch re-renders the same 55
`reconstruction-v452-*` images in place (same ids) with:

1. **Markings and grooves copied from the drawing's ink** — the ink strokes inside the silhouette
   (eroded 10 px from the contour) are projected onto the render in a stencil colour. That brings
   the card's own stencils («40MM COMP B PROJ M 381», «CTG 40MM HE M 406», «GRENADE, HAND, FRAG,
   DELAY M26A1», «AMM LOT …») and the rings/bands of the drawing onto the surface.
2. **Better silhouettes** for the wide rounds and ball grenades: the outline is closed by dilating
   the ink 2 px, filling holes and eroding back (batch 452 used flood fill from the border, which
   leaked through gaps where the stencil text touches the outline). This restores the stabilizer
   tube of M19A1 WP and the full bodies of M22/M22A2/M23/M23A1, M918, M47, M30/M62 practice,
   M31 HEAT, M713/M715/M716 that were clipped or blocky before.
3. **Colour rule fixed**: aluminium only for the practice rounds whose own text says «цельным из
   алюминия» (M385, M385A1); M381 and M386 go back to olive; blue for M781, M918, M30 practice;
   M62 practice keeps blue too (its text says «синяя окраска»); dark green for M83 practice.
4. M33 stays geometric (its drawing is struck through by a callout), as in batch 452.

Stencil colour is conditional: light yellow on olive and dark green, white on blue, dark grey on
aluminium. Caption updated: the markings are transferred from the drawing's own stencil and are
conditional; the image is still an illustrative reconstruction, not a photograph or a working
drawing.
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
from apply_historical_mines_304 import NL, write_short_report

ROOT = Path(__file__).resolve().parents[1]
VERSION = 453
SQLITE_PIN = (3, 45, 1)
TODAY = '2026-12-19'
WORK = ROOT / 'build' / 'catalog453-renders'

# карточки, у которых силуэт берётся «заливкой контура с дилатацией» (широкие выстрелы и шаровые гранаты)
FILL = {
    'ordnance-v29-ga-0141', 'ordnance-v29-ga-0142', 'ordnance-v29-ga-0143',  # M713 / M715 / M716
    'ordnance-v29-ga-0145',  # M918
    'ordnance-v29-ga-0149',  # M19A1 WP
    'ordnance-v29-ga-0150', 'ordnance-v29-ga-0151',  # M22 / M22A2
    'ordnance-v29-ga-0152', 'ordnance-v29-ga-0153',  # M23 / M23A1
    'ordnance-v29-ga-0154',  # M31 HEAT
    'ordnance-v29-ga-0164',  # M47
    'ordnance-v29-ga-0189', 'ordnance-v29-ga-0190',  # M30 / M62 practice
}
M33 = 'ordnance-v29-ga-0175'


def direct_full(gray):
    ink = gray < 160
    white = ~ink
    lab, _ = ndimage.label(white)
    border = set(lab[0, :]) | set(lab[-1, :]) | set(lab[:, 0]) | set(lab[:, -1])
    border.discard(0)
    bg = np.isin(lab, list(border))
    solid = ~bg
    l2, n2 = ndimage.label(solid)
    s2 = ndimage.sum(solid, l2, range(1, n2 + 1))
    solid = l2 == int(np.argmax(s2)) + 1
    solid = ndimage.binary_fill_holes(solid)
    solid = ndimage.binary_opening(solid, structure=np.ones((5, 5)))
    solid = ndimage.binary_closing(solid, structure=np.ones((25, 1)))
    solid = ndimage.binary_closing(solid, structure=np.ones((1, 25)))
    l3, n3 = ndimage.label(solid)
    s3 = ndimage.sum(solid, l3, range(1, n3 + 1))
    if n3:
        solid = np.isin(l3, [i + 1 for i in range(n3) if s3[i] >= s3.max() * 0.2])
    return ndimage.binary_fill_holes(solid)


def fill_full(gray, k=2, op=7):
    ink = gray < 160
    d = ndimage.binary_dilation(ink, iterations=k)
    f = ndimage.binary_fill_holes(d)
    o = ndimage.binary_erosion(f, iterations=k)
    o = ndimage.binary_opening(o, structure=np.ones((op, op)))
    l, n = ndimage.label(o)
    s = ndimage.sum(o, l, range(1, n + 1))
    if n:
        mx = s.max()
        o = np.isin(l, [i + 1 for i in range(n) if s[i] >= mx * 0.3])
    o = ndimage.binary_closing(o, structure=np.ones((9, 9)))
    return ndimage.binary_fill_holes(o)


def orient(mask, ink):
    h, w = mask.shape
    if w > h:
        mask, ink = np.rot90(mask, 1).copy(), np.rot90(ink, 1).copy()
    top = mask[:len(mask) // 4].sum()
    bot = mask[-len(mask) // 4:].sum()
    if top > bot:
        mask, ink = np.rot90(mask, 2).copy(), np.rot90(ink, 2).copy()
    return mask, ink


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


def compose(mask, rgb, ink, stencil_colour, canvas=1024, pad=0.11):
    H, W = mask.shape
    target = int(canvas * (1 - 2 * pad))
    scale = min(target / W, target / H)
    nh, nw = max(1, int(H * scale)), max(1, int(W * scale))
    img = Image.fromarray((rgb * 255).astype('uint8')).resize((nw, nh), Image.Resampling.LANCZOS)
    m = Image.fromarray((mask * 255).astype('uint8')).resize((nw, nh), Image.Resampling.LANCZOS)
    t = Image.fromarray((ink * 255).astype('uint8')).resize((nw, nh), Image.Resampling.LANCZOS)
    grad = np.linspace(0, 1, canvas)[:, None, None]
    top = np.array([0.875, 0.875, 0.865]); bot = np.array([0.785, 0.785, 0.775])
    bg = np.broadcast_to(top[None, None, :] * (1 - grad) + bot[None, None, :] * grad,
                         (canvas, canvas, 3))
    out = Image.fromarray((bg * 255).astype('uint8'))
    x0 = (canvas - nw) // 2; y0 = (canvas - nh) // 2
    shadow = Image.new('L', (canvas, canvas), 0)
    sh = m.resize((max(1, int(nw * 1.12)), max(1, int(nh * 0.055))))
    shadow.paste(sh, (x0 - int(nw * 0.06), y0 + nh - int(nh * 0.018)))
    shadow = shadow.filter(ImageFilter.GaussianBlur(20))
    dark = Image.new('RGB', (canvas, canvas), (70, 70, 70))
    out = Image.composite(dark, out, shadow.point(lambda v: int(v * 0.42)))
    out.paste(img, (x0, y0), m)
    stencil = Image.new('RGB', (nw, nh), stencil_colour)
    out.paste(stencil, (x0, y0), t.point(lambda v: int(v * 0.85)))
    return out


def mask_m33(size=480):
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


def colour_for(card):
    text = (card.get('summary', '') + ' ' + card['body'][:700]).lower()
    if 'цельным из алюминия' in text:
        return (198, 198, 194), 0.75, (45, 45, 45)
    if 'синяя окраска' in text or 'синее' in text or 'синий корпус' in text:
        return (72, 98, 138), 0.1, (235, 235, 230)
    if 'тёмно-зелёный корпус' in text:
        return (60, 80, 58), 0.1, (225, 215, 150)
    return (95, 100, 70), 0.15, (225, 215, 150)


def render_card(card):
    if card['id'] == M33:
        mask = mask_m33()
        ink = np.zeros_like(mask)
    else:
        path = ASSETS / card['images'][1]['localPath']
        gray = np.array(Image.open(path).convert('L'))
        ink = gray < 160
        full = fill_full(gray) if card['id'] in FILL else direct_full(gray)
        ys, xs = np.where(full)
        crop = (slice(ys.min(), ys.max() + 1), slice(xs.min(), xs.max() + 1))
        mask = full[crop]
        ink = ink[crop]
        mask, ink = orient(mask, ink)
    inner = ndimage.binary_erosion(mask, iterations=10)
    ink = ink & inner
    r, cx = profiles(mask)
    h = lathe(mask, r, cx)
    colour, metal, stencil = colour_for(card)
    rgb = shade(mask, h, colour, metal)
    return compose(mask, rgb, ink, stencil)


def caption(card):
    return (f"{card['title']} — иллюстративная реконструкция наружного вида по наружному рисунку, "
            f"размерам и нанесённым на чертеже надписям. Не фотография и не рабочий чертёж; "
            f"надписи перенесены с чертежа, цвет и сте́нсиль условны.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    targets = [c for c in data['cards']
               if any(i['id'].startswith('reconstruction-v452-') for i in c['images'])]

    WORK.mkdir(parents=True, exist_ok=True)
    rendered = []
    for card in targets:
        img = render_card(card)
        out = WORK / (card['id'] + '.png')
        img.save(out)
        rendered.append((card, out))
    print('рендеров:', len(rendered))
    if not args.apply:
        print(NL + 'сухой прогон: изображения в build/catalog453-renders, каталог не изменён')
        return 0

    for card, out in rendered:
        image = next(i for i in card['images'] if i['id'].startswith('reconstruction-v452-'))
        raster = Image.open(out).convert('RGB')
        raster.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
        full = ASSETS / image['localPath']
        thumb = ASSETS / image['thumbnailPath']
        raster.save(full, 'WEBP', quality=88, method=6)
        miniature = raster.copy()
        miniature.thumbnail((256, 256), Image.Resampling.LANCZOS)
        miniature.save(thumb, 'WEBP', quality=84, method=6)
        image['caption'] = caption(card)
        image['width'] = raster.width
        image['height'] = raster.height
        card['verifiedAt'] = TODAY

    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'updated': len(rendered), 'catalogVersion': VERSION, 'cards': len(data['cards']),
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
