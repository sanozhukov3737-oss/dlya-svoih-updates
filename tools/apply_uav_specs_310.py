#!/usr/bin/env python3
"""Give UAV cards the figures printed on their own page of the handbook (catalog 310).

240 cards in `uav-identification` cite «Справочник по БПЛА Украины май 2026.pdf» page by page.
An automatic sweep was tried first and rejected: the handbook runs several drones per page and
often starts the next heading in the last lines of a page, so a page-based extractor hands one
article's numbers to its neighbour (on the page cited for Домаха the only figures belong to the
previous drone and to «Safety 2»; on the page cited for Котигорошко the next heading
«Stranger X30» carries its own block).

So each row here was read off the article named in the card, delimited by its heading and the
next heading, not by the page. Fifteen cards are covered in this batch; the rest of the group
needs the same treatment in further passes.

Cards whose article prints no figures at all — Домаха, Довбуш Т-20, Рама, «Черкасидронбуд» —
get no section, and SAKER SCOUT is held back because its article could not be delimited cleanly.
They are listed in the report instead.

Where the handbook states a value only in words («Время полета: ∞» for the tethered Демон-Т),
the wording is kept as printed and the reason is explained in the footnote.
"""
import argparse
import io
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build, ROOT
from apply_historical_mines_304 import NL, insert_before_notes, table, write_short_report

VERSION = 310
SQLITE_PIN = (3, 45, 1)
PDF_NAME = 'Справочник по БПЛА Украины май 2026.pdf'

UAVS = {
    'pdf198-8-dbd60c56d6eb': (33, 'Дрон-камикадзе «Литаган»', [
        ('Вес аппарата', '4 кг'),
        ('Полезная нагрузка', 'до 2 кг'),
        ('Размах крыльев', '1,7 м'),
        ('Мощность двигателя', '1300 Вт, электрический бесколлекторный'),
        ('Ёмкость АКБ', '10 800 мА·ч'),
        ('Дальность полёта', 'до 40 км'),
        ('Скорость', '100 км/ч'),
        ('Рабочая высота', 'до 500 м'),
        ('Автономность', '30 мин'),
    ]),
    'pdf198-8-91d722b0f579': (34, 'Дрон-камикадзе «Хрущ»', [
        ('Дальность действия', '10–20 км'),
    ]),
    'pdf198-8-b18b12a21981': (70, 'БПЛА-камикадзе «Котигорошко»', [
        ('Масса боевой части', '5 кг'),
        ('Дальность действия', '5–6 км; с ретранслятором «Довбуш Т-20» — до 50 км'),
        ('Себестоимость', '$750'),
        ('Планируемый выпуск', 'около 4000 дронов в месяц'),
    ]),
    'pdf198-8-94ede29a7379': (97, 'Барражирующий боеприпас ST-35 «Гром»', [
        ('Крейсерская скорость', '120 км/ч'),
        ('Прохождение 30 км', 'за 15 мин (для нормальных метеоусловий)'),
        ('Время в воздухе', 'не более 60 мин'),
        ('Высота полёта', 'более 500 м'),
        ('Производитель', 'НПП «Атлон Авиа»'),
    ]),
    'pdf198-8-377bcb82adda': (132, 'БПЛА коптер «Демон-Т»', [
        ('Масса полезной нагрузки', '5 кг'),
        ('Время полёта', '∞ — так в источнике; аппарат привязной, питание по кабелю'),
        ('Высота подъёма', '100 м'),
        ('Допустимая сила ветра', '10 м/с'),
        ('Производитель', 'A.Drones'),
    ]),
    'pdf198-8-a801d0f669ff': (165, 'БПЛА М-6-3 «Жайвир», М-6-3 «Жаворонок»', [
        ('Размах крыла', '2,98 м'),
        ('Полезная нагрузка', 'до 4 кг'),
        ('Стартовая масса', 'до 17 кг'),
        ('Мощность двигателя', '3,8 кВт'),
        ('Максимальная скорость', '160 км/ч'),
        ('Крейсерская скорость', '120 км/ч'),
        ('Длительность полёта', 'до 5 ч'),
        ('Радиус действия', 'до 80 км'),
        ('Рекомендуемая рабочая высота', '1000–1500 м'),
        ('Максимальная высота полёта', 'до 3000 м'),
        ('Расход топлива на крейсерском режиме', '0,8–1,0 кг/ч'),
        ('Длина разбега до отрыва (асфальт)', '60 м'),
        ('Производитель', 'УНЭЦБА «Вираж»'),
    ]),
    'pdf198-8-10b7cfbbc294': (188, 'БПЛА-камикадзе RAM UAV', [
        ('Масса боевой части', '3 кг, многоцелевая'),
        ('Время в воздухе', 'до 40 мин'),
        ('Дальность управления и передачи видео', 'до 30 км'),
        ('Длина', '1,8 м'),
        ('Размах крыла', '2,3 м'),
        ('Максимальный взлётный вес', '8 кг'),
        ('Запуск', 'с катапульты'),
    ]),
    'pdf198-8-ef2bfc3ecbb7': (189, 'БПЛА Poseidon H10 MkIII', [
        ('Схема', 'VTOL: четыре подъёмных мотора и маршевый двигатель'),
        ('Длина', '1,9 м'),
        ('Размах крыльев', '3,5 м'),
        ('Высота полёта', 'до 4 км'),
        ('Время полёта', '2 ч'),
        ('Максимальная дальность полёта', '150 км'),
        ('Зависание в вертолётном режиме', 'до 15 мин'),
        ('Передача видеосигнала по радиоканалу', 'до 50 км'),
        ('Оптическая камера', 'с 40-кратным увеличением, плюс тепловизионная'),
        ('Стоимость', '318 тыс. евро'),
    ]),
    'pdf198-8-953fe4df4de0': (195, 'БПЛА MiniShark (разведчик)', [
        ('Размах крыльев', '2,6 м'),
        ('Длина', '125 см'),
        ('Максимальная взлётная масса', '5 кг'),
        ('Радиус действия', '35 км'),
        ('Продолжительность полёта', '2 ч'),
        ('Крейсерская скорость', '55 км/ч'),
        ('Максимальная скорость', '120 км/ч'),
        ('Рабочая высота полёта', '1000 м'),
        ('Производитель', '«Укрспецсистемс» (UkrSpecSystems)'),
    ]),
    'pdf198-8-30c8a3808146': (197, 'БПЛА-камикадзе «Кобра» (COBRA)', [
        ('Дальность полёта', '300 км'),
        ('Размах крыльев', '3 м'),
        ('Длина', '2 м'),
        ('Взлётный вес', '40 кг'),
        ('Полезная нагрузка', '15 кг'),
        ('Максимальная скорость', '150 км/ч'),
    ]),
    'pdf198-8-ce08e60d047f': (202, 'БПЛА «D80-Discovery» (миноискатель)', [
        ('Взлётная масса', '170 кг'),
        ('Максимальный вес полезной нагрузки', '80 кг'),
        ('Длительность полёта', 'до 9 ч'),
        ('Практический потолок', 'до 2000 м'),
        ('Дальность полёта', 'до 900 км'),
        ('Максимальная скорость', '100–120 км/ч'),
        ('Длина', '3840 мм'),
        ('Размах крыльев', '6500 мм'),
        ('Взлётно-посадочная полоса', '250 м'),
        ('Объём двигателя', '250 см³'),
        ('Частота выборки магнитометра', '200 Гц'),
        ('Производитель', 'AeroDrone'),
    ]),
    'pdf198-8-a1176640dedb': (212, 'FPV-дрон-камикадзе «eBosh»', [
        ('Дистанция работы', '2/5 км'),
        ('Время пребывания в воздухе', '15 мин'),
        ('Полезная нагрузка', '0,5 кг'),
        ('Скорость', '150 км/ч'),
        ('Боеприпасы', 'термобарические, кумулятивные; может использоваться граната ВОГ-17'),
        ('Себестоимость', 'от $700 до $1500'),
    ]),
    'pdf198-8-6a267799e8ea': (217, 'FPV-дрон-камикадзе «KH-S7»', [
        ('Масса полезной нагрузки', '1 кг'),
        ('Дальность', 'до 7 км'),
        ('Производитель', 'ООО «Систем Графит Компани»'),
    ]),
    'pdf198-8-dc14d9aca820': (217, 'FPV-дрон-камикадзе «Гром», «Грiм»', [
        ('Тактический радиус', 'до 12 км'),
        ('Максимальная высота полёта', 'до 3000 м'),
        ('Производитель', 'ООО «Вна Трейд»'),
    ]),
    'pdf198-8-af77900a8316': (224, 'БПЛА-камикадзе «PEREMOHA»', [
        ('Радиус действия', 'до 8 км'),
        ('Масса полезного груза', '1,5 кг'),
        ('Ёмкость аккумуляторной батареи', '30 000 мА·ч'),
        ('Двигатели', 'Flash 2807'),
        ('Антенна', 'AKK pagoda'),
        ('Управление', 'ELRS 915 МГц'),
        ('Видеопередатчик', 'AKK Fx2 dominato'),
        ('Рама', 'MK4 7, 8" или Apex'),
        ('Цена', '$500'),
    ]),
}

# Карточки, у которых статья в справочнике без цифр либо не отделяется надёжно.
NO_FIGURES = {
    'pdf198-8-e780d1ada6f6': 'Домаха — в статье на стр. 40 чисел нет; цифры на стр. 39 относятся к предыдущему аппарату',
    'pdf198-8-78c6e6d00c21': 'Довбуш Т-20 — в статье только сообщение о начале серийного производства',
    'pdf198-8-3a1d74923290': 'Рама — в статье описана машина БТР-3КШ, ТТХ аппарата не приведены',
    'pdf198-8-52e5d9fafde8': 'FPV «Черкасидронбуд» — из чисел только цена $540',
    'pdf198-8-f27931239ed7': 'SAKER SCOUT — статья не отделяется от соседней, разбор отложен',
}

NOTE = ('Значения переписаны из статьи «{title}» справочника «' + PDF_NAME + '» (стр. {page}): '
        'текст взят от заголовка этой статьи до заголовка следующей, поэтому числа соседних '
        'аппаратов на той же странице в таблицу не попадают. Формулировки — из источника.')


def replace_note(body, note):
    mark = 'Значения переписаны'
    at = body.find(mark)
    if at < 0:
        return body
    end = body.find(NL + NL, at)
    return body[:at] + note + (body[end:] if end > 0 else NL)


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

    changed, missing = [], []
    for card_id, (page, title, rows) in UAVS.items():
        card = cards.get(card_id)
        if card is None:
            missing.append(card_id)
            continue
        note = NOTE.format(title=title, page=page)
        if '## Характеристики' in card['body']:
            card['body'] = replace_note(card['body'], note)
        else:
            card['body'] = insert_before_notes(card['body'], [
                '## Характеристики', table(rows), note])
        changed.append(card_id)

    print('карточек получило таблицу:', len(changed))
    for card_id in changed:
        page, title, rows = UAVS[card_id]
        print('  стр. %3d  %-44s %2d строк, %d символов'
              % (page, title[:44], len(rows), len(cards[card_id]['body'])))
    print('осталось без характеристик в этой партии:', len(NO_FIGURES))
    for card_id, why in NO_FIGURES.items():
        print('  ', card_id, '—', why)
    if missing:
        raise RuntimeError('Нет в каталоге: ' + ', '.join(missing))

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    if not changed:
        raise RuntimeError('Нечего записывать')
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'changed': len(changed), 'shortArticlesLeft': len(short),
              'catalogVersion': VERSION, 'heldBack': len(NO_FIGURES)}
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
