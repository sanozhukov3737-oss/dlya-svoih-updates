#!/usr/bin/env python3
"""Fill six ПТМ-У cards from two combat-use instructions (catalog 350).

Batches 347 и 349 left the ПТМ-У line alone: slide 18 of the explosives presentation gives one
common data set for the type while the catalog holds eight execution cards. Two instructions now
arrive that do separate the executions:

* «Інструкція-ПТМ-У-01-ПТМ-УС-05_2026.pdf» — ПТМ-У-01 и ПТМ-УС-05;
* «Інструкція-ПТМ-У-0203-ПТМ-УС-0607_2026.pdf» — ПТМ-У-02, ПТМ-У-03, ПТМ-УС-06, ПТМ-УС-07.

Six cards therefore get a table. ПТМ-У-04 (antitank) and ПТМ-УС-08 (antipersonnel) are not in
either instruction and stay without parameters.

Two things matter about how these figures are written down:

1. The instructions do not distinguish -02 from -03, nor -06 from -07: they name the pair together
   («ПТМ-У-02/03 (ПТМ-УС-06/07)») and print one assembly procedure for it. So the two pairs get the
   same figures per pair, and each card says plainly that the instruction does not separate the
   members of the pair. Inventing a difference would be fabrication; leaving six cards empty when
   the source describes them would be losing what the source says.
2. Neither instruction gives mass, dimensions or explosive mass — only behaviour, assembly and
   safety distances. Those rows are therefore absent, and the card lists what is missing rather than
   filling it from the Soviet ПТМ-3 family, which is a different munition.

The пairs differ in construction, and that is recorded:

* ПТМ-У-01 / ПТМ-УС-05 — «корпус» with a detonation tube (two ЕД-8 or one), a transport rod that is
  unscrewed and handed in, and four quick-mount clips;
* ПТМ-У-02/03 / ПТМ-УС-06/07 — «контейнер» with a detonator set (ЕД-8 plus plug), a silicone plug
  that is removed, and four universal clips.

The instruction for the first pair describes the target as «неброньованої та легкоброньованої
техніки», for the second pair as «неброньованої техніки» — that wording difference is kept.
"""
import argparse
import io
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build, ROOT  # noqa: F401
from apply_historical_mines_304 import NL, insert_before_notes, table, write_short_report

VERSION = 350
SQLITE_PIN = (3, 45, 1)
DOC_A = '«Інструкція-ПТМ-У-01-ПТМ-УС-05_2026.pdf»'
DOC_B = '«Інструкція-ПТМ-У-0203-ПТМ-УС-0607_2026.pdf»'
ACCESSED = '2026-12-05'
H_SECTION = '## Характеристики'

# Rows shared by all four executions described in the instructions.
COMMON = [
    ('Тип по источнику', 'инженерный боеприпас типа ПТМ, противотранспортная мина'),
    ('Принцип действия', 'датчик магнитного поля и акселерометр'),
    ('Условие срабатывания', 'изменение магнитного поля в зоне датчика либо изменение положения '
                             'или перемещение боеприпаса более чем на 20 мм'),
    ('Способ установки', 'система сброса БпЛА, дистанционно управляемый наземный комплекс '
                         'минирования либо вручную'),
    ('Требуемая грузоподъёмность наземного комплекса', 'от 5,0 кг'),
    ('Высота сброса с БпЛА на асфальтированную поверхность', 'не более 50 м'),
    ('Высота сброса с БпЛА на грунт', 'не более 100 м'),
    ('Высота сброса с наземного комплекса', 'не регламентирована'),
    ('Дистанция реагирования на автомат, бронепластины, шлем', '15—30 см'),
    ('Дистанция реагирования на легковой автомобиль и лёгкую бронетехнику', '0,5—1,0 м'),
    ('Дистанция реагирования на тяжёлую бронетехнику', '1,0—1,5 м'),
    ('Безопасная дистанция гарантированного несрабатывания на движение металла', '5 м'),
    ('Дальность поражения элементами корпуса', 'до 400 м'),
    ('Время перевода в боевое дежурство', '10 минут после последнего изменения магнитного поля в '
                                          'зоне датчика'),
    ('Самоликвидация', 'через 60 суток после установки; иной срок, если задан изготовителем, '
                       'указан на корпусе ППТМ'),
    ('Самоликвидация при разряде батареи', 'при остатке ёмкости менее 5%'),
    ('Способ ликвидации неприменённого боеприпаса', 'сброс на твёрдую поверхность или грунт не '
                                                    'ближе 400 м от личного состава с последующим '
                                                    'дистанционным подрывом; ручная разрядка '
                                                    'недопустима'),
]

PAIR_ROWS = {
    'a': [
        ('Конструкция по источнику', 'корпус, детонаторная трубка, подрывник ППТМ, четыре клипсы '
                                     'быстрого монтажа'),
        ('Цель по источнику', 'небронированная и легкобронированная техника, а также личный состав'),
        ('Детонаторная трубка', 'два электродетонатора ЕД-8, соединённые между собой, либо один ЕД-8; '
                                'дополнительного монтажа не требует'),
        ('Транспортный элемент', 'транспортный стержень, который выкручивается из корпуса и сдаётся '
                                 'ответственному за учёт'),
        ('Крепёж', 'четыре клипсы быстрого монтажа в боковые соединительные отверстия корпуса'),
        ('Инициирование', 'штекер детонаторной трубки вставляется до упора в клемму подрывника ППТМ'),
        ('Контроль исправности', 'зелёный индикатор после извлечения внутренней чеки, через 5 секунд — '
                                 'мигание зелёным; жёлтый свет вместо зелёного означает '
                                 'неисправность, применение запрещено'),
    ],
    'b': [
        ('Конструкция по источнику', 'контейнер, электродетонатор (комплект), подрывник ППТМ, четыре '
                                     'универсальные клипсы'),
        ('Цель по источнику', 'небронированная техника и личный состав'),
        ('Электродетонатор (комплект)', 'электродетонатор ЕД-8 со штекером; дополнительного монтажа '
                                        'не требует'),
        ('Транспортный элемент', 'силиконовый корок, который вынимается из корпуса'),
        ('Крепёж', 'четыре универсальные клипсы в боковые соединительные отверстия контейнера'),
        ('Инициирование', 'штекер электродетонатора вставляется до упора в клемму подрывника ППТМ, '
                          'ЕД-8 должен полностью скрыться в канале внутри контейнера'),
        ('Контроль исправности', 'зелёный индикатор после извлечения внутренней чеки, через 5 секунд — '
                                 'мигание зелёным; жёлтый свет вместо зелёного означает '
                                 'неисправность, применение запрещено'),
    ],
}

SPECS = {
    'handbookref-ptm-u-01': ('a', DOC_A, 'ПТМ-У-01', 'ПТМ-У-01 (ПТМ-УС-05)', 'instruction-ptmu01-slide'),
    'handbookref-ptm-us-05': ('a', DOC_A, 'ПТМ-УС-05', 'ПТМ-У-01 (ПТМ-УС-05)', 'instruction-ptmu01-slide'),
    'handbookref-ptm-u-02': ('b', DOC_B, 'ПТМ-У-02/03', 'ПТМ-У-02/03 (ПТМ-УС-06/07)',
                             'instruction-ptmu0203-slide'),
    'handbookref-ptm-u-03': ('b', DOC_B, 'ПТМ-У-02/03', 'ПТМ-У-02/03 (ПТМ-УС-06/07)',
                             'instruction-ptmu0203-slide'),
    'handbookref-ptm-us-06': ('b', DOC_B, 'ПТМ-УС-06/07', 'ПТМ-У-02/03 (ПТМ-УС-06/07)',
                              'instruction-ptmu0203-slide'),
    'handbookref-ptm-us-07': ('b', DOC_B, 'ПТМ-УС-06/07', 'ПТМ-У-02/03 (ПТМ-УС-06/07)',
                              'instruction-ptmu0607-slide'),
}

NOTE_PAIR = {
    'a': 'Инструкция описывает эту пару как «ПТМ-У-01 (ПТМ-УС-05)» и печатает для неё один порядок '
         'сборки, поэтому оба индекса получают здесь одинаковый набор данных. Чем ПТМ-У-01 '
         'отличается от ПТМ-УС-05, инструкция не разъясняет.',
    'b': 'Инструкция описывает четвёрку как «ПТМ-У-02/03 (ПТМ-УС-06/07)» и печатает для неё один '
         'порядок сборки, не разделяя -02 от -03 и -06 от -07. Поэтому набор данных у этих '
         'индексов одинаковый, и придумывать различия между ними нельзя.',
}

NOTE_MISSING = ('Масса боеприпаса, габариты и масса взрывчатого вещества в инструкции не приведены — '
                'она описывает боевое применение, сборку и меры безопасности, а не паспортные '
                'характеристики. Этих строк в таблице нет; переносить их из советской ПТМ-3 или из '
                'мин другого семейства нельзя, это другое изделие.')

NOTE_GROUP = ('По приложению А инструкции для одной позиции рекомендуется групповое минирование из '
              '3—5 боеприпасов, установленных под разными углами к технике противника, а для вывода '
              'из строя колёсной легкобронированной машины требуется поразить 2—4 колеса. Это '
              'рекомендации по применению, а не характеристики изделия.')


def strip_section(body):
    mark = H_SECTION
    while mark in body:
        at = body.find(mark)
        end = body.find(NL + '## ', at + len(mark))
        body = body[:at] + (body[end + 1:] if end > 0 else '')
    return body


def fill(cards, card_id, pair, doc, pair_name, full_name, source_id, missing):
    card = cards.get(card_id)
    if card is None:
        missing.append(card_id)
        return None
    rows = PAIR_ROWS[pair] + COMMON
    note = ('Характеристики переписаны с инструкции по боевому применению %s — той, которая '
            'охватывает %s. ' % (doc, full_name))
    note += NOTE_PAIR[pair] + ' ' + NOTE_MISSING + ' ' + NOTE_GROUP
    blocks = [H_SECTION, table(rows), '## Примечания', note]
    card['body'] = insert_before_notes(strip_section(card['body']), blocks)
    sid = '%s-%s' % (source_id, card_id.replace('handbookref-', ''))
    if not any(s.get('id') == sid for s in card['sources']):
        card['sources'].append({
            'id': sid,
            'title': 'Инструкция по боевому применению инженерных боеприпасов ' + pair_name + ', ' + '2026',
            'url': None,
            'accessedAt': ACCESSED,
        })
    return (card_id, card['title'], len(rows))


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

    changed, missing = [], []
    for card_id, (pair, doc, pair_name, full_name, source_id) in SPECS.items():
        item = fill(cards, card_id, pair, doc, pair_name, full_name, source_id, missing)
        if item:
            changed.append(item)

    print('карточек получило таблицу:', len(changed))
    total = 0
    for card_id, title, rows in changed:
        total += rows
        print('  %-24s %-14s %3d строк' % (card_id, title, rows))
    print('строк таблиц всего:', total)
    if missing:
        raise RuntimeError('Нет в каталоге: ' + ', '.join(missing))
    if len(changed) != 6:
        raise RuntimeError('ожидалось 6 карточек, получено %d' % len(changed))
    for card_id in ('handbookref-ptm-u-04', 'handbookref-ptm-us-08'):
        if card_id in cards and '| Параметр |' in cards[card_id]['body']:
            raise RuntimeError('у %s уже есть таблица' % card_id)
    print('без таблицы остаются: ПТМ-У-04, ПТМ-УС-08 — их нет ни в одной инструкции')

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'changed': len(changed), 'rows': total, 'shortArticlesLeft': len(short),
              'catalogVersion': VERSION}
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
