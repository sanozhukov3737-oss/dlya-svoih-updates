#!/usr/bin/env python3
"""Add a second photograph where the book really shows the same mine from another side (catalog 380).

Start of the «second view» work the user asked for, category by category. This batch covers
`mines-antipersonnel`, and within it the 18 cards whose single image is taken from «Инж. боеприпасы
иностр армий» — the one source in the repository whose pages can be rendered and searched for more.

Every candidate on the cited spread was extracted at native resolution and looked at. Only four
cards hold a second **photograph** of the same item:

| карточка | что добавляется |
| --- | --- |
| `pdf198-school4-smi44` | верхняя часть мины со штатным взрывателем S.Mi.Z.44 — книга сама подписывает этот снимок («на снимке слева показана верхняя часть мины со взрывателем S.Mi.Z. 44»), первый снимок показывает мину со взрывателем S.Mi.Z.35 |
| `mine-audit-v25-us-m26` | вид сверху на крышку, предохранительную скобу и шплинт с кольцом, стр. 70 — текст на этой странице описывает именно приведение в боевое положение |
| `pdf198-school4-be-schu-mi-w1` | исполнение, влитое в бетонную призму, с натяжным взрывателем, стр. 83 — книга описывает этот вариант отдельным абзацем |
| `pdf198-school4-tm-series-yu` | крупный план TM-200 с маркировкой, стр. 308 — первый снимок показывает три мины серии вместе |

Left alone deliberately:

* **Cutaway and installation drawings** (PMR-2A, PMR-2AS, PMR-1, M2, Mk.I/Mk.II, PNM-2, PM-79,
  PPMP-2, MI AP DV 59, TM-100/200/500). They are not photographs of another angle, and the user
  asked for photographs. Whether to include drawings as a second image is a separate decision.
* **A photo of another item on the same spread** — DM11 on the DM28 page, Mk.I next to Mk.II,
  Mine No.5 next to Mk.I, the fuze on the MI AP DV 59 page.
* **The trap this repository already documents.** `Шр-II` and `ПМ-79` share page 276: the Шр-II
  article starts at the bottom of that page, so the photo printed there belongs to Шр-II and not to
  ПМ-79. A naive "page 276 has a second image" rule would have put the wrong mine into the ПМ-79
  card. The comparison of the asset hashes against the candidates confirmed the cards already hold
  the right pictures (distance 0 to their own pages), so nothing is swapped.
"""
import argparse
import json
import sqlite3
import sys

import pymupdf
from PIL import Image

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build
from apply_historical_mines_304 import NL, write_short_report

VERSION = 380
SQLITE_PIN = (3, 45, 1)
BOOK = 'build/sources/pdf/school/Инж. боеприпасы иностр армий.pdf'
SOURCE_LABEL = '«Инж. боеприпасы иностр армий.pdf»'

TAIL = ('Автор отдельного изображения не установлен. Отдельная лицензия не установлена. '
        'Исходная окраска и отметки сохранены; разрешение не увеличено.')

DATA = {
    'pdf198-school4-smi44': {
        'stem': 'school4-smi44-view2', 'xref': 362, 'page': 87,
        'caption': ('S.Mi.44 — второй снимок: верхняя часть мины со штатным взрывателем '
                    'S.Mi.Z.44. %s, PDF-стр. %d. Книга подписывает этот снимок отдельно и '
                    'поясняет, что штатным взрывателем был S.Mi.Z.44, а на первом снимке мина '
                    'показана со взрывателем нажимного действия S.Mi.Z.35. %s'),
    },
    'mine-audit-v25-us-m26': {
        'stem': 'm26-view2', 'xref': 307, 'page': 70,
        'caption': ('M26 — второй снимок: вид сверху на крышку, предохранительную скобу и шплинт '
                    'с вытяжным кольцом. %s, PDF-стр. %d. Другой ракурс того же изделия: на '
                    'первом снимке мина закрыта, здесь видны детали, которыми она приводится в '
                    'боевое положение и снимается с предохранителя. %s'),
    },
    'pdf198-school4-be-schu-mi-w1': {
        'stem': 'beshumi-w1-view2', 'xref': 346, 'page': 83,
        'caption': ('Be.Schü.Mi. W-1 — второй снимок: исполнение, влитое в бетонную призму, с '
                    'взрывателем натяжного действия. %s, PDF-стр. %d. По тексту книги такой '
                    'вариант применялся как осколочный натяжного действия и ставился на '
                    'поверхности земли, когда отрывка лунки была затруднена. %s'),
    },
    'pdf198-school4-tm-series-yu': {
        'stem': 'tm-series-view2', 'xref': 1154, 'page': 308,
        'caption': ('TM-200 — второй снимок: по тексту книги с этим обозначением встречаются '
                    'также просто спрессованные тротиловые шашки на 100, 200 или 500 г, а не '
                    'только пластмассовые контейнеры; здесь показана такая шашка с ввёрнутым '
                    'взрывателем. %s, PDF-стр. %d. Первый снимок показывает три мины серии '
                    'вместе. Маркировка на шашке читается не полностью, поэтому модель '
                    'определена по подписи книги. %s'),
    },
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    cards = {card['id']: card for card in data['cards']}
    missing = [cid for cid in DATA if cid not in cards]
    if missing:
        raise RuntimeError('нет карточек: ' + ', '.join(missing))
    already = [cid for cid in DATA if any(image['id'].endswith('-view2')
                                         for image in cards[cid].get('images', []))]
    if already:
        raise RuntimeError('снимок уже добавлен: ' + ', '.join(already))

    document = pymupdf.open(BOOK)
    for cid, item in DATA.items():
        card = cards[cid]
        pixmap = pymupdf.Pixmap(document, item['xref'])
        if pixmap.n > 3:
            pixmap = pymupdf.Pixmap(pymupdf.csRGB, pixmap)
        raster = Image.frombytes('RGB', (pixmap.width, pixmap.height), pixmap.samples)
        raster.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
        full = ASSETS / f'images/{item["stem"]}.webp'
        thumb = ASSETS / f'thumbs/{item["stem"]}.webp'
        raster.save(full, 'WEBP', quality=92, method=6)
        miniature = raster.copy()
        miniature.thumbnail((256, 256), Image.Resampling.LANCZOS)
        miniature.save(thumb, 'WEBP', quality=86, method=6)
        caption = item['caption'] % (SOURCE_LABEL, item['page'], TAIL)
        if len(caption) > 600:
            raise RuntimeError('подпись слишком длинная: ' + cid)
        card['images'].append({
            'id': '%s-%s' % (cid, item['stem']),
            'localPath': f'images/{item["stem"]}.webp',
            'caption': caption,
            'width': raster.width, 'height': raster.height,
            'position': len(card['images']),
            'thumbnailPath': f'thumbs/{item["stem"]}.webp',
        })
        print('%-30s + %dx%d %s' % (cid, raster.width, raster.height, item['stem']))

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'added': len(DATA), 'catalogVersion': VERSION, 'cards': len(data['cards']),
              'images': sum(len(card.get('images', [])) for card in data['cards']),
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
