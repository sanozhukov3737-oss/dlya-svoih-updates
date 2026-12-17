#!/usr/bin/env python3
"""Fill five cards from two open sources: CISR Munitions Reference Guide and a UAV-warhead review (catalog 433).

Three Yugoslav/Austrian legacy mines come from the CISR Munitions Reference Guide (JMU), the same page
the cards already cite in their sources:

* `mine-audit-v25-yu-prom-2` PROM-2 — diameter 85 mm, length 200 mm, weight 1.3 kg, explosive 350 g,
  range 200 m, pressure- or pull-actuated bounding anti-personnel mine;
* `mine-audit-v25-yu-prom-kd` PROM-KD — pull/pressure fuze, range 20 m, the pull rod may serve as a
  tilt rod, safing/arming lever may or may not be present;
* `ref-v10-pz-mi-85m` PZ MI 85M — three pressure fuzes at the corners, one may carry a tilt rod for
  full-width capability, the remaining corner holds the arming/disarming mechanism, plate-charge
  warhead able to penetrate the belly armour of current main battle tanks. CISR prints no numbers for
  this entry (Specs column is empty), so the table is descriptive only.

Two Russian UAV warheads come from the open review «Russia’s Drone Warheads: A List of Russian
purpose made UAV Munitions» (defensearchives.com, 1 August 2026):

* `uavref-ofbch-2` ОФБЧ-2 — Bazalt, high-explosive fragmentation, 2 kg, explosive 1 kg, lateral
  fragmentation rings, filler PVV-7 / TA-23 / TNT, fuzes UZ / UZ-2 / VM-KP, first seen mid-2024;
* `uavref-ofbch-25` ОФБЧ-2,5 — Bazalt, 3 or 3.75 kg depending on variant, steel-sphere fragmentation
  matrix, OKFOL (95 % HMX), fuzes UZ / UZ-2, first seen late 2023 with the 3 kg variant. The review
  notes that several sizes carry the same designation: a 4 kg version (83 mm, 1100 fragments of
  1.1 g, explosive 1 kg, late 2025) and a 2.5 kg / 60 mm version by Pribor (TA-20, 600 g, P133 fuze,
  summer 2026). Both are recorded in the note as other products under the same name, not mixed into
  the table.

Both UAV cards get the review as a new source with a caveat that it is an author's OSINT review, not
a manufacturer's document; the numbers are not authoritative.

A sixth card, `mine-audit-v25-de-riegelmine-44`, comes from TM 5-223C, § 68, стр. 89 (the PDF is
already cited in the card's sources): Riegelmine 44 is a late WWII modification of the bar mine 43,
simpler in construction, without tray or lid, with five fuze wells (both ends, centre of the top, two
in the bottom); the bottom wells take Tellermine 42/43 fuzes upside down under a pressure plate; the
mine was produced only as an experimental model. TM 5-223C gives no numbers for it, so the table is
descriptive only.
"""
import argparse
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, insert_before_notes, table, write_short_report

VERSION = 433
SQLITE_PIN = (3, 45, 1)
TODAY = '2026-12-17'

CISR_URL = 'https://www.jmu.edu/cisr/research/munitions-guide.shtml'
CISR_TITLE = 'JMU / CISR, Munitions Reference Guide'
ARCH_URL = ('https://defensearchives.com/editorials/'
            'russias-drone-warheads-a-list-of-32-russian-purpose-made-uav-munitions/')
ARCH_TITLE = ('Defense Archives, «Russia’s Drone Warheads: A List of Russian purpose made UAV '
              'Munitions» (1 августа 2026)')

DATA = {
    'mine-audit-v25-yu-prom-2': {
        'rows': [
            ('Обозначение', 'PROM-2'),
            ('Тип', 'противопехотная осколочная мина, выпрыгивающая (bounding)'),
            ('Взрыватель', 'нажимного или натяжного действия'),
            ('Страна', 'Югославия'),
            ('Диаметр', '85 мм'),
            ('Длина', '200 мм'),
            ('Масса', '1,3 кг'),
            ('Масса взрывчатого вещества', '350 г'),
            ('Радиус поражения', '200 м'),
        ],
        'note': 'Значения — CISR Munitions Reference Guide (JMU), запись PROM-2: диаметр 85 мм, длина '
                '200 мм, масса 1,3 кг, ВВ 350 г, дальность 200 м. Тип взрывателя и класс — по той же '
                'записи. Значения перенесены как напечатаны; других чисел источник для этой модели не '
                'даёт.',
        'source': None,
    },
    'mine-audit-v25-yu-prom-kd': {
        'rows': [
            ('Обозначение', 'PROM-KD'),
            ('Тип', 'противопехотная мина; по источнику — комбинация натяжного и нажимного '
                     'взрывателей'),
            ('Страна', 'Югославия'),
            ('Взрыватель', 'по описанию источника — тяговый стержень в верхней части, съёмный; '
                           'может рассматриваться как наклонный (tilt rod); предохранительный '
                           'рычаг над местом соединения взрывателя с корпусом может отсутствовать'),
            ('Дальность', '20 м'),
            ('Числовые габариты и масса', 'в источнике не приведены'),
        ],
        'note': 'Значения — CISR Munitions Reference Guide (JMU), запись PROM-KD: дальность 20 м и '
                'описание взрывателя (комбинированный натяжной/нажимной, тяговый стержень может '
                'считаться наклонным). Масса и габариты в записи отсутствуют; догадки не вносились.',
        'source': {
            'id': 'mine-audit-v25-yu-prom-kd-source-cisr-2026',
            'title': CISR_TITLE + ' — запись PROM-KD',
            'url': CISR_URL,
            'accessedAt': TODAY,
        },
    },
    'ref-v10-pz-mi-85m': {
        'rows': [
            ('Обозначение', 'PZ MI 85M (в записи CISR — PZ MI 85M)'),
            ('Тип', 'противотанковая мина с БЧ типа plate charge (ударное ядро)'),
            ('Взрыватели', 'три нажимных взрывателя в углах мины; один из них может быть '
                           'оборудован наклонным стержнем для поражения по всей ширине'),
            ('Механизм постановки', 'в оставшемся углу корпуса размещён механизм постановки и '
                                    'снятия с предохранителя'),
            ('Боевая часть', 'тяжёлая plate charge, по источнику способна пробивать днище '
                             'современных основных боевых танков'),
            ('Страна и производитель', 'в записи CISR не указаны; соседняя запись PZ MI 88 — '
                                       'австрийская мина, но это не подтверждает происхождение '
                                       'PZ MI 85M'),
            ('Масса, габариты, ВВ', 'в записи CISR не приведены (графа Specs пуста)'),
        ],
        'note': 'Значения — CISR Munitions Reference Guide (JMU), запись PZ MI 85M. Числовых '
                'характеристик запись не содержит (графа Specs пуста), поэтому таблица описательная. '
                'Страна происхождения в каталоге остаётся неподтверждённой: CISR её для PZ MI 85M не '
                'называет, а соседняя австрийская запись PZ MI 88 не доказывает родство моделей.',
        'source': None,
    },
    'uavref-ofbch-2': {
        'rows': [
            ('Обозначение', 'ОФБЧ-2 (OFBCh-2)'),
            ('Тип', 'осколочно-фугасная боевая часть'),
            ('Изготовитель', 'по обзору — «Базальт»'),
            ('Масса', '2 кг (класс массы по обзору)'),
            ('Масса взрывчатого вещества', '1 кг'),
            ('Осколочное действие', 'боковые осколочные кольца (lateral fragmentation rings)'),
            ('Снаряжение', 'PVV-7 (RDX/алюминий/связующее 71/17/12), TA-23 '
                           '(TNT/алюминий 77/23) или TNT'),
            ('Применяемые взрыватели', 'UZ, UZ-2, VM-KP'),
            ('Боевое применение', 'по обзору впервые замечена в середине 2024 года'),
        ],
        'note': 'Значения — Defense Archives, «Russia’s Drone Warheads: A List of Russian purpose made '
                'UAV Munitions» (1 августа 2026). Это авторский обзор по открытым данным (OSINT), а не '
                'документ изготовителя; масса 2 кг приведена как класс массы, точные габариты обзор не '
                'даёт. Изготовитель «Базальт» — по атрибуции обзора.',
        'source': {
            'id': 'uavref-ofbch-2-source-defensearchives-2026',
            'title': ARCH_TITLE,
            'url': ARCH_URL,
            'accessedAt': TODAY,
        },
    },
    'uavref-ofbch-25': {
        'rows': [
            ('Обозначение', 'ОФБЧ-2,5 (OFBCh-2.5), исполнение «Базальт»'),
            ('Тип', 'осколочно-фугасная боевая часть'),
            ('Изготовитель', '«Базальт» (по атрибуции ГУР и обзора)'),
            ('Масса', '3 кг или 3,75 кг в зависимости от варианта'),
            ('Осколочное действие', 'матрица из стальных шаров (steel sphere fragmentation matrix)'),
            ('Снаряжение', 'OKFOL (95 % HMX)'),
            ('Применяемые взрыватели', 'UZ, UZ-2'),
            ('Боевое применение', 'по обзору впервые замечена в конце 2023 года с вариантом 3 кг'),
            ('Прочие исполнения под тем же названием', 'по обзору встречаются варианты разной массы '
             'и объёма: 4 кг (диаметр 83 мм, 1100 осколков по 1,1 г, ВВ 1 кг, конец 2025) и '
             'изделие «Прибора» 2,5 кг / диаметр 60 мм (осколочные кольца, TA-20, ВВ 600 г, '
             'взрыватель P133, лето 2026)'),
        ],
        'note': 'Значения — Defense Archives, «Russia’s Drone Warheads…» (1 августа 2026): для '
                'исполнения «Базальт» указаны масса 3 или 3,75 кг, матрица из стальных шаров и OKFOL. '
                'Источник прямо предупреждает, что под обозначением ОФБЧ-2,5 выпускаются изделия '
                'разной массы; 4-кг и 2,5-кг (60 мм, «Прибор») варианты записаны отдельной строкой и '
                'их числа не смешаны с основными. Обзор — авторский OSINT, не документ изготовителя; '
                'атрибуция «Базальт» совпадает с сообщением ГУР, уже указанным в источниках карточки.',
        'source': {
            'id': 'uavref-ofbch-25-source-defensearchives-2026',
            'title': ARCH_TITLE,
            'url': ARCH_URL,
            'accessedAt': TODAY,
        },
    },
    'mine-audit-v25-de-riegelmine-44': {
        'rows': [
            ('Обозначение', 'Riegelmine 44; R.Mi. 44; Bar Mine 44'),
            ('Тип', 'противотанковая мина (bar mine), Германия, конец Второй мировой войны'),
            ('Отношение к Riegelmine 43', 'поздняя модификация bar mine 43 (пар. 66), похожая по '
                                          'виду, но проще по конструкции'),
            ('Корпус', 'без лотка и крышки (в отличие от Riegelmine 43)'),
            ('Гнёзда взрывателей', 'пять: по одному на каждом конце, одно в центре сверху и два '
                                    'внизу'),
            ('Основные взрыватели', 'нижние гнёзда — основные, под взрыватели Tellermine 42 или 43, '
                                    'вставляемые вверх дном и прикрытые нажимной пластиной'),
            ('Выпуск', 'по TM 5-223C — только как экспериментальный образец'),
            ('Масса и габариты', 'в TM 5-223C не приведены'),
        ],
        'note': 'Значения — TM 5-223C, German Mine Warfare Equipment (1952), § 68 «Bar Mine 44 '
                '(Riegelmine 44; R.Mi. 44)», стр. 89. Числовых характеристик (§ 68) не содержит, '
                'поэтому таблица описательная; параметры Riegelmine 43 (§ 66) к этой модели не '
                'переносились.',
        'source': None,
    },
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    cards = {card['id']: card for card in data['cards']}
    for cid in DATA:
        if cid not in cards:
            raise RuntimeError('нет карточки: ' + cid)
        if '\n| ' in cards[cid]['body']:
            raise RuntimeError('%s: таблица уже есть' % cid)

    for cid, spec in DATA.items():
        card = cards[cid]
        card['body'] = insert_before_notes(card['body'],
            ['## Характеристики', table(spec['rows']), spec['note']])
        if spec.get('source'):
            ids = {s['id'] for s in card['sources']}
            if spec['source']['id'] not in ids:
                card['sources'].append(spec['source'])
        card['verifiedAt'] = TODAY
        print('%-28s строк: %d' % (cid, len(spec['rows'])))

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'enriched': len(DATA), 'catalogVersion': VERSION, 'cards': len(data['cards']),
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
