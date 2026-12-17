#!/usr/bin/env python3
"""Fix typos and broken table rows found by an audit of the finished catalog (catalog 434).

Two groups of clean-ups, no new cards, no new sources:

1. Latin letters inside Russian words (автоперевод):
   * `гранaтометом` (латинская a) — title, summary и тело у карточек РПГ-18 и РПГ-22;
   * `cнаряжения` (латинская c) — title, summary и тело у карточки ВФ2 ИН;
   * `Приблизительноly` — три карточки суббоеприпасов и Brimstone;
   * `А-IХ-1` / `А-IХ-I` (кириллическая Х внутри латинского шифра) — четыре карточки
     подрывных зарядов; заменено на `A-IX-1`.

2. Сломанные строки таблиц «Характеристики» — в пяти карточках перенос строки в PDF разорвал
   ячейку, из-за чего часть текста попала в колонку параметра или в значение. Источники те же,
   что уже указаны в карточках (все пять — из предоставленных PDF, лежат в build/sources):

   | карточка | что в каталоге | что в источнике |
   | --- | --- | --- |
   | `pdf198-8-aafc22dcfae2` ЧАКЛУН-К | `\\| Ач ( \\| 22 В \\|` | с. 50: «Аккумуляторы – литий ионная батарея 5600 мАч (22В)» |
   | `pdf198-8-3d9d213754e6` Stranger X30 | `\\| Глубокие разведывательные миссии ( \\| до 100 км \\|` | с. 70: «Глубокие разведывательные миссии (до 100 км)» |
   | `pdf198-8-557567365bfb` Skyhammer | `\\| М), потолок поражения \\| до 4 км \\|` | с. 598: «…(около 0,57М), потолок поражения — до 4 км» |
   | `pdf198-8-d0424bd13656` Papydrone-800 | `\\| России (могут носить \\| до 3 кг \\|` | обрывок про Corvo PPDS со с. 659; у Papydrone-800: масса 1 кг, нагрузка до 500 г, дальность до 50 км, радиус до 20 км, 20 минут, IPX3, ветер до 10 м/с |
   | `pdf198-4-6bd56c49e37f` ПЗ | `\\| Масса ВВ (ТГ \\| 40; А-IХ-I) \\|` | с. 68: «Масса ВВ (ТГ-40; А-IХ-I) - 0,4 кг» |

   Заодно у трёх карточек БПЛА дописаны соседние строки из того же блока «ТТХ» той же страницы
   (ЧАКЛУН-К: длительность полёта, радиус, двигатель, регулятор хода, рабочая температура;
   Skyhammer: число Маха; Papydrone-800: нагрузка, дальность, радиус, автономность, влагозащита,
   ветер). Остальные поля, которые в источнике отсутствуют, не заполнялись.

Коллизия DM19 (заряд и мина с одним обозначением в двух книгах) в эту партию не входит — она
требует разбора и вынесена отдельно.
"""
import argparse
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, PARA, write_short_report

VERSION = 434
SQLITE_PIN = (3, 45, 1)
TODAY = '2026-12-17'

TYPOS = [
    ('гранaтометом', 'гранатометом'),
    ('cнаряжения', 'снаряжения'),
    ('Приблизительноly', 'Приблизительно'),
    ('А-IХ-1', 'A-IX-1'),
    ('А-IХ-I', 'A-IX-1'),
]

# карточка -> (старая строка, [новые строки вместо неё])
ROWS = {
    'pdf198-8-aafc22dcfae2': (
        '| Ач ( | 22 В |',
        [
            '| Аккумуляторы | литий-ионная батарея 5600 мАч (22 В) |',
            '| Длительность полёта | 30 минут |',
            '| Максимальный радиус в управляемом режиме | не менее 25 км |',
            '| Двигатель | 550—570 kv, регулятор хода 55—60 А |',
            '| Рабочая температура | от −15 до +30 °C |',
        ],
    ),
    'pdf198-8-3d9d213754e6': (
        '| Глубокие разведывательные миссии ( | до 100 км |',
        ['| Глубокие разведывательные миссии | до 100 км |'],
    ),
    'pdf198-8-557567365bfb': (
        '| М), потолок поражения | до 4 км |',
        [
            '| Число Маха | около 0,57 |',
            '| Потолок поражения | до 4 км |',
        ],
    ),
    'pdf198-8-d0424bd13656': (
        '| России (могут носить | до 3 кг |',
        [
            '| Масса | 1 кг |',
            '| Полезная нагрузка | до 500 г |',
            '| Дальность | до 50 км |',
            '| Радиус управления | до 20 км |',
            '| Время автономной работы | 20 минут |',
            '| Влагозащита | класс IPX3 |',
            '| Допустимый ветер | до 10 м/с |',
        ],
    ),
    # после fix_text кириллическое «А-IХ-I» уже стало «A-IX-1»
    'pdf198-4-6bd56c49e37f': (
        '| Масса ВВ (ТГ | 40; A-IX-1) |',
        ['| Масса ВВ (ТГ-40; A-IX-1) | 0,4 кг |'],
    ),
}

# строки-обрывки, которые надо выбросить перед вставкой (карточка -> [строки])
DROP = {
    'pdf198-8-d0424bd13656': [
        '| При массе | 1 кг |',
        '| Аппарат сохраняет управляемость в радиусе | до 20 км |',
    ],
}

NOTES = {
    'pdf198-8-d0424bd13656': 'Строка «России (могут носить | до 3 кг» удалена: это обрывок абзаца о '
                              'другом аппарате (Corvo PPDS, с. 659), а не характеристика '
                              'Papydrone-800. Вместо неё внесены поля Papydrone-800 с той же '
                              'страницы источника (масса 1 кг, нагрузка до 500 г, до 50 км, до '
                              '20 км, 20 минут, IPX3, ветер до 10 м/с). Обрывки «При массе | 1 кг» '
                              'и «Аппарат сохраняет управляемость в радиусе | до 20 км» удалены: '
                              'обе строки — части предложений источника, а не параметры.',
    'pdf198-8-aafc22dcfae2': 'Строка «Ач ( | 22 В» восстановлена по источнику как «Аккумуляторы — '
                              'литий-ионная батарея 5600 мАч (22 В)»; рядом внесены длительность '
                              'полёта 30 минут, радиус не менее 25 км, двигатель 550—570 kv с '
                              'регулятором хода 55—60 А и рабочая температура от −15 до +30 °C с той '
                              'же страницы.',
    'pdf198-8-557567365bfb': 'Строка «М), потолок поражения | до 4 км» восстановлена как «Потолок '
                              'поражения — до 4 км»; добавлено число Маха около 0,57 (источник '
                              'печатает его в скобках при максимальной скорости 700 км/ч).',
    'pdf198-8-3d9d213754e6': 'Строка «Глубокие разведывательные миссии ( | до 100 км» '
                              'восстановлена по источнику: скобка была частью текста задачи.',
    'pdf198-4-6bd56c49e37f': 'Строка «Масса ВВ (ТГ | 40; А-IХ-I)» восстановлена по источнику: '
                              'масса ВВ 0,4 кг, шифр взрывчатого вещества написан латиницей '
                              'A-IX-1.',
}


def fix_text(card):
    changed = 0
    for field in ('title', 'summary', 'body'):
        value = card[field]
        for bad, good in TYPOS:
            if bad in value:
                value = value.replace(bad, good)
                changed += 1
        card[field] = value
    return changed


def add_note(body, note):
    blocks = [block for block in body.split(PARA) if block.strip()]
    for index, block in enumerate(blocks):
        if block.startswith('## Примечания'):
            blocks[index] = block + PARA + note
            return PARA.join(blocks) + NL
    # перед «## При обнаружении» / «## Достоверность» / «## Источник»
    stop = ('## При обнаружении', '## Достоверность', '## Источник')
    at = len(blocks)
    for index, block in enumerate(blocks):
        if block.startswith(stop):
            at = index
            break
    blocks.insert(at, '## Примечания')
    blocks.insert(at + 1, note)
    return PARA.join(blocks) + NL


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    cards = {card['id']: card for card in data['cards']}

    for cid in list(ROWS) + ['pdf198-2-9fff2c5e8567', 'pdf198-2-30e70938d21d',
                             'pdf198-5-26d2703b9929', 'ordnance-v27-brimstone']:
        if cid not in cards:
            raise RuntimeError('нет карточки: ' + cid)

    total_typos = 0
    for card in data['cards']:
        total_typos += fix_text(card)
    print('исправлено опечаток: %d' % total_typos)

    for cid, (old, new_rows) in ROWS.items():
        card = cards[cid]
        if old not in card['body']:
            raise RuntimeError('%s: не найдена строка %r' % (cid, old))
        for drop in DROP.get(cid, []):
            if drop not in card['body']:
                raise RuntimeError('%s: не найден обрывок %r' % (cid, drop))
            card['body'] = card['body'].replace(drop + NL, '', 1)
        card['body'] = card['body'].replace(old, NL.join(new_rows), 1)
        if cid in NOTES:
            card['body'] = add_note(card['body'], NOTES[cid])
        card['verifiedAt'] = TODAY
        print('%-28s строк: %d → %d' % (cid, 1, len(new_rows)))

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'typosFixed': total_typos, 'rowsRepaired': len(ROWS), 'catalogVersion': VERSION,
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
