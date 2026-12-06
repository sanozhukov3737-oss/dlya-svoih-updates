#!/usr/bin/env python3
"""Fill six cards from books already in the repository (catalog 372).

Requested scope was 40 cards across `mines-antipersonnel`, `mines-naval`, `ied`, `mines-antitank`
and `mines-special`, filled from books the repository already holds. The audit came out small and
is worth stating plainly, because most of those 40 cards cannot be filled at all:

* **`mines-naval` (9), `mines-special` (6)** — their sources are web pages and exhibition notes
  (Allmines, «МПО — Гидроприбор», U.S. Army XM204). No book in `build/sources` covers УДМ-М, ПЛТ,
  ПМР-2М/2У, МНП, МТПК-2, МШМ or the Spider family.
* **`mines-antitank` (6)** — Type 84A/B/C, M-51, M-52 come from FM 3-34.2, Riegelmine 44 from
  TM 9-1985-2; neither PDF is in the repository. The one German mine the repository does have,
  «Riegelmine 43 (S.R.Mi. 43)» in «Инж. боеприпасы иностр армий», is **not** the card's item:
  the Riegelmine 44 card itself states that the 44 must not be shown as a 43 with a changed digit,
  so its 9,3 кг / 4 кг / 80 × 9,5 × 8 см were deliberately not copied over.
* **`mines-antipersonnel`** — of the 11 cards, only **PAD** is covered by a repository book: the
  same mine appears as «PJRAD (Projector Area Defence)» in «Иностранные мины 2».
* **`ied`** — «Справочник сапера Минлей» covers seven of the eight cards, but two of them say in
  the book itself that there are no characteristics yet («Мыльница»: «более подробной информации
  (ТТХ) пока нет»; «Пакет»: «технических характеристик пока нет»). Five are filled.

Six cards in total. Where the book gives a range or an approximate value, the card says so.
"""
import argparse
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, insert_before_notes, table, write_short_report

VERSION = 372
SQLITE_PIN = (3, 45, 1)
MINLEY = '«Справочник сапера “Минлей”» (2025), предоставленный PDF'
FOREIGN = '«Иностранные мины 2», предоставленный PDF'


def note(source, pages, extra=''):
    return ('Значения — %s, PDF-стр. %s; перенесены без пересчёта, пустые поля источника не '
            'заполнялись. %s'
            % (source, pages, (extra.strip() + ' ') if extra.strip() else ''))


DATA = {
    'eng-pdf-v7-102': (MINLEY, '10—11', [
        ('Тип', 'противопехотная фугасная мина, самодельная'),
        ('Корпус', '3D-печать, вытянутый брусковатый со скруглёнными гранями'),
        ('Длина', 'около 10—11 см'),
        ('Ширина и высота', '3,5—4 см'),
        ('Масса', '80—100 г после окончательной сборки'),
        ('Заряд ВВ', 'пластид (пластичное ВВ)'),
        ('Взрыватель', 'запал МД-5М, вкручиваемый во втулку'),
        ('Принцип срабатывания', 'задевание; ударник с пружиной, удерживаемый чекой и '
                                 'предохранительной пластинкой'),
        ('Маскировка', 'ветошь, глина с соломой, трава на клею'),
        ('Замечание источника', 'кустарное изготовление, поэтому масса и размеры могут '
                                'отличаться от экземпляра к экземпляру'),
    ], 'Внешне источник сравнивает изделие с уменьшенной ПТМ-3 и с футляром очков; среди '
        'сапёров встречаются названия «мыльница» и «эклер».'),
    'eng-pdf-v7-104': (MINLEY, '13', [
        ('Тип', 'противопехотная фугасная мина, самодельная'),
        ('Другие названия', '«Фляга», «Фунфырик»'),
        ('Корпус', '3D-печать, мягкий пластик'),
        ('Взрыватель', 'МД-9 или аналог'),
        ('Заряд ВВ', 'пластичное ВВ типа пластита, С-4'),
        ('Предохранитель', 'металлоэлемент, как у ПМН; время перерезания около 30 минут'),
        ('Способ применения', 'сброс с БПЛА; чека извлекается перед вылетом, в боевое положение '
                              'переводится после падения'),
        ('Сброс за вылет', 'до 20 мин одним квадрокоптером'),
    ], 'Габариты и масса в источнике не приводятся: он прямо пишет, что более точные '
        'характеристики пока не известны, а экземпляров в руки сапёров не попадало.'),
    'eng-pdf-v7-108': (MINLEY, '17', [
        ('Тип', 'противопехотная мина, самодельный аналог ПФМ-1'),
        ('Масса ВВ', 'около 10 г'),
        ('Заряд ВВ', 'пластичное ВВ типа ППВ-7'),
        ('Корпус', '3D-печать либо пластиковые пластины и клей'),
        ('Состав', 'электродетонатор, проволока, элемент питания типа «таблетка», кусок фольги, '
                   'картон'),
        ('Принцип действия', 'при наступании замыкаются контакты, импульс идёт на '
                             'электродетонатор'),
        ('Применение', 'сброс с БПЛА для дистанционного минирования'),
    ], 'Оценка «около 10 г» — формулировка источника.'),
    'eng-pdf-v7-110': (MINLEY, '19—20', [
        ('Тип', 'противопехотная мина, самодельная; прототип американской C3A1 (A2) «ELSIE» '
                'разработки 1962 года'),
        ('Корпус', '3D-печать'),
        ('Конструкция', 'подвижный верхний блок, зафиксированный чекой; при давлении блок '
                        'смещается и накалывает капсюль-детонатор'),
        ('Детонатор', 'предположительно от МДЗ 12,7 × 108'),
        ('Дополнительный заряд', 'ПВВ'),
        ('Установка', 'только вручную, рабочее положение вертикальное'),
        ('Порядок установки', 'открутить заглушку, извлечь заряд с детонатором, перевернуть его '
                              'капсюлем к накольному механизму, вставить обратно, закрутить '
                              'заглушку, вставить мину в прокол в земле до накольного механизма, '
                              'извлечь чеку'),
    ], 'Габариты и масса в источнике не приводятся. Источник отмечает, что из-за вертикального '
        'рабочего положения и невозможности разбрасывания вероятность массовой установки мала; '
        'в июле 2025 года появилось видео, где такие мины просто разбрасывают по полю.'),
    'eng-pdf-v7-114': (MINLEY, '50—52', [
        ('Тип', 'кустарная противопехотная мина, эрзац советской ПОМ-2'),
        ('Общее название', 'ПОМ-С («С» — самодельная); встречается маркировка «К-2», '
                           '«Бандера К-2»'),
        ('Масса мины общая', 'примерно 550 г'),
        ('Масса осколочной рубашки', 'около 230 г'),
        ('Масса ВВ', 'примерно 72—75 г (ПВВ-7, С-4 и подобные)'),
        ('Длина', '255 мм'),
        ('Внутренний диаметр', '32 мм'),
        ('Толщина трубки или пружины', '4 мм'),
        ('Максимальная ширина (размах стабилизатора)', '155 мм'),
        ('Длина нитей датчика цели', 'от 5 до 10 м; в поздних версиях 5—5,7 м'),
        ('Усилие на датчик цели для срабатывания', 'примерно 3—5 кг'),
        ('Питание', 'батарейка ААА'),
        ('Инициирование', 'ЭДП; корпус и осколочная рубашка на термоклее, детали на 3D-принтере'),
    ], 'Источник описывает и недостатки: при ударе мина может разломаться, на морозе батарейка '
        'садится, а трение кольца хвостовика иногда не даёт датчикам цели выйти.'),
    'mine-audit-v25-gb-pad': (FOREIGN, '13—14', [
        ('Тип', 'противопехотная осколочная мина направленного действия'),
        ('Полное название по источнику', 'PJRAD — Projector Area Defence, Великобритания'),
        ('Количество готовых осколков', '1600 шт.'),
        ('Дальность поражения живой силы', '50 м'),
        ('Высота зоны поражения на дальности 100 м', '3 м'),
        ('Угол разлёта осколков', '60 градусов'),
        ('Безопасная дальность в тыльную сторону', '16 м'),
        ('Назначение', 'поражение живой силы и небронированной военной техники готовыми '
                       'осколками'),
    ], 'Источник называет мину PJRAD (Projector Area Defence); в карточке она заведена как PAD '
        'с альтернативными обозначениями Padmine и L1E1 PJRAD — это одно и то же изделие, '
        'поэтому блок приведён как дополнение, а не как новая модель.'),
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    cards = {c['id']: c for c in data['cards']}

    missing = [cid for cid in DATA if cid not in cards]
    if missing:
        raise RuntimeError('нет карточек: ' + ', '.join(missing))
    ready = [cid for cid in DATA if '## Характеристики' in cards[cid]['body']]
    if ready:
        raise RuntimeError('таблица уже есть: ' + ', '.join(ready))

    for cid, (source, pages, rows, extra) in DATA.items():
        card = cards[cid]
        card['body'] = insert_before_notes(
            card['body'],
            ['## Характеристики', table(rows), '## Примечания', note(source, pages, extra)])
        print('%-24s %-38s строк: %d' % (cid, card['title'][:38], len(rows)))

    print('обогащено карточек:', len(DATA))

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'enriched': len(DATA), 'shortArticlesLeft': len(short),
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
