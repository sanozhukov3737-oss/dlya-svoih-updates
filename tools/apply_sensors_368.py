#!/usr/bin/env python3
"""Close the OKO card from the manufacturer's documentation and add the МІВ board (catalog 368).

Attempt at the remaining 93 cards of `target-sensors-boards`. The result is small on purpose,
because the remainder cannot be closed — see the batch report `research/missing-specifications-368`
for the audit. What was found:

* **ОКО / OKO Systems** publishes full technical documentation for its boards: M1, M3 and the
  M4.7 «Соняшник». The three PDFs («Технічні характеристики») give dimensions, battery, output
  voltage range, storage capacitor, initiation pulse, self-destruction timer and programming
  interface. The card `atlas-oko` is renamed to reflect that it covers M1, M3 and M4, and gets a
  proper table — the only card of the 93 where the manufacturer's own figures exist.
* **МІВ** — a Ukrainian initiation board sold by miv.pp.ua with a published specification block
  (65 × 48 × 21 мм, 39 г, 10 мс, 120 с, 30 мин, 3 В, 1—3 А). The catalog had no card for it, so
  one is created. This item is not in the atlas: it is an addition, not a closure of the remainder.

Deliberately not attempted:

* the 58 cards that are unidentified atlas samples («НЛО 21», «Плата с. 51», «Корпус с. 65 —
  модель не установлена»). For an item whose model is not established there is no manufacturer
  page to read, so a characteristics table cannot exist in principle. These cards already carry
  the honest statement that the sample is unidentified;
* the ~34 named boards whose pages were re-checked in this batch: taf-ua.com (TAF-П2, TAF-П2У),
  miv.pp.ua, okosystems.ca, tin-drone.com (Firestarter v1—v3.1 — site has no product pages),
  bezpeka.pro, plus repeated searches for PeterPan, Крапля, Bavovna, CIRUTA, CRON RM, ПІУ-1,
  ЕПБМ, VIVA HORNET, PREDATOR EYES. Searches return either other devices (Plejd DIM-01 dimmer for
  DIM-01A, Chinese video transmitters for several labels) or nothing — the same conclusion the
  batch 318 audit reached, now re-verified.

The ОКО card keeps its old content: the atlas markings stay, the manufacturer's table is added as
a separate section «По документации производителя», so the atlas reading and the factory figures
are not merged.
"""
import argparse
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, NOTE_HEADINGS, table, write_short_report

VERSION = 368
SQLITE_PIN = (3, 45, 1)
ACCESSED = '2026-12-06'
OKO_URL = 'https://okosystems.ca/oko_m1/'
MIV_URL = 'https://miv.pp.ua/'

OKO_ROWS = [
    ('Назначение', 'автономный инициатор взрывных устройств; плата инициализации для FPV'),
    ('Модели в документации', 'M1 (M1a.5), M3, M4.7 «Соняшник»'),
    ('Размеры (M1)', '1,7 × 1 дюйм = 45 × 25 мм'),
    ('Размеры (M4.7)', '70 × 30 × 14 мм'),
    ('Масса (M4.7)', '19 г с батареей CR2032; 28,5 г с CR2477'),
    ('Батарея', '3 В литиевая, CR2032; у M4.7 также CR2477'),
    ('Ресурс батареи (M4.7)', '17 дней с CR2032, 62 дня с CR2477'),
    ('Диапазон выходного напряжения', '4—14 В, регулируется'),
    ('Накопительный конденсатор', '1000 мкФ'),
    ('Импульс инициализации', 'более 500 мА не менее 2 мс (M1, M3); более 1 А не менее 2 мс '
                              '(M4.7)'),
    ('Разъём для детонатора', 'съёмный винтовой терминал 3,08 мм'),
    ('Связь с дроном', 'M1 электрически не соединяется с дроном; M3 — 4 провода JST-XH4 '
                       '(5 В, земля, контакты моторов 5 и 6)'),
    ('Тип срабатывания', 'акселерометр с настраиваемой силой и чувствительностью; M3 '
                         'дополнительно по команде с пульта; M4.7 — по изменению магнитного поля'),
    ('Режимы применения', 'камикадзе (FPV), бомбер, мина/ловушка'),
    ('Таймер самоликвидации', 'есть; у M4.7 17 или 62 дня в зависимости от батареи'),
    ('Программирование', 'micro-USB, приложение для Android 8.0 и новее; нужна отдельная плата '
                         'программирования'),
    ('Носитель по документации', 'FPV-квадрокоптеры 7 и 10 дюймов'),
]

OKO_NOTE = ('Раздел добавлен по технической документации производителя OKO Systems: PDF '
            '«Технічні характеристики» для M1 (M1a.5), M3 и M4.7 «Соняшник», сайт okosystems.ca. '
            'Данные производителя приведены отдельно и не объединены с прежними строками '
            'карточки: те описывают образцы атласа по подписям и маркировке. Масса указана '
            'только для M4.7 — в документации M1 и M3 масса не приведена, поэтому строки о ней '
            'для этих моделей нет. Документация не содержит данных о стоимости и о массе '
            'комплекта с программирующей платой.')

MIV_ROWS = [
    ('Тип', 'плата инициализации подрыва для FPV-дрона'),
    ('Изготовитель по источнику', 'МІВ (miv.pp.ua), Украина'),
    ('Размеры', '65 × 48 × 21 мм'),
    ('Масса', '39 г'),
    ('Время срабатывания от удара', '10 мс'),
    ('Начальная задержка', '120 с'),
    ('Самоликвидация', 'через 30 мин'),
    ('Режимы работы', 'автономный и контролируемый'),
    ('Напряжение элемента питания', '3 В'),
    ('Ток инициализации', '1—3 А'),
    ('Защита', 'механические и программные предохранители'),
    ('Подрыв с пульта оператора', 'предусмотрен'),
    ('Кодификация', 'по странице продавца плата кодифицирована'),
]

MIV_NOTE = ('Значения — страница продавца miv.pp.ua, где опубликован блок технических '
            'характеристик изделия. Карточка заведена по этому источнику; атлас ZMops-V, по '
            'которому сделана бо́льшая часть группы, это изделие не описывает. Материал корпуса, '
            'тип акселерометра и совместимые детонаторы в источнике не указаны, поэтому таких '
            'строк нет. Цена на странице менялась (800 → 650 грн), в карточку она не переносилась: '
            'это коммерческое условие, а не характеристика изделия.')

MIV_BODY = NL.join([
    '## Описание', '',
    'МІВ — украинская плата инициализации подрыва для FPV-дронов. По странице продавца плата '
    'выпускается в закрытом корпусе, кодифицирована и работает в автономном или контролируемом '
    'режиме: подрыв выполняется от удара либо по команде оператора с пульта.', '',
    '## Защита и самоликвидация', '',
    'В плате предусмотрены механические и программные предохранители, начальная задержка 120 с '
    'и самоликвидация через 30 минут после приведения в боевое положение. Время срабатывания '
    'от удара — 10 мс.', '',
    '## Характеристики', '', table(MIV_ROWS), '',
    '## Примечания', '', MIV_NOTE,
])

OKO_SECTION = '## По документации производителя OKO Systems'


def insert_section(body, blocks, note):
    card_blocks = [b for b in body.split(NL + NL) if b.strip()]
    at = len(card_blocks)
    for i, b in enumerate(card_blocks):
        if b.startswith('## Примечания'):
            at = i
            break
    else:
        for i, b in enumerate(card_blocks):
            if b.startswith(NOTE_HEADINGS):
                at = i
                break
    if at < len(card_blocks) and card_blocks[at].startswith('## Примечания'):
        card_blocks[at] = card_blocks[at] + NL + NL + note
        for off, b in enumerate(blocks):
            card_blocks.insert(at + off, b)
    else:
        for off, b in enumerate(blocks + ['## Примечания' + NL + NL + note]):
            card_blocks.insert(at + off, b)
    return (NL + NL).join(card_blocks) + NL


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    cards = {c['id']: c for c in data['cards']}
    oko = cards.get('atlas-oko')
    if oko is None:
        raise RuntimeError('нет карточки atlas-oko')
    if OKO_SECTION in oko['body']:
        raise RuntimeError('раздел OKO уже добавлен')
    if any(c['title'].startswith('МІВ') for c in data['cards']):
        raise RuntimeError('карточка МІВ уже есть')

    new_card = {
        'rowid': max(c['rowid'] for c in data['cards']) + 1,
        'id': 'miv-initiation-board',
        'section': 'AMMUNITION',
        'categoryId': 'target-sensors-boards',
        'title': 'МІВ — плата инициализации',
        'summary': ('МІВ — украинская плата инициализации подрыва для FPV: 65 × 48 × 21 мм, 39 г, '
                    'срабатывание от удара 10 мс, задержка 120 с, самоликвидация через 30 мин, '
                    'ток инициализации 1—3 А.'),
        'body': MIV_BODY,
        'thumbnailPath': None,
        'contentStatus': 'source_only',
        'reviewedAt': None,
        'archived': 0,
        'modelStatus': 'source-listed',
        'sourceGrade': 'B',
        'verifiedAt': None,
        'tags': ['МІВ', 'плата инициализации', 'FPV', 'Украина', 'детонация'],
        'countries': ['ua'],
        'images': [],
        'sources': [{'id': 'miv-initiation-board-seller', 'title':
                     'МІВ — плата ініціації вибуху, страница продавца miv.pp.ua с блоком '
                     'технических характеристик', 'url': MIV_URL, 'accessedAt': ACCESSED}],
        'searchProjection': 'reader',
    }

    print('обогащается: atlas-oko — раздел «%s», строк: %d' % (OKO_SECTION, len(OKO_ROWS)))
    print('новая карточка: miv-initiation-board — строк: %d' % len(MIV_ROWS))
    print('остаток группы target-sensors-boards не закрывается: 58 карточек — неидентифицированные '
          'образцы атласа, у них ТТХ не существует; ~34 именных платы перепроверены, '
          'опубликованных характеристик нет')

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0

    oko['body'] = insert_section(
        oko['body'],
        [OKO_SECTION, table(OKO_ROWS)],
        OKO_NOTE)
    oko['title'] = 'ОКО / OKO Systems — M1, M3, M4'
    if not any(s['id'] == 'atlas-oko-okosystems' for s in oko['sources']):
        oko['sources'].append({'id': 'atlas-oko-okosystems', 'title':
                               'OKO Systems — техническая документация плат инициализации M1 '
                               '(M1a.5), M3, M4.7 «Соняшник»: PDF «Технічні характеристики»',
                               'url': OKO_URL, 'accessedAt': ACCESSED})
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
