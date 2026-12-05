#!/usr/bin/env python3
"""Add the МВЭ-НС mine fuze and enrich МВП-62 / МВП-62М from the 2017 Perm textbook (catalog 352).

Source: «Инженерные боеприпасы: учебное пособие» (Пономарёв, Анисимов, Синицын, Яренских; Пермь,
ПВИ войск национальной гвардии, 2017, 151 с.), djvu.online/file/ii9D4FABhZCPY. The site serves the
scan page by page, and the pages were read as images — the book has no text layer.

What the book adds beyond the catalog:

* **МВЭ-НС** — an electronic non-removable self-destructing mine fuze for ОЗМ-72, МОН-50 and МОН-90.
  The catalog has no such card at all, so one is created on page 67 with the full «Основные
  тактико-технические характеристики» block and the composition of the set, plus the two-block
  design from page 68.
* **МВП-62 / МВП-62М** — the catalog card carries two rows (122×80 мм). The book gives the arming
  behaviour of МВП-62М: pneumatic long-arming mechanism, the cover acting as a contact target sensor,
  and the transfer to the armed position in 30—300 s. Those rows are added to the existing card and
  the book becomes an explicit source of it.

One discrepancy is recorded rather than smoothed over: the book's section is headed «Взрыватель
МВП-2М», while the text under it and the drawing captions read «МВП-62М». Nothing else on the pages
supports a separate «МВП-2М» device, so no card was created for that index — the heading looks like a
typo in the book, and inventing a card from a heading would put a device into the catalog that no
source describes.

The book also covers ПМН, ПМН-2, ПМН-4, ПОМЗ-2/2М, ОЗМ-72, МОН-50, МОН-90, МОН-100/МОН-200, МУВ and
its executions, МВЭ-72, НВУ-П, МС-3, МС-4, МЛ-7, ТМ-57, ТМ-62, ТМ-89, ТМ-83, МВЧ-62, МВН-80 — all of
which already have cards with tables, so they are left untouched.

МОН-100.1 is left untouched on purpose: the catalog card describes a Ukrainian execution whose
marking, per its own text, is «МОН-100» without the suffix and whose correspondence to «.1» is not
established; filling it with the Soviet МОН-100 figures from this book would move data between
different items, which earlier batches avoided.
"""
import argparse
import io
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build, ROOT  # noqa: F401
from apply_historical_mines_304 import NL, insert_before_notes, table, write_short_report

VERSION = 352
SQLITE_PIN = (3, 45, 1)
DOC = '«Инженерные боеприпасы: учебное пособие» (Пермь, 2017)'
ACCESSED = '2026-12-05'
NEW_ID = 'mve-ns'

H_SECTION = '## Характеристики'

NEW_ROWS = [
    ('Тип', 'минный взрыватель электронный неизвлекаемый самоликвидирующийся'),
    ('Назначение по источнику', 'применение с противопехотными осколочными минами при установке их '
                                'в неизвлекаемое положение и для устройства мин-ловушек'),
    ('Тип мин, с которыми применяется', 'ОЗМ-72, МОН-50, МОН-90'),
    ('Датчик цели', 'обрывной, длиной 40 м'),
    ('Тип датчика', 'инерционный'),
    ('Механизм дальнего взведения', 'электронный'),
    ('Время дальнего взведения', '7,5 или 30 минут'),
    ('Время самоликвидации', 'от 25 до 90 суток'),
    ('Масса взрывателя', '250 г'),
    ('Диаметр / высота', '31 / 90 мм'),
    ('Диапазон применения', 'от −30 до +50 °C'),
    ('Время установки взрывателя', 'до 4 минут'),
    ('Источник питания', '7РЦ53У'),
    ('Гарантийный срок хранения', '10 лет'),
    ('Состав комплекта', 'взрыватель — 1; источник тока (батарея 7РЦ-53У) — 1; запал МД-5М — 1; '
                          'резиновое кольцо для крепления блоков — 2; резистор 1600 Ом — 1 на шесть '
                          'взрывателей; футляр под запал МД-5М — 1'),
    ('Конструкция', 'два блока: исполнительный (БИ) цилиндрической формы и питания (БП) '
                    'прямоугольной формы, соединённые двумя проводами'),
    ('Исполнительный блок', 'инерционный датчик цели (шариковый размыкатель), электронный блок и '
                            'втулка с накольным устройством в пластмассовом корпусе'),
    ('Условие срабатывания', 'попытка снять мину с места установки или извлечь из мины '
                             'исполнительный блок'),
]

NEW_NOTE = ('Характеристики переписаны со страницы 67 %s; описание устройства — со страницы 68. '
            'Инерционный датчик цели выполнен как шариковый размыкатель и срабатывает при попытке '
            'снять мину или извлечь из неё исполнительный блок — поэтому взрыватель и назван '
            'неизвлекаемым. Резистор 1600 Ом поставляется один на шесть взрывателей, а не в каждый '
            'комплект, — это отмечено в строке состава. Время дальнего взведения задаётся двумя '
            'значениями, 7,5 или 30 минут, а срок самоликвидации — диапазоном от 25 до 90 суток; '
            'источник не уточняет, чем определяется выбор внутри диапазона.')

MVP_ROWS = [
    ('Тип', 'взрыватель нажимного действия для неметаллических мин серии ТМ-62'),
    ('Габариты', '122×80 мм'),
    ('Механизм дальнего взведения', 'пневматический'),
    ('Перевод в боевое положение', 'за 30—300 с: при нажатии кнопки кулачок освобождает движок, '
                                   'тот под действием пружины сжимает сильфон и выдавливает воздух '
                                   'через отверстие в диафрагме'),
    ('Контактный датчик цели', 'крышка корпуса с ослабленным сечением, проламывается при наезде '
                              'гусеницы'),
    ('Состав', 'крышка корпуса с детонатором, ударный механизм, пневматический механизм дальнего '
               'взведения, заглушка'),
    ('Тип применяемого детонатора', 'КД М-1'),
    ('Перевод обратно в транспортное положение', 'ключом повернуть кнопку по ходу часовой стрелки с '
                                                 'одновременным подъёмом кнопки вверх'),
]

MVP_NOTE = ('Страницы 130—132 %s добавлены как второй источник карточки. Пособие описывает работу '
            'этого взрывателя подробно, но его раздел озаглавлен «Взрыватель МВП-2М», тогда как текст '
            'под заголовком и подписи к рисункам 87 и 88 читаются как «МВП-62М»; на самом корпусе на '
            'рисунке 87 нанесено «МВП-62М». Отдельного изделия «МВП-2М» эти страницы не описывают, '
            'поэтому карточка для такого индекса не заводилась: заголовок в книге, по-видимому, '
            'опечатка, и создавать изделие из одного заголовка нельзя. Строки таблицы относятся к '
            'МВП-62М.' % DOC)


def main():
    if hasattr(sys.stdout, 'buffer'):
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    if args.apply and data['contentVersion'] not in (VERSION - 1, VERSION):
        raise RuntimeError('Expected catalog %d or %d, got %s'
                           % (VERSION - 1, VERSION, data['contentVersion']))
    cards = {card['id']: card for card in data['cards']}

    # --- новая карточка МВЭ-НС ---
    if NEW_ID in cards or any(c['title'] == 'МВЭ-НС' for c in data['cards']):
        raise RuntimeError('карточка МВЭ-НС уже есть')

    body = NL.join([
        '## Описание', '',
        'МВЭ-НС — минный взрыватель электронный неизвлекаемый самоликвидирующийся. По учебному пособию '
        'предназначен для применения с противопехотными осколочными минами при установке их в '
        'неизвлекаемое положение и для устройства мин-ловушек. Расшифровка индекса в источнике не '
        'приведена: пособие называет взрыватель «электронным неизвлекаемым самоликвидирующимся» и '
        'индекса не раскрывает.', '',
        '## Внешний вид', '',
        'Два блока, соединённые двумя проводами: исполнительный цилиндрической формы и питания '
        'прямоугольной формы. На исполнительном блоке есть заглушка, светодиод, предохранительная чека с '
        'ленточкой для выдёргивания и втулка с накольным устройством; в блоке питания — источник тока и '
        'съёмная крышка, к которой подходит обрывной датчик цели.', '',
        '## Происхождение', '',
        'СССР — по предоставленному учебному пособию 2017 года. Отдельно страна изготовления в тексте '
        'не оговаривается; пособие описывает отечественные инженерные боеприпасы.', '',
        H_SECTION, '', table(NEW_ROWS), '',
        '## Примечания', '', NEW_NOTE,
    ])
    new_card = {
        'rowid': max(c['rowid'] for c in data['cards']) + 1,
        'id': NEW_ID,
        'section': 'AMMUNITION',
        'categoryId': 'mine-fuzes',
        'title': 'МВЭ-НС',
        'summary': 'МВЭ-НС — электронный неизвлекаемый самоликвидирующийся минный взрыватель для '
                   'осколочных мин ОЗМ-72, МОН-50 и МОН-90 с обрывным датчиком цели длиной 40 м и '
                   'самоликвидацией через 25—90 суток.',
        'body': body,
        'thumbnailPath': None,
        'contentStatus': 'source_only',
        'reviewedAt': None,
        'archived': 0,
        'modelStatus': 'source-listed',
        'sourceGrade': 'B',
        'verifiedAt': None,
        'tags': ['МВЭ-НС', 'mve-ns', 'взрыватель', 'неизвлекаемый', 'самоликвидирующийся'],
        'countries': ['su'],
        'images': [],
        'sources': [{
            'id': NEW_ID + '-pvi-2017',
            'title': 'Учебное пособие «Инженерные боеприпасы» (Пермь, 2017), стр. 67—68',
            'url': None,
            'accessedAt': ACCESSED,
        }],
        'searchProjection': 'reader',
    }

    # --- существующая карточка МВП-62 / МВП-62М ---
    mvp = cards.get('ref-v9-mvp62')
    if mvp is None:
        raise RuntimeError('нет карточки ref-v9-mvp62')
    mvp['body'] = insert_before_notes(mvp['body'], [H_SECTION, table(MVP_ROWS),
                                                    '## Примечания', MVP_NOTE])
    source_id = 'ref-v9-mvp62-pvi-2017'
    if not any(s.get('id') == source_id for s in mvp['sources']):
        mvp['sources'].append({
            'id': source_id,
            'title': 'Учебное пособие «Инженерные боеприпасы» (Пермь, 2017), стр. 130—132',
            'url': None,
            'accessedAt': ACCESSED,
        })

    print('новая карточка:', new_card['id'], '| строк:', len(NEW_ROWS))
    print('обогащена карточка:', mvp['id'], '| строк:', len(MVP_ROWS))
    print('намеренно не тронуто: МОН-100.1 (советские данные нельзя переносить на украинское '
          'исполнение), 24 карточки книги, уже имеющие таблицы')

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    data['cards'].append(new_card)
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'newCards': 1, 'enriched': 1, 'shortArticlesLeft': len(short),
              'catalogVersion': VERSION, 'cards': len(data['cards'])}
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
