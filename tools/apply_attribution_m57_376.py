#!/usr/bin/env python3
"""Correct the M57 attribution and corroborate No. 69 Mk1 from the HALO field guide (catalog 376).

The user asked to spend the batch on attribution checks instead of more characteristics.

## M57 — the card named Cuba, the sources name North Korea

`ordnance-v27-m57-app-m57-kuba` was built on one sentence of Human Rights Watch: the 1997 report
«Still Killing: Landmines in Southern Africa» lists «Cuba: M57» among the antipersonnel mines
identified in Angola, and the 1999 Cuba country study repeats it citing that report. Four
independent identification sources say the opposite:

* **HALO, «Land Mines Identification Guide» (ed. Itamar Levy), p. 20** — «APP M-57 … Origin:
  North Korea», and the same guide has no Cuban M57 at all;
* **CAT-UXO**, record «APP M-57» — «the North-Korean APP M-57»;
* **METIS / Fenix Insight**, record «APP M-57» — «Country of manufacture: Korea, Democratic
  People's Republic of»;
* **ICBL-CMC Monitor, North Korea profile** — «Local manufacture includes Model 15 fragmentation
  antipersonnel mines and APP M-57 blast antipersonnel mines».

The Cuban side is weak on its own terms: the same 1999 HRW study, quoting the U.S. Department of
Defense, lists the mines Cuba has produced — PMFC-1, PMFH-1 and PMM-1 — and M57 is not among them;
HALO's Cuban entries are PN-1 and PMFH-1. So the card now records the designation collision instead
of asserting Cuban origin.

**The illustration had to go.** The card carried an interpretive reconstruction of a black conical
body with a threaded base and a round window. APP M-57 is a plastic box-type mine, 20,5 × 7,2 × 4 cm,
so the drawing cannot depict it. Rather than keep a picture that contradicts the corrected
identification, the image is withdrawn pending re-identification; this follows the earlier
precedent of `apply_sheets_rest_336.py`, which dropped a reconstruction that did not match its card.

## No. 69 Mk1 — a second, independent row

HALO p. 45 gives «VALMARA 59 / South African copy designated as No. 69 Mk 1» with NEQ 550 g, lethal
radius 27 m, trip/pressure operation and 19,6 × 10,2 cm, origin Italy. The Russian book used in
batch 375 gave 3,2 kg overall and 420 g of hexotol for the V-59 / V-69 family. The numbers are not
merged: HALO's row is added as its own block and the note says the two sources disagree.

Checked and left untouched: the Armenian cards already state the origin dispute correctly (the
Monitor records Azerbaijan's claim, Armenia's denial and the Monitor's own qualified position), and
no open source resolves PMB-1/2/3 or GLD-111 — FM 3-34.2 appendix B lists them only as mines in use
by a country, which is not a designation of origin. The GICHD CORD repository did not respond.
"""
import argparse
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, PARA, table, write_short_report

VERSION = 376
SQLITE_PIN = (3, 45, 1)
HALO = 'HALO, «Land Mines Identification Guide» (ред. Itamar Levy)'
M57_ID = 'ordnance-v27-m57-app-m57-kuba'

M57_TITLE = 'APP M-57 (КНДР)'
M57_SUMMARY = ('APP M-57 — северокорейская противопехотная фугасная мина в пластмассовом корпусе '
               'ящичного типа, близкая по устройству к советским ПМД-6 и ПМД-7. Обозначение M57 в '
               'литературе встречается и с кубинской атрибуцией — по находкам в Анголе; карточка '
               'разбирает это расхождение.')

M57_BLOCKS = [
    '## Описание',
    'APP M-57 — противопехотная мина фугасного действия в пластмассовом корпусе ящичного типа. '
    'По устройству она близка к советским ПМД-6 и ПМД-7: заряд и взрыватель размещены в корпусе, '
    'взрыватель — простой механический с запалом, предположительно скопированный с советского МУВ. '
    'Нажимное действие.',
    '## Характеристики',
    table([
        ('Тип', 'противопехотная фугасная, нажимного действия'),
        ('Корпус', 'пластмассовый, ящичного типа'),
        ('Масса заряда ВВ (NEQ)', '250 г'),
        ('Металлосодержание', 'низкое'),
        ('Габариты, длина × ширина × высота', '20,5 × 7,2 × 4 см'),
        ('Принцип срабатывания', 'нажимной'),
        ('Страна производства по справочникам', 'КНДР'),
    ]),
    '## Обозначение M57 и две атрибуции',
    'Атрибуция этой карточки была пересмотрена. Четыре независимых определителя называют '
    'изделие северокорейским: справочник HALO (страница 20, «APP M-57 … Origin: North Korea»), '
    'база CAT-UXO («the North-Korean APP M-57»), база METIS / Fenix Insight («Country of '
    'manufacture: Korea, Democratic People’s Republic of») и страновой обзор ICBL-CMC Monitor по '
    'КНДР, где APP M-57 названа среди мин местного производства.',
    'Кубинская версия опирается на одну фразу: отчёт Human Rights Watch 1997 года «Still Killing: '
    'Landmines in Southern Africa» перечисляет «Cuba: M57» среди противопехотных мин, выявленных в '
    'Анголе, а страновой обзор Кубы 1999 года повторяет это со ссылкой на тот же отчёт. При этом в '
    'том же обзоре 1999 года, по данным Министерства обороны США, перечислены мины, которые Куба '
    'производила: PMFC-1, PMFH-1 и PMM-1 — M57 среди них нет. В справочнике HALO кубинскими '
    'показаны PN-1 и PMFH-1, мины M57 у Кубы нет.',
    'Поэтому страна в карточке — КНДР, а кубинское упоминание сохранено как историческое и не '
    'подтверждённое. Иллюстративная реконструкция, которая стояла в карточке, изображала чёрный '
    'конический корпус с резьбовым дном и круглым окном; ящичная мина APP M-57 размерами '
    '20,5 × 7,2 × 4 см так выглядеть не может, поэтому изображение снято до повторного '
    'опознания, а не перенесено под новое название.',
    '## При обнаружении',
    'Внешний вид и название не подтверждают безопасность предмета. Не приближайтесь, не трогайте '
    'и не перемещайте его. Предупредите окружающих и сообщите местным экстренным службам.',
]

NO69_BLOCKS = [
    '## По справочнику HALO',
    table([
        ('Наименование в справочнике', 'VALMARA 59; южноафриканская копия обозначена как No. 69 Mk 1'),
        ('Масса заряда ВВ (NEQ)', '550 г'),
        ('Радиус поражения', '27 м'),
        ('Принцип срабатывания', 'натяжной или нажимной'),
        ('Габариты, диаметр × высота', '19,6 × 10,2 см'),
        ('Страна происхождения в справочнике', 'Италия — для базовой Valmara 59'),
    ]),
    '## Примечания',
    ('Значения — %s, страница 45; перенесены без пересчёта. Набор не объединён с таблицей выше: '
     'книга «Иностранные мины 1» даёт на семейство V-59 / V-69 общий вес 3,2 кг и 420 г гексотола, '
     'а справочник HALO — 550 г по тротиловому эквиваленту и радиус 27 м. Источники расходятся, '
     'поэтому оба набора оставлены раздельно.' % HALO),
    '## При обнаружении',
    'Внешний вид не подтверждает безопасность предмета. Остановитесь, не приближайтесь, не '
    'трогайте и не перемещайте его. Предупредите окружающих и сообщите местным экстренным '
    'службам. При подозрении на мину оставайтесь на месте до помощи специалистов.',
]


def replace_section(body, heading, stop_headings):
    """Drop the section `heading` (and everything up to the next known heading)."""
    blocks = [b for b in body.split(PARA) if b.strip()]
    out, skipping = [], False
    for block in blocks:
        if block.startswith(heading):
            skipping = True
            continue
        if skipping and block.startswith(stop_headings):
            skipping = False
        if not skipping:
            out.append(block)
    return PARA.join(out) + NL


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    cards = {c['id']: c for c in data['cards']}

    for cid in (M57_ID, 'ref-v8-za-no69mk1'):
        if cid not in cards:
            raise RuntimeError('нет карточки: ' + cid)
    if '## Характеристики' in cards[M57_ID]['body']:
        raise RuntimeError('M57 уже переработана')

    # --- M57: полная замена тела, названия, страны, тегов, сводки и иллюстрации
    m57 = cards[M57_ID]
    old_images = [image['id'] for image in m57.get('images', [])]
    m57['title'] = M57_TITLE
    m57['summary'] = M57_SUMMARY
    m57['countries'] = ['kp']
    m57['tags'] = ['APP M-57', 'M57', 'противопехотная мина', 'КНДР', 'ящичная мина',
                   'атрибуция пересмотрена', 'без иллюстрации']
    m57['body'] = PARA.join(M57_BLOCKS) + NL
    m57['images'] = []
    m57['thumbnailPath'] = None
    m57['sources'] = [source for source in m57['sources']
                      if not source['id'].startswith('source-reconstruction-v262-m57')]
    m57['sources'] += [
        {'id': 'source-halo-m57', 'title': 'HALO, «Land Mines Identification Guide» (ред. Itamar '
                                          'Levy), страница 20 — APP M-57, страна КНДР',
         'url': 'https://www.bulletpicker.com/pdf/HALO-Land-Mines-Identification-Guide.pdf',
         'accessedAt': '2026-12-06'},
        {'id': 'source-monitor-kp-m57', 'title': 'ICBL-CMC Monitor, профиль КНДР — APP M-57 среди '
                                                'мин местного производства',
         'url': 'https://the-monitor.org/country-profile/korea-north/mine-ban-policy',
         'accessedAt': '2026-12-06'},
    ]
    print('%-28s -> %-24s иллюстраций снято: %d' % (M57_ID, M57_TITLE, len(old_images)))

    # --- No. 69 Mk1: дополнительный раздел и примечание перед «При обнаружении»
    no69 = cards['ref-v8-za-no69mk1']
    if 'По справочнику HALO' in no69['body']:
        raise RuntimeError('No. 69 Mk1 уже дополнена')
    body = replace_section(no69['body'], '## Примечания', ('## При обнаружении',))
    blocks = [b for b in body.split(PARA) if b.strip()]
    at = next(i for i, b in enumerate(blocks) if b.startswith('## При обнаружении'))
    for offset, block in enumerate(NO69_BLOCKS):
        blocks.insert(at + offset, block)
    no69['body'] = PARA.join(blocks) + NL
    print('%-28s -> %-24s строк добавлено: %d' % ('ref-v8-za-no69mk1', no69['title'],
                                                  NO69_BLOCKS[1].count('\n') - 1))

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'m57': 'переатрибутирована', 'no69': 'дополнена',
              'shortArticlesLeft': len(short), 'catalogVersion': VERSION,
              'cards': len(data['cards'])}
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
