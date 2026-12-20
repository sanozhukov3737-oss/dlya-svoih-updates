#!/usr/bin/env python3
"""Re-render the ПМА-1А reconstruction (card pmb-1) to match the reference photo (catalog 456).

The user pointed at the circled PMA-1A pair on the comparison sheet: the batch-455 render did not
look like the reference photograph. The card argues that the top face has a rectangular frame of
four ribs (two longitudinal and two transverse), a flat central field with an embossed marking,
four flush circular corner plugs and a stepped base; the previous render had four parallel thin
bars and raised plugs.

Built from the same renderer as batch 455 (imported from apply_mines_renders_455) with two
additions used only here:
* `env_refl=True` — glossy environment reflection (studio softboxes) so that black bakelite gets
  the highlights seen in the photo;
* a brighter white studio backdrop (`bg_top/bg_bot/floor_alb`) like the product photograph.

Geometry now:
* lid and recessed base with the step; total 246 x 165 x 76 mm in the same units;
* two longitudinal ribs (along the long side, 176 mm) and two transverse ribs (across, 74 mm)
  forming a rectangular frame around the central field;
* four flush circular plugs with a ring groove at the corners; small mould gate on the front face;
* embossed central marking «PMA 1A / YL 6501» as a height field;
* dust smears, scuffs and scratches in albedo/roughness, glossy bakelite roughness ~0.11.

Image id stays `reconstruction-v454-pmb-1`; only the file and its size are replaced.
"""
import argparse
import json
import sqlite3
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, write_short_report
from apply_mines_renders_455 import (Model, render, sd_round_box, sd_cyl, sd_torus,
                                     fbm, grain_alb, sample_tex)

ROOT = Path(__file__).resolve().parents[1]
VERSION = 456
SQLITE_PIN = (3, 45, 1)
TODAY = '2026-12-19'
WORK = ROOT / 'build/catalog456-renders'
SIZE = 1024
SS = 1.5
TOP = 0.770
CARD_ID = 'mine-audit-v25-yu-pmb-1'
IMAGE_ID = 'reconstruction-v454-pmb-1'


def make_tex():
    W = 512
    img = Image.new('L', (W, W), 0)
    d = ImageDraw.Draw(img)
    font = None
    for path in ('C:/Windows/Fonts/arialbd.ttf', 'C:/Windows/Fonts/arial.ttf'):
        try:
            font = ImageFont.truetype(path, 46)
            break
        except Exception:
            pass
    if font is None:
        font = ImageFont.load_default()
    for t, y in (('PMA 1A', 222), ('YL 6501', 292)):
        b = d.textbbox((0, 0), t, font=font)
        d.text(((W - (b[2] - b[0])) / 2 - b[0], y - b[1]), t, font=font, fill=255)
    return np.asarray(img, dtype=np.float32) / 255.0


TEX = make_tex()


def make_pma1a():
    def sdf(p):
        lid = sd_round_box(p, np.array([0.0, 0.535, 0.0]), np.array([1.23, 0.235, 0.825]), 0.060)
        base = sd_round_box(p, np.array([0.0, 0.150, 0.0]), np.array([1.180, 0.150, 0.770]), 0.055)
        d = np.minimum(lid, base)
        # два продольных ребра (вдоль длинной стороны)
        for z in (-0.45, 0.45):
            d = np.minimum(d, sd_round_box(
                p, np.array([0.07, TOP, z]), np.array([0.88, 0.052, 0.072]), 0.048))
        # два поперечных ребра (вдоль короткой стороны) — замыкают рамку
        for x in (-0.63, 0.75):
            d = np.minimum(d, sd_round_box(
                p, np.array([x, TOP, 0.0]), np.array([0.080, 0.052, 0.370]), 0.048))
        # круглые пробки по углам: плоский диск с кольцевой канавкой
        for sx in (-0.96, 0.96):
            for sz in (-0.66, 0.66):
                d = np.minimum(d, sd_cyl(p, np.array([sx, TOP + 0.002, sz]), 0.090, 0.006, axis=1))
                groove = sd_torus(p, np.array([sx, TOP, sz]), 0.090, 0.007, axis=1)
                d = np.maximum(d, -groove)
        # литейное отверстие на передней стенке
        d = np.maximum(d, -sd_cyl(p, np.array([0.60, 0.55, 0.82]), 0.018, 0.02, axis=2))
        return d

    def paint(p):
        x, y, z = p[:, 0], p[:, 1], p[:, 2]
        body = np.array([0.098, 0.099, 0.108])
        col = np.tile(body, (len(p), 1))
        top = y > TOP - 0.02
        for sx in (-0.96, 0.96):
            for sz in (-0.66, 0.66):
                col[top & (((x - sx) ** 2 + (z - sz) ** 2) < 0.090 ** 2)] = body * 1.18
        return col

    def mat(p, n):
        alb = paint(p)
        x, y, z = p[:, 0], p[:, 1], p[:, 2]
        d = fbm(p * 2.4, 3)
        alb = grain_alb(alb, p, 0.06, 0.05)
        side = 1.0 - n[:, 1] ** 2
        # пыльные разводы и затёртости, сильнее на боках
        dust = np.clip((fbm(p * 2.8 + 5.0, 3) - 0.47) * 2.6, 0, 1) * (0.45 + 0.55 * side)
        alb = alb + dust[:, None] * np.array([0.095, 0.093, 0.090]) * 0.80
        # царапины по длинной оси на боках
        sc = fbm(np.stack([p[:, 0] * 1.2, p[:, 1] * 20.0, p[:, 2] * 20.0], axis=1), 2)
        scratch = np.clip((sc - 0.68) * 8.0, 0, 1) * side
        alb = alb + scratch[:, None] * 0.05
        rough = np.full(len(p), 0.11) + 0.22 * dust + 0.18 * scratch + 0.06 * (d - 0.5)
        metal = np.zeros(len(p))
        return np.clip(alb, 0, 1), np.clip(rough, 0.07, 0.95), metal

    def bump(p):
        y = p[:, 1]
        h = 0.35 * fbm(p * 7.0, 2)
        top = y > TOP - 0.02
        u = p[:, 0] / 2.46 + 0.5
        v = p[:, 2] / 1.65 + 0.5
        t = sample_tex(TEX, np.clip(u, 0, 1), np.clip(v, 0, 1))
        h = h + top * t * 1.1
        return h

    return Model(sdf, paint, mat, bump, center=(0.0, 0.42, 0.0), radius=1.85, floor_y=-0.004)


CAM = dict(eye=(2.25, 4.35, 3.55), target=(0.0, 0.32, 0.0), fov=30)
STUDIO = dict(bg_top=0.96, bg_bot=0.88, floor_alb=0.93, env_refl=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--reuse', action='store_true',
                        help='не рендерить заново, взять готовый PNG из build/catalog456-renders')
    args = parser.parse_args()

    WORK.mkdir(parents=True, exist_ok=True)
    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    card = next(c for c in data['cards'] if c['id'] == CARD_ID)
    image = next((i for i in card['images'] if i['id'] == IMAGE_ID), None)
    if image is None:
        raise RuntimeError(f'{CARD_ID}: нет изображения {IMAGE_ID}')

    out = WORK / (IMAGE_ID + '.png')
    if not (args.reuse and out.is_file()):
        t0 = time.time()
        im = render(make_pma1a(), W=SIZE, H=SIZE, ss=SS, **CAM, **STUDIO)
        im.save(out)
        print('рендер:', IMAGE_ID, '%.0fs' % (time.time() - t0))
    if not args.apply:
        print(NL + 'сухой прогон: PNG в build/catalog456-renders, каталог не изменён')
        return 0

    raster = Image.open(out).convert('RGB')
    raster.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
    raster.save(ASSETS / image['localPath'], 'WEBP', quality=90, method=6)
    miniature = raster.copy()
    miniature.thumbnail((256, 256), Image.Resampling.LANCZOS)
    miniature.save(ASSETS / image['thumbnailPath'], 'WEBP', quality=84, method=6)
    image['width'] = raster.width
    image['height'] = raster.height
    card['verifiedAt'] = TODAY

    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'updated': 1, 'catalogVersion': VERSION, 'cards': len(data['cards']),
              'images': sum(len(c['images']) for c in data['cards']),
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
