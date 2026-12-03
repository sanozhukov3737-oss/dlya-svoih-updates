#!/usr/bin/env python3
"""Give four naval-mine cards the figures their sources print (catalog 305).

Both Soviet cards cite allmines.net, whose pages carry parameter tables that never made it
into the card text: ПРМ has mass, explosive mass, overall dimensions and rocket dimensions;
МДС-1 has the mass of the mine and of its warhead. Both US cards cite the Navy fact file
«US Navy Mines» (May 2025), which describes what each system is and what it does.

Only parameters printed by those sources are listed. Dimensions of the Mk 68 that circulate in
third-party articles are left out: no source already attached to the card states them.

ПРМ and МДС-1 used to carry the same closing sentence about not mixing up designations; the
tables replace it with the numbers the source actually gives.
"""
import argparse
import io
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build, ROOT
from apply_historical_mines_304 import (NL, insert_before_notes, table,
                                        write_short_report)

VERSION = 305
SQLITE_PIN = (3, 45, 1)
TODAY = '2026-12-01'
ALLMINES = 'allmines.net, таблица характеристик на странице мины'
NAVY = ('ВМС США, справочная страница «US Navy Mines», редакция 5 мая 2025 г.')

MINES = {
    'mine-audit-v26-su-prm': ([
        ('Год принятия на вооружение', '1968'),
        ('Носители', 'подводные лодки, надводные корабли'),
        ('Масса мины', '980 кг'),
        ('Масса взрывчатого вещества', '42 кг, по 14 кг на ракету'),
        ('Габариты (длина × диаметр)', '3,848 × 0,534 м'),
        ('Ракета (длина × диаметр)', '2,545 × 0,155 м'),
        ('Число ракет', 'три, твердотопливные'),
        ('Тип цели', 'подводные лодки'),
        ('Взрыватель', 'контактный виброиндукционный'),
    ], ALLMINES),
    'mine-audit-v26-su-mds-1-omul': ([
        ('Год принятия на вооружение', '1979'),
        ('Носители', 'подводные лодки'),
        ('Масса мины', '1980 кг'),
        ('Масса взрывчатого вещества', '300 кг'),
        ('Базовая торпеда', '53-65К'),
    ], ALLMINES),
    'mine-audit-v26-us-hammerhead-encapsulated-effector': ([
        ('Тип', 'якорная неконтактная мина против подводных лодок'),
        ('Поражающий элемент', 'капсулированная торпеда Mk 54'),
        ('Обнаружение', 'акустические датчики с классификацией цели'),
        ('Районы применения', 'порты, проливы и другие узкости'),
        ('Работа после постановки', 'автономная'),
        ('Средства доставки', 'в том числе необитаемые подводные аппараты'),
    ], NAVY),
    'mine-audit-v26-us-mk-68-clandestine-delivered-mine': ([
        ('Тип', 'донная неконтактная мина для малых глубин'),
        ('Боевая часть', 'от мины Mk 67 SLMM'),
        ('Назначение', 'быстрое развёртывание нового минного средства'),
        ('Статус на май 2025 года', 'программа разработки'),
    ], NAVY),
}


def main():
    if hasattr(sys.stdout, 'buffer'):
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    if args.apply and data['contentVersion'] not in (VERSION - 1, VERSION):
        raise RuntimeError(f'Expected catalog {VERSION - 1} or {VERSION}, '
                           f'got {data["contentVersion"]}')
    cards = {card['id']: card for card in data['cards']}

    changed = []
    for card_id, (rows, note) in MINES.items():
        card = cards.get(card_id)
        if card is None:
            raise RuntimeError('Missing card: ' + card_id)
        if '## Характеристики' in card['body']:
            continue
        card['body'] = insert_before_notes(card['body'], [
            '## Характеристики',
            table(rows),
            'Значения приведены по источнику: ' + note + '. Длины и массы даны так, как их '
            'печатает источник; пересчёта в другие единицы здесь нет.'])
        changed.append(card_id)

    print('карточек получило таблицу:', len(changed))
    for card_id in changed:
        print('  ' + card_id + ' -> ' + str(len(cards[card_id]['body'])) + ' символов')

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    if not changed:
        raise RuntimeError('Nothing to change')
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    report = {'changed': changed, 'shortArticlesLeft': len(short), 'catalogVersion': VERSION}
    if sqlite3.sqlite_version_info > SQLITE_PIN:
        report['database'] = (f'skipped: SQLite {sqlite3.sqlite_version} is newer than the '
                              '3.45.1 pin; run tools/build_database_wsl.sh')
        print(report['database'], file=sys.stderr)
    else:
        report['build'] = build(PRODUCTION_CATALOG, PRODUCTION_DATABASE)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
