#!/usr/bin/env python3
"""Add Shahed-136 / Geran-2 and fill the radio and performance tables of three UAV cards (360).

Source: the open collection «Методички ВСУ про БПЛА» (techuav.github.io, mirror of the Telegram
channel «ТЭЧ БпЛА | FPV»), which republishes Ukrainian methodological publications translated by
the project «Народный перевод». Three documents were used:

1. **«Борьба с беспилотными летательными аппаратами иранского производства "камикадзе"
   Shahed-136 ("Герань-2")»**. First published by the Command of the Ground Forces of Ukraine
   (ВП 7-(01).03.01) in October 2022, translated in November—December 2022. It carries the only
   consolidated data block for this UAV in the whole collection: range, guidance, altitude,
   speed, length, wingspan, mass, warhead mass, engine and the launch method.
2. **«Радиоэлектронное противодействие беспилотным летательным аппаратам "Ланцет"»**
   (ПВП 3-00(27)253, February 2023, translated May 2023) — the Ланцет-1 / Ланцет-3 table with
   speed, endurance, range, altitude, control frequencies, warhead mass, engine, launch method,
   take-off mass, fuze type and warhead type, plus the KTRL module description.
3. **«РЭБ против российских БПЛА»** (a 2022 Ukrainian handbook by veterans, translated; the copy
   on the site is the 2024 revision) — a summary table of channel ranges per UAV type, which is
   the only place in this collection where Орлан and ZALA channels are stated as numbers.

What this batch does and does not do:

* **One new card** — «Shahed-136 / Герань-2». The catalog had no card for this UAV at all: only
  the class card «Ударные БПЛА одностороннего действия», which deliberately refuses to give
  dimensions for a class. So the new card fills a real gap rather than duplicating the class.
* **Three enriched cards** — «Ланцет», «Орлан-10», «ZALA Z-16». Each gets a separate section
  named after its document, so the new figures never blend into the rows the cards already
  carry from manufacturer pages.
* **No suppression technique.** The Ukrainian documents are written as EW manuals: they name
  suppression bands, the number of jamming modules needed, and how to place a station. None of
  that is transferred. Only device characteristics are used — channel ranges, mass, endurance —
  because they describe the UAV, not a way of fighting it. The cards say so explicitly.
* **Confidence is kept as the source states it.** The Ланцет document calls the video channel of
  the 2024 handbook «не подтверждено», the handbook itself says the telemetry suppression
  effectiveness «не доказана», and Орлан's 860—960 МГц band is marked «на практике не
  встречались». Those remarks stay in the cards instead of being flattened into clean numbers.
* **Version scope is stated.** The Ланцет card is about the ZALA family and its export execution
  Z-52E; the Ukrainian table covers Ланцет-1 and Ланцет-3. No identity between Z-52E and either
  index is claimed, because neither source establishes one.
"""
import argparse
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, insert_before_notes, table, write_short_report

VERSION = 360
SQLITE_PIN = (3, 45, 1)
ACCESSED = '2026-12-06'
SITE = 'https://techuav.github.io/ТЭЧ_БпЛА_FPV/Методички_всу_про_бпла/'
H_SHAHED = 'https://techuav.github.io/ТЭЧ_БпЛА_FPV/Методички_всу_про_бпла/' \
           'Борьба_с_иранскими_БПЛА_Shahed_136_Народныи_перевод.html'
H_LANCET = 'https://techuav.github.io/ТЭЧ_БпЛА_FPV/Методички_всу_про_бпла/' \
           'Противодеиствие_БПЛА_Ланцет_Народныи_перевод.html'
H_REB = 'https://techuav.github.io/ТЭЧ_БпЛА_FPV/Методички_всу_про_бпла/' \
        'РЭБ_против_россииских_БПЛА.html'

DOC_SHAHED = ('«Борьба с беспилотными летательными аппаратами иранского производства '
              '«камикадзе» Shahed-136 («Герань-2»)». Методические рекомендации, первоначально '
              'изданы Командованием Сухопутных войск ВСУ (ВП 7-(01).03.01) в октябре 2022 года; '
              'неофициальный перевод проекта «Народный перевод», ноябрь—декабрь 2022 года')
DOC_LANCET = ('«Радиоэлектронное противодействие беспилотным летательным аппаратам «Ланцет». '
              'Методические рекомендации, первоначально изданы ГУ РЭБ и кибернетической борьбы '
              'Генштаба ВСУ (ПВП 3-00(27)253) в феврале 2023 года; неофициальный перевод проекта '
              '«Народный перевод», май 2023 года')
DOC_REB = ('«РЭБ против российских БПЛА». Украинское пособие по отслеживанию и подавлению '
           'комплексами РЭБ российских БПЛА, издание 2022 года; на сайте — редакция 2024 года, '
           'перевод проекта «Народный перевод»')

UKR_NOTE = ('Оба документа — украинские ведомственные методички, изданные для противодействия '
            'этим аппаратам, поэтому их числа являются оценкой противной стороны, а не заводскими '
            'данными. Значения перенесены без пересчёта, пометки о достоверности сохранены так, '
            'как они стоят в источнике. Тактические рекомендации по подавлению (полосы, число '
            'блоков, размещение станций) в карточку не переносились: это способ борьбы, а не '
            'характеристика изделия.')

# --------------------------------------------------------------- Shahed-136 ----
SHAHED_ROWS = [
    ('Тип', 'одноразовый ударный беспилотный аппарат («камикадзе»)'),
    ('Назначение по источнику', 'поражение наземных неподвижных объектов наведением и контактным '
                                'подрывом боевой части'),
    ('Изготовитель по источнику', 'Shahed Aviation Industries Research Center'),
    ('Дальность полёта', 'до 1500 км'),
    ('Система наведения', 'инерциальная'),
    ('Высота полёта', 'от 60 до 4000 м'),
    ('Скорость полёта', 'около 180 км/ч'),
    ('Длина', '3,3 м'),
    ('Размах крыльев', '3 м'),
    ('Масса аппарата', '200 кг'),
    ('Масса осколочно-фугасной боевой части', '40 кг'),
    ('Двигатель', 'MD 550'),
    ('Пуск', 'с мобильной пусковой установки, замаскированной в кузове грузового автомобиля '
             'гражданского назначения; залпом до пяти аппаратов'),
    ('Управление в полёте', 'отсутствует: средства связи не установлены, полётное задание '
                            'закладывается заранее'),
]

SHAHED_NOTE = ('Единственный сводный блок характеристик по этому аппарату в собранных материалах — '
               'методические рекомендации ВСУ 2022 года; заводской документации ни по Shahed-136, '
               'ни по «Герань-2» в репозитории нет. Поэтому все строки таблицы — данные '
               'противной стороны, полученные по изучению применённых аппаратов, а не паспорт '
               'изготовителя. Отдельно источник отмечает, что аппарат не оснащён средствами '
               'связи: управлять им в реальном времени и менять полётное задание нельзя, а '
               'подготовка к пуску выполняется в полевых условиях загрузкой задания с ноутбука '
               'или планшета. По оценке того же источника аппарат заметен визуально и акустически '
               'из-за размеров и шума двигателя, а боевая часть слабее, чем у другого '
               'высокоточного оружия, поэтому для поражения одной цели обычно требуется '
               'несколько аппаратов. Соотношение обозначений «Shahed-136» и «Герань-2» в '
               'карточке не пересматривается: класс одноразовых ударных аппаратов и вопрос '
               'атрибуции российского варианта разобраны в отдельной карточке «Ударные БПЛА '
               'одностороннего действия: проверка атрибуции», где приведено исследование '
               'Conflict Armament Research 2023 года по физическим образцам. Документ издан в '
               '2022 году, поэтому его данные относятся к аппаратам того периода. Источник — %s. '
               % DOC_SHAHED)

SHAHED_BODY = NL.join([
    '## Описание', '',
    'Shahed-136 — иранский одноразовый ударный беспилотный аппарат, известный также под '
    'обозначением «Герань-2» в российском варианте. По методическим рекомендациям Командования '
    'Сухопутных войск ВСУ аппарат предназначен для поражения наземных неподвижных объектов '
    'наведением и контактным подрывом боевой части; изготовитель назван как Shahed Aviation '
    'Industries Research Center. Запуск выполняется с мобильной пусковой установки, '
    'замаскированной в кузове грузового автомобиля гражданского назначения, залпом до пяти '
    'аппаратов.', '',
    '## Применение', '',
    'Аппарат летит по заранее заложенному маршруту: средства связи на нём не установлены, '
    'поэтому управление в реальном времени и изменение полётного задания невозможны. Подготовка '
    'к пуску, по тому же источнику, выполняется в полевых условиях загрузкой полётного задания '
    'с портативного компьютера — ноутбука или планшета. Тактика применения не предусматривает '
    'поражения подвижных целей.', '',
    '## Демаскирующие признаки', '',
    'По оценке источника аппарат является заметным объектом для визуального и акустического '
    'обнаружения из-за своих размеров и громкой работы двигателя. Боевая часть оценивается как '
    'менее мощная, чем у другого высокоточного оружия, поэтому для поражения одной цели обычно '
    'требуется применить несколько аппаратов.', '',
    '## Характеристики', '', table(SHAHED_ROWS), '',
    '## Примечания', '', SHAHED_NOTE,
])

# ------------------------------------------------------------------- Ланцет ----
LANCET_ROWS = [
    ('Диапазон скоростей', '80—110 км/ч — общее значение для обоих исполнений'),
    ('Продолжительность полёта', '30 мин у «Ланцет-1»; 40 мин у «Ланцет-3»'),
    ('Дальность полёта', '40—55 км у «Ланцет-1»; 48—66 км у «Ланцет-3»'),
    ('Высота полёта', '3000 м'),
    ('Диапазон частот канала управления', '868—870 и 902—928 МГц'),
    ('Масса боевой части', '1 кг у «Ланцет-1»; 3 кг у «Ланцет-3»'),
    ('Тип двигателя', 'электрический'),
    ('Способ запуска', 'катапульта'),
    ('Максимальная взлётная масса', '5 кг у «Ланцет-1»; 12 кг у «Ланцет-3»'),
    ('Тип взрывателя', 'неконтактный или контактный'),
    ('Тип боевой части', 'осколочно-фугасная; в столбце «Ланцет-3» та же ячейка источника '
                         'содержит слово «кумулятивная»'),
]
LANCET_RADIO = [
    ('Диапазон командно-телеметрической радиолинии', '868—870 и 902—928 МГц'),
    ('Трансиверы', 'две микросхемы XE1205I074 с двумя парами частотных фильтров B3725 и 3588, '
                   'настроенными на 868—870 и 902—928 МГц'),
    ('Усилитель мощности', 'ALM31122, выходная мощность 1 Вт, рабочий диапазон 700—1000 МГц'),
    ('Антенна командно-телеметрической радиолинии', 'штыревая, длина 15 см, выходит наружу через '
                                                    'отверстие в корпусе'),
    ('Модуль спутниковой навигации', 'u-blox LEA-M8S, приём сигналов GPS, Galileo, GLONASS и '
                                     'BeiDou'),
]
LANCET_NOTE = ('Таблица Ланцет-1 / Ланцет-3 и описание радиомодуля — %s. Карточка описывает '
               'семейство ZALA и его экспортное исполнение Z-52E, а таблица относится к индексам '
               '«Ланцет-1» и «Ланцет-3»; тождества между Z-52E и любым из этих индексов ни один '
               'источник не устанавливает, поэтому данные не смешаны: прежние строки карточки '
               'остались, новые стоят отдельным разделом. В строке «Тип боевой части» ячейка '
               'источника разбита на две строки так, что слово «кумулятивная» попадает под столбец '
               '«Ланцет-3»; это прочитано как указание на кумулятивную составляющую у «Ланцет-3», '
               'но сама вёрстка таблицы допускает и иное чтение, поэтому формулировка источника '
               'передана дословно. Про видеоканал: в украинском справочнике 2024 года он указан '
               'как 2170—2400 МГц со ссылкой на сходство с ZALA, а затем как 1100—1300 МГц по '
               'последним отчётам, причём автор помечает сведения как неподтверждённые, поэтому в '
               'таблицу этот канал не переносился. %s' % (DOC_LANCET, UKR_NOTE))

# -------------------------------------------------------------------- Орлан ----
ORLAN_ROWS = [
    ('Телеметрия и управление, основной диапазон', '894—926 МГц'),
    ('Телеметрия и управление, пульт', '970—1020 МГц, по отдельным сообщениям до 1040 МГц'),
    ('Телеметрия, ширина канала', '2, 4 и 5×2 МГц'),
    ('Видеоканал', '2300—2720 МГц (уточнение июля 2024 года; ранее указывалось 2300—2650 МГц)'),
    ('Ширина видеоканала', '3, 6, 10 и 12 МГц'),
    ('Диапазон, встречавшийся в обсуждениях', '860—930 МГц с возможностью доработки до 960 МГц; '
                                              'автор помечает, что на практике не встречал'),
    ('Навигация', 'модуль помехоустойчивый; по оценке автора, подавление имеет смысл от трёх '
                  'источников'),
]
ORLAN_NOTE = ('Сводная таблица «%s». Это наблюдения операторов РЭР по принятым сигналам, а не '
              'заводские данные: автор прямо оговаривает, что часть диапазонов встречалась в '
              'обсуждениях, но на практике не подтверждалась, и что канал видео может '
              'использоваться для управления даже при работающей телеметрии. Прежние строки '
              'карточки (изготовитель, максимальная взлётная масса экспортного «Орлан-10Е», '
              'исследование цепочки поставок) не удалялись и не пересчитывались. %s'
              % (DOC_REB, UKR_NOTE))

# --------------------------------------------------------------------- ZALA ----
ZALA_ROWS = [
    ('Телеметрия', '868, 870, 902 и 915 МГц'),
    ('Ширина канала телеметрии', 'около 200 кГц'),
    ('Видеоканал', '2150—2400 МГц; в сводной таблице уточнено как 2170—2400 МГц'),
    ('Ширина видеоканала', 'около 4 МГц'),
    ('Видеоканал, минимальное наблюдение', '1062—1069 МГц — минимально низкий зафиксированный '
                                          'видеосигнал, сходный с SuperCam'),
    ('Навигация', 'стандартный модуль; по оценке автора, подавлять навигацию обязательно'),
]
ZALA_NOTE = ('Сводная таблица «%s». Как и по Орлану, это наблюдения по принятым сигналам: автор '
             'отдельно оговаривает, что эффективность подавления по телеметрии не доказана, и '
             'что рекомендации по видеоканалу расходятся — подавлять прицельно или широко. В '
             'карточку перенесены только диапазоны, без этих рекомендаций. Строка о минимальном '
             'наблюдении 1062—1069 МГц относится к сигналу, который автор описывает как сходный с '
             'SuperCam, то есть его принадлежность конкретному аппарату ZALA не установлена. '
             'Прежние строки карточки (Z-16E, масса 12 кг, варианты съёмки) не изменялись. %s'
             % (DOC_REB, UKR_NOTE))

ENRICH = [
    ('svo-lancet-loitering-munition',
     ['## По методическим рекомендациям ВСУ (2023)', table(LANCET_ROWS),
      '## Радиолинии по тому же источнику', table(LANCET_RADIO),
      '## Примечания', LANCET_NOTE]),
    ('svo-orlan-10-family',
     ['## Радиоканалы по украинскому справочнику (2024)', table(ORLAN_ROWS),
      '## Примечания', ORLAN_NOTE]),
    ('svo-zala-z16-family',
     ['## Радиоканалы по украинскому справочнику (2024)', table(ZALA_ROWS),
      '## Примечания', ZALA_NOTE]),
]

NEW_ID = 'svo-shahed-136-geran-2'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    cards = {card['id']: card for card in data['cards']}
    if NEW_ID in cards or any(c['title'] == 'Shahed-136 / Герань-2' for c in data['cards']):
        raise RuntimeError('карточка уже есть: ' + NEW_ID)

    for card_id, blocks in ENRICH:
        card = cards.get(card_id)
        if card is None:
            raise RuntimeError('нет карточки ' + card_id)
        if blocks[0] in card['body']:
            raise RuntimeError('раздел уже есть в ' + card_id)

    new_card = {
        'rowid': max(c['rowid'] for c in data['cards']) + 1,
        'id': NEW_ID,
        'section': 'SVO',
        'categoryId': 'uav-identification',
        'title': 'Shahed-136 / Герань-2',
        'summary': ('Shahed-136 («Герань-2») — иранский одноразовый ударный БПЛА: масса 200 кг, '
                    'боевая часть 40 кг, дальность до 1500 км, скорость около 180 км/ч, '
                    'инерциальное наведение, двигатель MD 550.'),
        'body': SHAHED_BODY,
        'thumbnailPath': None,
        'contentStatus': 'source_only',
        'reviewedAt': None,
        'archived': 0,
        'modelStatus': 'source-listed',
        'sourceGrade': 'B',
        'verifiedAt': None,
        'tags': ['Shahed-136', 'Герань-2', 'камикадзе', 'ударный БПЛА', 'Иран', 'БПЛА',
                 'дрон-камикадзе'],
        'countries': ['ir', 'ru'],
        'images': [],
        'sources': [{
            'id': NEW_ID + '-vp-7-01-03-01',
            'title': DOC_SHAHED + '. Открытая публикация в коллекции «Методички ВСУ про БПЛА»',
            'url': H_SHAHED,
            'accessedAt': ACCESSED,
        }],
        'searchProjection': 'reader',
    }

    print('новая карточка: %s | строк: %d' % (NEW_ID, len(SHAHED_ROWS)))
    for card_id, blocks in ENRICH:
        rows = blocks[1].count('\n| ') + 1
        print('обогащается: %-32s +%d строк' % (card_id, rows))
    print('намеренно не перенесено: рекомендации по подавлению, полосы и число блоков РЭБ; '
          'неподтверждённый видеоканал «Ланцета»; SuperCam и Элерон (в источниках только частоты)')

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0

    data['cards'].append(new_card)
    for card_id, blocks in ENRICH:
        card = cards[card_id]
        card['body'] = insert_before_notes(card['body'], blocks)
        source_id = card_id + '-ukr-methodic'
        if not any(s.get('id') == source_id for s in card['sources']):
            doc = DOC_LANCET if card_id == 'svo-lancet-loitering-munition' else DOC_REB
            url = H_LANCET if card_id == 'svo-lancet-loitering-munition' else H_REB
            card['sources'].append({
                'id': source_id,
                'title': doc + '. Открытая публикация в коллекции «Методички ВСУ про БПЛА»',
                'url': url,
                'accessedAt': ACCESSED,
            })

    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'newCards': 1, 'enriched': len(ENRICH), 'shortArticlesLeft': len(short),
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
