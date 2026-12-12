#!/usr/bin/env python3
"""Name the model in every KNDS family table and clean up duplicated sections (catalog 378).

The cross-table audit of batch 377 set aside 42 cards as "families", because their tables are
supposed to differ. That was right about the numbers and wrong about readability: in eleven KNDS
cards every table sits under the same heading («## Дополнительные характеристики»), and the rows do
not name a model either. A reader sees nine identical-looking tables of a 105 mm family and cannot
tell which round each belongs to.

**How the models were recovered.** The source page of each card prints its `KEY CHARACTERISTICS` as
a list of models in a fixed order, and the number of models equals the number of tables in the card
in all eleven cases:

| карточка | моделей на странице | таблиц в карточке |
| --- | --- | --- |
| `ordnance-v29-ga-0537` 105 mm TK | 9 | 9 |
| `ordnance-v29-ga-0539` 127 mm L54 | 6 | 6 |
| `ordnance-v29-ga-0540` 20×102 | 3 | 3 |
| `ordnance-v29-ga-0541` 20×139 | 4 | 4 |
| `ordnance-v29-ga-0542` 25×137 | 4 | 4 |
| `ordnance-v29-ga-0543` 30×113 B | 4 | 4 |
| `ordnance-v29-ga-0544` 30×150 | 2 | 2 |
| `ordnance-v29-ga-0545` 30×173 | 5 | 5 |
| `ordnance-v29-ga-0546` 40 mm CTA | 6 | 6 |
| `ordnance-v29-ga-0547` 76 mm L62 | 7 | 7 |
| `ordnance-v29-ga-0548` 90 mm MK8 | 5 | 5 |

The order is not taken on trust: the page prints full figures only for the first model of the list,
and in every card the first table matches those figures exactly (105 mm TK — 990 mm / 18,5 кг /
6,2 кг against `APFSDS-T`; 127 mm — 661 мм / 32 кг against `HE`; 20×139 — 213 мм / 315 г / 120 г
against `HEI`; 90 mm MK8 — 977 мм / 12,5 кг / 3,6 кг against `APFSDS-T`, and so on). That pins the
first row of the mapping; the rest follow the printed order. The cards say this in a note instead of
presenting the mapping as something the page spells out.

Three cards had already named their first table (`SAPHEI`, `APFSDS-T`, `HE-PD`); those names are
kept and completed to the full model designation.

The same batch repairs four cards that carried duplicated sections:

* `ref-v8-za-no69mk1` — «## При обнаружении» twice: my own mistake in batch 376, where the inserted
  block ended with the same heading the card already had;
* `ref-v9-koveshnikov` — three identical triples of «Устройство» and «Характеристики по листу
  плаката», all from sheet 147, plus a sentence printed twice in a row;
* `ordnance-v29-ga-0128` — two archive records merged into one card, so «Описание» and «При
  обнаружении» appear twice; the second set is now marked as the second record;
* `eng-m16-mine-family` — two sections both titled «По справочнику «Противопехотные мины»» with
  different data (120 mm and 130 mm height) and different pages (75 and 73); the page numbers now
  distinguish them;
* `eng-tma-family` — four tables all titled «Дополнительные характеристики», each following its own
  «## Описание TMA-…»; the model name is added to the heading.

`tools/test_card_structure.py` is added so that duplicate identical headings and duplicate identical
paragraphs fail the suite from now on.
"""
import argparse
import json
import re
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, PARA, insert_before_notes, write_short_report

VERSION = 378
SQLITE_PIN = (3, 45, 1)

ORIGIN = 'https://knds.com/en/products/ammunition/'

MODELS = {
    'ordnance-v29-ga-0537': ('105-mm-tk', ['105MM TK APFSDS-T', '105MM TK HE', '105MM TK HEAT-MP-T',
                                           '105MM TK SMK', '105MM TK HEP-T/HEP-IM-T',
                                           '105MM TK HESH-TP-T', '105MM TK HEAT-TP-T',
                                           '105MM TK TPFSDS-T', '105MM TK TPCSDS-T'],
                             '990 мм, 18,5 кг и 6,2 кг'),
    'ordnance-v29-ga-0539': ('127-mm-l54-naval', ['127MM L54 HE', '127MM L54 HE-IM', '127MM L54 PFFC',
                                                  '127MM L54 HE-PFFC-IM', '127MM L54 TP',
                                                  '127MM L54 FNF'], '661 мм и 32 кг'),
    'ordnance-v29-ga-0540': ('20x102-mm', ['20x102MM AP-T', '20x102MM HEI', '20x102MM TP/TP-T'],
                             '168 мм, 272 г и 106 г'),
    'ordnance-v29-ga-0541': ('20x139-mm', ['20x139MM HEI', '20x139MM HEI-T', '20x139MM AP-T',
                                           '20x139MM TP/TP-T'], '213 мм, 315 г, 120 г и 9 г'),
    'ordnance-v29-ga-0542': ('25x137-mm', ['25x137MM APFSDS-T', '25x137MM HEI-T', '25x137MM TPFSDS-T',
                                           '25x137MM TP-T'], '223 мм, 450 г и 130 г'),
    'ordnance-v29-ga-0543': ('30x113-mm-b', ['30x113MM B SAPHEI', '30x113MM B HEI',
                                             '30x113MM B C-UAV / HE-AB', '30x113MM B TP'],
                             '200 мм, 490 г, 275 г и 16 г'),
    'ordnance-v29-ga-0544': ('30x150-mm', ['30x150MM SAPHEI', '30x150MM TP'],
                             '250 мм, 550 г, 275 г и 30 г'),
    'ordnance-v29-ga-0545': ('30x173-mm', ['30x173MM APFSDS-T', '30x173MM HEI-T', '30x173MM MF-ABM',
                                           '30x173MM TPCSDS-T', '30x173MM TP-T'],
                             '290 мм, 530 г и 220 г'),
    'ordnance-v29-ga-0546': ('40-mm-cta', ['40CT APFSDS-T', '40CT GPR-PD-T', '40CT GPR-AB-T',
                                           '40CT A3B', '40CT TP-T', '40CT TPRR-T'],
                             '255 мм, 1 900 г и 550 г'),
    'ordnance-v29-ga-0547': ('76-mm-l62-naval', ['76MM L62 HE-PD', '76MM L62 HE-PROX',
                                                 '76MM L62 HE-PF-IM6-OES', '76MM L62 HE-PFF-IM84',
                                                 '76MM L62 SAP IM345', '76MM L62 TP/TP-T',
                                                 '76MM L62 FNF'], '907 мм, 12,5 кг и 560 г'),
    'ordnance-v29-ga-0548': ('90-mm-mk-8', ['90MM MK8 APFSDS-T', '90MM MK8 HESH-T', '90MM MK8 SMK',
                                            '90MM MK8 HESH-TP-T', '90MM MK8 TPFSDS-T'],
                             '977 мм, 12,5 кг и 3,6 кг'),
}

GENERIC_HEADS = ('## Характеристики', '## Дополнительные характеристики')


def rename_knds(card, slug, models, checked):
    """Разложить таблицы по моделям в порядке страницы изготовителя."""
    blocks = [block for block in card['body'].split(PARA) if block.strip()]
    table_indexes = [i for i, block in enumerate(blocks) if block.lstrip().startswith('|')]
    if len(table_indexes) != len(models):
        raise RuntimeError('%s: таблиц %d, моделей %d'
                           % (card['id'], len(table_indexes), len(models)))
    renamed = []
    for order, index in enumerate(table_indexes):
        heading_at = index - 1
        if heading_at < 0 or not blocks[heading_at].startswith('##'):
            raise RuntimeError('%s: у таблицы %d нет заголовка' % (card['id'], order + 1))
        old = blocks[heading_at]
        prefix = '## Характеристики' if order == 0 else '## Дополнительные характеристики'
        new = '%s — %s' % (prefix, models[order])
        blocks[heading_at] = new
        renamed.append('%s -> %s' % (old.strip('# '), models[order]))
    note = ('Таблицы идут в том же порядке, в каком модели перечислены в разделе '
            '`KEY CHARACTERISTICS` страницы изготовителя (%s%s): %s. Соответствие первой таблицы '
            'первой модели проверено по числам страницы — %s. Для остальных моделей страница '
            'печатает только перечень без отдельных таблиц, поэтому их порядок взят из этого '
            'перечня, а не проверен по собственным строкам.' %
            (ORIGIN, slug, ', '.join(models), checked))
    card['body'] = insert_before_notes(PARA.join(blocks) + NL, [note])
    return renamed


def split_sections(body):
    """[(заголовок, [абзацы])] — по одному элементу на раздел, текст до первого заголовка отдельно."""
    blocks = [block for block in body.split(PARA) if block.strip()]
    sections, current = [], (None, [])
    for block in blocks:
        if block.startswith('##'):
            if current[0] is not None or current[1]:
                sections.append(current)
            current = (block, [])
        else:
            current[1].append(block)
    if current[0] is not None or current[1]:
        sections.append(current)
    return sections


def join_sections(sections):
    blocks = []
    for heading, bodies in sections:
        if heading:
            blocks.append(heading)
        blocks.extend(bodies)
    return PARA.join(blocks) + NL


def drop_duplicate_sections(body):
    """Убрать разделы, целиком повторяющие предыдущий: тот же заголовок и тот же текст."""
    sections = split_sections(body)
    seen, kept, dropped = set(), [], []
    for heading, bodies in sections:
        # признак повтора — тот же заголовок и тот же первый содержательный абзац (обычно таблица);
        # примечание под таблицей может различаться формулировкой, но раздел всё равно дублируется
        signature = (heading, (bodies[0].strip() if bodies else ''))
        if heading and signature in seen:
            dropped.append(heading)
            continue
        if heading:
            seen.add(signature)
        kept.append((heading, bodies))
    return join_sections(kept), dropped


def drop_empty_sections(body):
    sections = split_sections(body)
    kept = [(heading, bodies) for heading, bodies in sections if bodies or not heading]
    return join_sections(kept)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    cards = {c['id']: c for c in data['cards']}

    missing = [cid for cid in MODELS if cid not in cards]
    if missing:
        raise RuntimeError('нет карточек: ' + ', '.join(missing))
    if any(' — ' in heading for card in cards.values()
           for heading in card['body'].split('\n') if heading in GENERIC_HEADS):
        pass

    # --- KNDS: назвать модели в заголовках
    for cid, (slug, models, checked) in MODELS.items():
        card = cards[cid]
        if any(model in card['body'] for model in models[:1]):
            raise RuntimeError('%s уже переименована' % cid)
        renamed = rename_knds(card, slug, models, checked)
        print('%-24s таблиц: %d, первая: %s' % (cid, len(renamed), renamed[0]))

    # --- дубликаты
    no69 = cards['ref-v8-za-no69mk1']
    blocks = [b for b in no69['body'].split(PARA) if b.strip()]
    seen, cleaned = False, []
    for block in blocks:
        if block.startswith('## При обнаружении'):
            if seen:
                continue
            seen = True
        elif seen and not block.startswith('##') and cleaned and cleaned[-1].startswith('## При обнаружении'):
            continue
        cleaned.append(block)
    no69['body'] = drop_empty_sections(PARA.join(cleaned) + NL)
    print('%-24s повтор «При обнаружении» убран' % 'ref-v8-za-no69mk1')

    # Карточки, где один и тот же раздел записан дважды или трижды: запалы с «Сборки Кравченко»,
    # у которых комплект «Устройство» + «Характеристики по листу плаката» повторён копией.
    DUPLICATED = ('ref-v9-koveshnikov', 'pdf198-7-db503c1cf4aa', 'pdf198-7-de8ca9e0f0b6',
                  'pdf198-7-4bf6522611df', 'pdf198-7-52ac585a62f1', 'pdf198-7-4801996e9106')
    for cid in DUPLICATED:
        card = cards.get(cid)
        if card is None:
            continue
        before, dropped = drop_duplicate_sections(card['body'])
        after = drop_empty_sections(before)
        if cid == 'ref-v9-koveshnikov':
            after = after.replace(
                'а не проверка места выпуска.. Лист плаката, на который ссылается карточка, '
                'подписан «Russia» — это атрибуция подборки, а не проверка места выпуска.',
                'а не проверка места выпуска.')
        if dropped or after != card['body']:
            card['body'] = after
            print('%-30s убрано повторных разделов: %d' % (cid, len(dropped)))

    m16 = cards['eng-m16-mine-family']
    m16['body'] = m16['body'].replace(
        '## По справочнику «Противопехотные мины»',
        '## По справочнику «Противопехотные мины», с. 75', 1)
    m16['body'] = m16['body'].replace(
        '## По справочнику «Противопехотные мины»',
        '## По справочнику «Противопехотные мины», с. 73', 1)
    print('%-24s два раздела различены номерами страниц' % 'eng-m16-mine-family')

    tma = cards['eng-tma-family']
    model_order = ['TMA-1A', 'TMA-2A', 'TMA-5', 'TMA-3']
    blocks = [b for b in tma['body'].split(PARA) if b.strip()]
    made = 0
    for index, block in enumerate(blocks):
        if block.startswith('## Дополнительные характеристики') and made < len(model_order):
            blocks[index] = '## Дополнительные характеристики — %s' % model_order[made]
            made += 1
    tma['body'] = PARA.join(blocks) + NL
    print('%-24s разделов названо: %d' % ('eng-tma-family', made))

    # --- ga-0128: вторая исходная запись
    ga = cards['ordnance-v29-ga-0128']
    blocks = [b for b in ga['body'].split(PARA) if b.strip()]
    seen_opisanie, seen_obnaruzhenie, in_second = False, False, False
    for index, block in enumerate(blocks):
        if block.startswith('## Служебные сведения'):
            in_second = True
        if not in_second:
            continue
        if block.startswith('## Описание') and not seen_opisanie:
            blocks[index] = '## Описание (вторая исходная запись)'
            seen_opisanie = True
        elif block.startswith('## При обнаружении') and not seen_obnaruzhenie:
            blocks[index] = '## При обнаружении (вторая исходная запись)'
            seen_obnaruzhenie = True
    if not (seen_opisanie and seen_obnaruzhenie):
        raise RuntimeError('ordnance-v29-ga-0128: не нашёл вторую запись')
    ga['body'] = PARA.join(blocks) + NL
    print('%-24s вторая запись размечена' % 'ordnance-v29-ga-0128')

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'kndsCards': len(MODELS), 'catalogVersion': VERSION,
              'cards': len(data['cards']), 'shortArticlesLeft': len(short)}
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
