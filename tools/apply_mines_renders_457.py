#!/usr/bin/env python3
"""Re-render the ПМА-1А reconstruction with the correct dimensions and fix the card (catalog 457).

Two problems were found together:

1. The card claimed the mine is 246 x 165 x 76 mm. That table in «Инженерные боеприпасы
   иностранных армий» (с. 286) belongs to the previous entry of the same book — the MRUD mine
   (650 ball fragments, 2.2 kg, 24.6 x 16.5 x 7.6 cm); the PMA-1A entry starts below it and has
   no table of its own. Correct PMA-1A data: ERDC/CRREL TR-01-6 (US Army, 2001, Table 1) —
   box-type PVC antipersonnel mine 14.4 x 6.4 x 3.5 cm, 200 g TNT; «Противопехотные мины»
   (с. 5) and weaponland.ru — 140 x 70 x 30 mm, 400 g, 200 g TNT, fuze UPMAH-1.
2. The render followed that wrong 1.49:1 box, so the mine looked square. It is now built from
   144 x 64 x 35 mm (2.25 : 1 : 0.55): lid and recessed base, two longitudinal ribs at z=±0.26
   and two transverse ribs at x=-0.54 and +0.72 forming a frame, four flush corner plugs
   r=0.135 with a ring groove, mould gate on the front face, embossed marking, dust and scratches.

The card edit removes the MRUD table from the ПМА-1А card (MRUD keeps its own), adds the ERDC
dimensions to the specs table and a new source record, and explains the mix-up in the notes.

Image id stays `reconstruction-v454-pmb-1`; caption and source record are unchanged.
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
VERSION = 457
SQLITE_PIN = (3, 45, 1)
TODAY = '2026-12-19'
WORK = ROOT / 'build/catalog457-renders'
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
    """ПМА-1А по ERDC/CRREL TR-01-6: 14.4 x 6.4 x 3.5 cm (2.25 : 1 : 0.55)."""
    HALF_L = 1.125     # 144 мм / 2, масштаб 1 ед = 64 мм
    HALF_W = 0.500     # 64 мм
    THICK = 0.547      # 35 мм
    LID = 0.340        # высота крышки
    BASE = THICK - LID
    TOP = THICK

    def sdf(p):
        lid = sd_round_box(p, np.array([0.0, BASE + LID / 2, 0.0]),
                           np.array([HALF_L, LID / 2, HALF_W]), 0.045)
        base = sd_round_box(p, np.array([0.0, BASE / 2, 0.0]),
                            np.array([HALF_L - 0.045, BASE / 2, HALF_W - 0.045]), 0.040)
        d = np.minimum(lid, base)
        # два продольных ребра (вдоль длинной стороны)
        for z in (-0.26, 0.26):
            d = np.minimum(d, sd_round_box(
                p, np.array([0.01, TOP, z]), np.array([0.89, 0.042, 0.052]), 0.040))
        # два поперечных ребра (вдоль короткой стороны), замыкают рамку
        for x in (-0.54, 0.72):
            d = np.minimum(d, sd_round_box(
                p, np.array([x, TOP, 0.0]), np.array([0.150, 0.042, 0.260]), 0.040))
        # круглые пробки по углам с кольцевой канавкой
        for sx in (-0.88, 0.88):
            for sz in (-0.40, 0.40):
                d = np.minimum(d, sd_cyl(p, np.array([sx, TOP + 0.002, sz]), 0.115, 0.006, axis=1))
                groove = sd_torus(p, np.array([sx, TOP, sz]), 0.115, 0.007, axis=1)
                d = np.maximum(d, -groove)
        # литейное отверстие на передней стенке
        d = np.maximum(d, -sd_cyl(p, np.array([0.55, 0.36, 0.50]), 0.016, 0.02, axis=2))
        return d

    def paint(p):
        x, y, z = p[:, 0], p[:, 1], p[:, 2]
        body = np.array([0.098, 0.099, 0.108])
        col = np.tile(body, (len(p), 1))
        top = y > TOP - 0.02
        for sx in (-0.88, 0.88):
            for sz in (-0.40, 0.40):
                col[top & (((x - sx) ** 2 + (z - sz) ** 2) < 0.115 ** 2)] = body * 1.16
        return col

    def mat(p, n):
        alb = paint(p)
        x, y, z = p[:, 0], p[:, 1], p[:, 2]
        d = fbm(p * 2.6, 3)
        alb = grain_alb(alb, p, 0.06, 0.05)
        side = 1.0 - n[:, 1] ** 2
        dust = np.clip((fbm(p * 2.6 + 5.0, 3) - 0.44) * 2.4, 0, 1) * (0.30 + 0.70 * side)
        alb = alb + dust[:, None] * np.array([0.10, 0.098, 0.094]) * 0.95
        sc = fbm(np.stack([p[:, 0] * 1.4, p[:, 1] * 22.0, p[:, 2] * 22.0], axis=1), 2)
        scratch = np.clip((sc - 0.68) * 8.0, 0, 1) * side
        alb = alb + scratch[:, None] * 0.05
        rough = np.full(len(p), 0.11) + 0.22 * dust + 0.18 * scratch + 0.06 * (d - 0.5)
        metal = np.zeros(len(p))
        return np.clip(alb, 0, 1), np.clip(rough, 0.07, 0.95), metal

    def bump(p):
        y = p[:, 1]
        h = 0.35 * fbm(p * 7.0, 2)
        top = y > TOP - 0.02
        u = p[:, 0] / (2 * HALF_L) + 0.5
        v = p[:, 2] / (2 * HALF_W) + 0.5
        t = sample_tex(TEX, np.clip(u, 0, 1), np.clip(v, 0, 1))
        h = h + top * t * 1.1
        return h

    return Model(sdf, paint, mat, bump, center=(0.0, 0.30, 0.0), radius=1.42, floor_y=-0.004)


CAM = dict(eye=(3.52, 3.66, 3.52), target=(0.0, 0.30, 0.0), fov=30)
STUDIO = dict(bg_top=0.96, bg_bot=0.88, floor_alb=0.93, env_refl=True)


CARD_EDIT_ID = 'eng-pma-1a'
OLD_SECTION_START = '## По справочнику «Инженерные боеприпасы иностранных армий» (Новосибирск, справочный материал)'
OLD_SECTION_END = '## По справочнику «Противопехотные мины»'

NEW_SOURCE = {
    'id': 'eng-pma-1a-erdc-dimensions',
    'title': 'US Army ERDC/CRREL TR-01-6 (Leggett, Cragin, Jenkins, Ranney; 2001), Table 1: '
             'PMA1A — box-type PVC antipersonnel mine, 14.4 × 6.4 × 3.5 cm, 200 g TNT',
    'url': 'https://erdc-library.erdc.dren.mil/server/api/core/bitstreams/'
           '81b728f8-7c72-4ef8-e053-411ac80adeb3/content',
    'accessedAt': TODAY,
}

NOTE_ADD = ('Таблица 24,6 × 16,5 × 7,6 см и 2,2 кг с 650 шариками по «Инженерные боеприпасы '
            'иностранных армий» (с. 286) относится к предыдущему изделию той же книги — мине '
            'МРУД: в книге она напечатана до заголовка «Противопехотная мина ПМА-1А», у самой '
            'ПМА-1А таблицы нет. В карточке MRUD эти значения уже приведены. Размеры ПМА-1А: '
            '14,4 × 6,4 × 3,5 см по ERDC/CRREL TR-01-6 (2001) и 140 × 70 × 30 мм (длина × '
            'ширина × толщина) по «Противопехотные мины» (с. 5) и weaponland.ru.')

SPEC_ROWS = ('| Длина корпуса (ERDC) | 144 мм |' + chr(10)
             + '| Ширина корпуса (ERDC) | 64 мм |' + chr(10)
             + '| Толщина корпуса (ERDC) | 35 мм |' + chr(10))


def edit_card(card):
    body = card['body']
    before = body
    i = body.find(OLD_SECTION_START)
    j = body.find(OLD_SECTION_END)
    if i >= 0 and j > i:
        body = body[:i] + body[j:]
    anchor = '| Масса ВВ (NEQ) | 200 г |' + chr(10)
    if anchor in body and 'Длина корпуса (ERDC)' not in body:
        body = body.replace(anchor, anchor + SPEC_ROWS, 1)
    if 'Таблица 24,6 × 16,5 × 7,6 см' not in body:
        marker = '## Примечания' + chr(10) + chr(10)
        if marker in body:
            body = body.replace(marker, marker + NOTE_ADD + chr(10) + chr(10), 1)
    if body == before:
        raise RuntimeError('правка карточки ПМА-1А не применилась (ожидался текст партии 455/456)')
    card['body'] = body
    if not any(s['id'] == NEW_SOURCE['id'] for s in card['sources']):
        card['sources'].append(dict(NEW_SOURCE))
    card['verifiedAt'] = TODAY


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--reuse', action='store_true',
                        help='не рендерить заново, взять готовый PNG из build/catalog457-renders')
    args = parser.parse_args()

    WORK.mkdir(parents=True, exist_ok=True)
    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    card = next(c for c in data['cards'] if c['id'] == CARD_ID)
    card_text = next(c for c in data['cards'] if c['id'] == CARD_EDIT_ID)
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
        print(NL + 'сухой прогон: PNG в build/catalog457-renders, каталог не изменён')
        return 0

    edit_card(card_text)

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
