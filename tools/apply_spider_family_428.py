#!/usr/bin/env python3
"""Give the five Spider component cards the system-level data with a caveat (catalog 428).

`ordnance-v29-ga-0387/388/389/390/391` — XM10 (Munition Control Unit), XM332 (control unit kit),
XM8 (Miniature Grenade Launcher), XM9 (Extended Range Tripline Sensor), XM96 (Trainer Control Unit,
MCAT) — had no characteristics. Open sources describe the M7 Spider system, not each component:

* en.wikipedia «M7 Spider» (citing Landmine Monitor 2006, FBO Daily 2005, Wired 2004, Defence
  Update, Weapon Systems 2011) — remote command and control up to 1500 m for a hand-emplaced
  field; up to 63 MCUs per Remote Control Station; each MCU attaches up to six MGLs, each covering
  a 60-degree arc; the MCU can deploy six triplines; a repeater extends the range; the system can
  be ordered to «zeroize»; if tampered with or moved while armed it becomes disabled;
* DOT&E FY2016 Annual Report, «Spider» (globalsecurity.org copy) — a field includes up to 63 MCUs,
  each housing up to six miniature grenade launchers or munition adapter modules; a remote control
  station and a repeater; the system «incorporates self-destructing and self-deactivating
  technologies»; the 72-hour mission reliability threshold is 0,96; Increment 1A added a new Remote
  Control Unit, a Secure Mission Data Loader and an electronic training manual.

One conflict is kept as the sources print it: en.wikipedia says Spider has no self-destruct
capability (only command destruction), while DOT&E says the system incorporates self-destructing
and self-deactivating technologies.

Each of the five cards gets the same family section, with the heading stating that the figures are
system-level and do not describe the individual unit; the two cards whose item the sources single
out (XM10 MCU, XM8 MGL) also get the lines that belong to their component explicitly.
"""
import argparse
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, insert_before_notes, table, write_short_report

VERSION = 428
SQLITE_PIN = (3, 45, 1)
HEADING = '## Система M7 Spider — данные уровня комплекса'

CARDS = {
    'ordnance-v29-ga-0387': ('XM10', 'блок управления боеприпасами (Munition Control Unit, MCU)', [
        ('Мин в поле на одну станцию', 'до 63 блоков MCU'),
        ('Присоединяемых узлов XM8 на один блок', 'до шести гранатомётных узлов'),
        ('Датчики цели блока', 'до шести растяжек, разворачиваемых командой оператора'),
        ('Способ установки', 'вручную'),
    ]),
    'ordnance-v29-ga-0388': ('XM332', 'комплект блока управления', []),
    'ordnance-v29-ga-0389': ('XM8', 'миниатюрный гранатомётный узел (Miniature Grenade Launcher, MGL)', [
        ('Сектор одного узла', '60 градусов'),
        ('Узлов на один блок MCU', 'до шести'),
    ]),
    'ordnance-v29-ga-0390': ('XM9', 'датчик (Extended Range Tripline Sensor, ERTS)', []),
    'ordnance-v29-ga-0391': ('XM96', 'учебный блок управления (Trainer Control Unit, MCAT)', []),
}

SYSTEM_ROWS = [
    ('Система', 'M7 Spider Networked Munition, США; разработана ATK (Alliant Techsystems) совместно '
                'с Textron Systems; Increment 1 принят на вооружение в 2011 году, полный допуск — '
                'в 2013'),
    ('Дистанционное управление', 'до 1500 м для установленного вручную минного поля; ретранслятор '
                                'продлевает дальность'),
    ('Состав поля', 'до 63 блоков управления (MCU) на одну станцию управления (RCS), '
                    'ретранслятор, станция управления'),
    ('Принцип применения', 'человек в контуре (man-in-the-loop): подрыв выполняет оператор, '
                           'система не срабатывает от действия цели'),
    ('Команда «обнулить»', 'очищает память системы, чтобы ею не воспользовался противник'),
    ('Защита от вмешательства', 'при вскрытии или перемещении во взведённом состоянии система '
                                'отключается'),
    ('Надёжность по DOT&E', 'требование — вероятность безотказной работы 0,96 за 72-часовую '
                            'миссию'),
    ('Increment 1A', 'новый блок дистанционного управления, защищённое устройство загрузки '
                     'боевых данных, интерактивное электронное учебное пособие'),
]

NOTE = ('Сведения — статья «M7 Spider» в английской Википедии (со ссылками на Landmine Monitor '
        '2006, FBO Daily 2005, Wired 2004, Weapon Systems 2011) и отчёт DOT&E за 2016 финансовый '
        'год, раздел «Spider». Оба источника описывают систему целиком, а не отдельный узел, '
        'поэтому таблица относится к комплексу M7 Spider и не является паспортом этой детали. '
        'Масса, габариты и сроки службы отдельных узлов в этих источниках не приведены. '
        'Расхождение источников сохранено: Википедия пишет, что у Spider нет функции '
        'самоликвидации (только подрыв по команде оператора), а DOT&E — что система включает '
        'технологии самоликвидации и самонейтрализации.')

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    cards = {card['id']: card for card in data['cards']}
    for cid in CARDS:
        if cid not in cards:
            raise RuntimeError('нет карточки: ' + cid)
        if HEADING in cards[cid]['body']:
            raise RuntimeError('%s: раздел уже добавлен' % cid)

    for cid, (designation, item, own_rows) in CARDS.items():
        card = cards[cid]
        rows = []
        if own_rows:
            rows.append(('Применимо к этой детали (%s)' % designation, '—'))
            rows.extend(own_rows)
            rows.append(('Данные уровня комплекса', '—'))
        rows.extend(SYSTEM_ROWS)
        card['body'] = insert_before_notes(card['body'],
            [HEADING, table(rows), '## Примечания', NOTE])
        card['sources'].append({
            'id': cid + '-source-spider-system-2026',
            'title': 'M7 Spider: Википедия (англ.) и отчёт DOT&E за 2016 финансовый год — '
                     'устройство и характеристики комплекса',
            'url': 'https://en.wikipedia.org/wiki/M7_Spider',
            'accessedAt': '2026-12-16',
        })
        print('%-24s %-4s строк: %d' % (cid, designation, len(rows)))

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'enriched': len(CARDS), 'catalogVersion': VERSION, 'cards': len(data['cards']),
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
