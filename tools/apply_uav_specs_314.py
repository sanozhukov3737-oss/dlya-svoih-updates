#!/usr/bin/env python3
"""Fifth UAV batch: the last cards whose articles print figures (catalog 314).

After this pass every card in `uav-identification` whose handbook article contains numbers has a
table. The remaining cards are listed in research/uav-rest-314/ with the reason each one has
nothing to fill from, so the group's state is recorded instead of being left looking unfinished.

Four cards that do sit next to numbers were still held back, because the numbers belong to
someone else or to nobody:

* the card «Реактивный ударный БПЛА-камикадзе» — its page carries the article about «Оса»,
  which is already covered by its own card;
* «Chief-1» — the only figures in its article belong to the VARTA DroneHunter kit described
  below it;
* «Raider-1» — the 14 000 m and 35 000 m in the article are the constructor's personal flying
  records, not the drone's characteristics;
* «Парадокс» — the handbook states its characteristics are not published and only assumes they
  are close to the Supercam S350M it copies; an assumption is not a measurement.
"""
import argparse
import io
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build, ROOT
from apply_historical_mines_304 import NL, insert_before_notes, table, write_short_report

VERSION = 314
SQLITE_PIN = (3, 45, 1)
PDF_NAME = 'Справочник по БПЛА Украины май 2026.pdf'

UAVS = {
    'pdf198-8-91c8df31a7b1': (211, 'БПЛА коптер «SkyKnight 2»', [
        ('Грузоподъёмность', '2,5 кг'),
        ('Режимы', 'разведка, наведение артиллерии, удар; бомбардировщик или камикадзе'),
        ('Автоматика', 'ИИ-алгоритмы и автономный полёт к цели по бортовому компьютеру'),
    ]),
    'pdf198-8-8eb9743fe7eb': (213, 'FPV-дрон-камикадзе «Колибри»', [
        ('Масса доставляемой взрывчатки', '1 кг'),
        ('Дальность', 'до 6 км'),
        ('Скорость', '170 км/ч'),
        ('Цена', '$320'),
        ('Выпуск на июль 2023 года', '2000 дронов в месяц'),
        ('Производитель', 'TAF Drones'),
    ]),
    'pdf198-8-25d8819d6cc6': (246, 'Ударный БПЛА «DORA»', [
        ('Тактический радиус', 'до 12 км'),
        ('Масса боевой части', '10 кг'),
        ('Производитель', 'ООО «ТІКЕТТО»'),
    ]),
    'pdf198-8-1f783f95b8c5': (256, 'БПЛА WarDog', [
        ('Автономность', '60 мин'),
        ('Дальность со связью', 'до 10 км'),
        ('Дальность в режиме автопилота', 'до 30 км'),
        ('Скорость', '12–15 м/с'),
        ('Устойчивость', 'разведка при подавлении GPS'),
    ]),
    'pdf198-8-07d210e670d7': (291, 'Ударный беспилотник-камикадзе UAS SETH', [
        ('Дальность полёта', 'от 40 до 70 км — по предварительным оценкам источника'),
        ('Масса боевой части', '5–8 кг'),
        ('Режим', 'полная автоматизация после запуска, автоматический захват цели'),
    ]),
    'pdf198-8-042dd9a3e358': (322, 'БПЛА X (перехватчик, ударный)', [
        ('Скорость', 'до 350 км/ч'),
        ('Масса боевой части', '800 г'),
        ('Схема', 'самолёт вертикального взлёта из композитных радиопрозрачных материалов'),
        ('Разработчик', 'UMITECH'),
    ]),
    'pdf198-8-31e227e87cf5': (331, 'Дрон-перехватчик STRILA', [
        ('Максимальная скорость', 'более 300 км/ч'),
        ('Длительность полёта', '15–20 мин'),
        ('Камеры', 'дневная и тепловизионная'),
        ('Стоимость', '99 500 грн (2,2 тыс. долл.) с января 2026 года, до снижения — 3,2 тыс. долл.'),
        ('Доля украинских комплектующих', 'около 70 %'),
        ('Разработчик', 'WIY Drones'),
    ]),
    'pdf198-8-9ce5e2811db5': (333, 'Дрон-перехватчик BUREWIY', [
        ('Максимальная скорость', '250 км/ч'),
        ('Высоты поражения', '1000–2000 м'),
        ('Связь', 'цифровая собственной разработки, видео Walksnail'),
        ('Разработчик', 'WIY Drones'),
    ]),
    'pdf198-8-71ae64265b67': (339, 'Дрон-перехватчик Хижак Shooter', [
        ('Рама', '10 дюймов'),
        ('Вооружение', 'подвесной модуль Shoter: шесть безоткатных стволов 12-го калибра'),
        ('Скорость облегчённой двухствольной версии', 'до 150 км/ч'),
        ('Стрельба', 'одиночными, очередями или из всех стволов сразу'),
        ('Разработчик', 'ООО «3Д-ТЕХНОЛОГИИ»'),
    ]),
    'pdf198-8-2fe0bca197a3': (392, 'Дрон-камикадзе «Бабай»', [
        ('Дальность полёта', 'до 60 км'),
        ('Полезная нагрузка', 'до 3 кг'),
        ('Радиосвязь', 'Crossfire / ELRS'),
        ('Видеосвязь', '1,2 ГГц / 5,8 ГГц'),
        ('Запуск', 'с руки или с катапульты'),
    ]),
    'pdf198-8-b515f03ddbd3': (397, 'БПЛА-камикадзе Stick M12', [
        ('Дальность действия', '70 км'),
        ('Длительность полёта', 'более часа'),
        ('Стоимость', 'около 2,4 тыс. долл.'),
        ('Двигатель', 'один электрический в задней части'),
        ('Производитель', 'United Military Solutions'),
    ]),
    'pdf198-8-b473cbf9d26a': (397, 'БПЛА-разведчик ZANZARA', [
        ('Дальность полёта', 'до 100 км'),
        ('Длительность полёта', 'до 2 ч'),
        ('Производитель', 'United Military Solutions'),
    ]),
    'pdf198-8-b0dd27d25200': (408, 'Ударный БПЛА «Шугай»', [
        ('Дальность полёта', 'более 50 км'),
        ('Задача', 'создание «kill-зоны» в глубине обороны противника'),
        ('Схема', 'FPV-формат с крылом, модульная под разные боеприпасы'),
    ]),
    'pdf198-8-c619f9addb72': (413, 'Дрон лазерного целеуказания R-34-T', [
        ('Тип', 'гексакоптер с модульной цифровой архитектурой'),
        ('Время подготовки к вылету', 'не более 10 мин'),
        ('Дальность действия', 'свыше 20 км'),
        ('Назначение', 'лазерная подсветка целей для артиллерии и авиации'),
        ('Разработчик', 'FRDM Group'),
    ]),
    'pdf198-8-519ca64288ca': (481, 'Разведывательный БПЛА «Зум 3.0»', [
        ('Радиус действия', 'до 15 км'),
        ('Время автономного полёта без нагрузки', 'до 1 ч'),
        ('Полезная нагрузка', 'до 3 кг, крепление с двойным сбросом'),
        ('Камера', 'гибридный зум 90-кратного увеличения'),
        ('Высота удержания позиции', 'до 250 м, модуль визуально-инерционной навигации'),
        ('Рама', '12 дюймов'),
        ('Разработчик', 'Frontline Robotics'),
    ]),
    'pdf198-8-0fd2c5082dde': (561, 'БПЛА «Luna NG»', [
        ('Взлётная масса', '40 кг'),
        ('Время в воздухе', '12 ч'),
        ('Дальность передачи данных', '100 км; с SatCom — до 300 км'),
        ('Максимальная высота полёта', '5 км'),
        ('Фюзеляж', 'CFRP — пластик, армированный углеродным волокном'),
        ('Двигатель', 'двухтактный двухцилиндровый малошумный ДВС'),
        ('Производитель', 'Rheinmetall, разработчик EMT Penzberg'),
    ]),
    'pdf198-8-44341794d3d5': (618, 'БПЛА Stream C', [
        ('Класс', 'I по классификации НАТО'),
        ('Максимальный взлётный вес', 'около 30 кг'),
        ('Полезная нагрузка', 'до 6 кг'),
        ('Время в воздухе', 'от 6 до 8 ч'),
        ('Высоты', 'до 3000 м'),
        ('Рабочая скорость', '80–130 км/ч'),
        ('Дальность передачи данных', 'до 150 км в зоне прямой видимости'),
        ('Запуск и посадка', 'пневматическая катапульта и парашют; есть версия VTOL'),
        ('Производитель', 'Threod Systems, Эстония'),
    ]),
    'pdf198-8-a364dbd694e5': (630, 'Дрон-перехватчик ARCZ RAM-1', [
        ('База', 'платформа FPV'),
        ('Масса пластической взрывчатки', 'до 150 г; основной способ — кинетическое поражение'),
        ('Высота набора', 'до 4000 м, с четырьмя твердотопливными реактивными двигателями'),
        ('Наведение', 'тепловизионная или дневная камера, модуль ARCZ Vector с функцией LMT'),
        ('Разработчик', 'Aerorozvedka, Чехия'),
    ]),
    'pdf198-8-58bb20e965c6': (631, 'Ударные беспилотники семейства MTS', [
        ('Модели', 'MTS05 — разведывательный, MTS25 — с ДВС для дальних миссий, '
                   'MTS40 — тяжёлая ударная платформа'),
        ('Боевая нагрузка MTS40', 'до 12 кг'),
        ('Выпуск', 'до 50 дронов в месяц'),
        ('Навигация', 'автономная на базе ИИ, без GPS'),
        ('Производитель', 'LPP Holding, Чехия'),
    ]),
    'pdf198-8-9ef6a4446ee2': (632, 'FPV-ударный Jan Žižka', [
        ('Управление', 'по оптоволоконному кабелю, опционально радиоуправление'),
        ('Длина катушки', 'до 25 км'),
        ('Первая партия', '200 аппаратов'),
        ('Срок от разборки образца до серии', 'около двух месяцев'),
        ('Организация', 'Spark, Чехия'),
    ]),
    'pdf198-8-0286798087b3': (634, 'Ударный беспилотник SAMJET', [
        ('Скорость полёта', '120–250 км/ч'),
        ('Дальность', '«до нескольких сотен километров» — так в источнике, число не названо'),
        ('Время в воздухе', '60–120 мин'),
        ('Старт', 'автономный, на ракетном ускорителе'),
        ('Производитель', 'завод Samel-90, Болгария'),
    ]),
    'pdf198-8-4fad2f6ff394': (648, 'Ударный дрон-ракета One Way Effector', [
        ('Масса боевой части', '40 кг'),
        ('Дальность', 'до 500 км'),
        ('Скорость', 'около 400 км/ч'),
        ('Двигатель', 'реактивный'),
        ('Планируемый выпуск', 'до 1000 единиц в месяц'),
        ('Разработчик', 'MBDA с Aviation Design'),
    ]),
    'pdf198-8-0a60b3826ca6': (704, 'Дрон-камикадзе Artemis ALM-20', [
        ('Дальность полёта', 'до 1600 км'),
        ('Масса боевой части', '40–45 кг'),
        ('Наведение', 'визуальное на базе ИИ и бортового компьютера Skynode N'),
        ('Двигатель', 'электрический'),
        ('Разработчик', 'Auterion с украинским партнёром'),
    ]),
    'pdf198-8-803f1468ea39': (719, 'БПЛА «Bayraktar Kızılelma»', [
        ('Максимальная скорость', 'до 0,9 М'),
        ('Боевой радиус', '930 км'),
        ('Максимальная взлётная масса', '6 т'),
        ('Полезная нагрузка', 'до 1,5 т'),
        ('Двигатель', 'АИ-322Ф (АИ-25ТЛТ)'),
        ('Выпуск', 'до 92 единиц в год'),
    ]),
}

HELD_BACK = {
    'pdf198-8-351538665e69': 'на странице статья об «Осе», у неё есть своя карточка',
    'pdf198-8-4d33bd7a9c1e': 'Chief-1 — единственные числа в статье относятся к комплекту VARTA DroneHunter',
    'pdf198-8-e0376f193101': 'Raider-1 — 14 000 м и 35 000 м это личные рекорды конструктора, а не ТТХ аппарата',
    'pdf198-8-335b891c3303': 'Парадокс — источник прямо пишет, что ТТХ не опубликованы, и лишь предполагает близость к Supercam S350M',
}

NOTE = ('Значения переписаны из статьи «{title}» справочника «' + PDF_NAME + '» (стр. {page}): '
        'текст взят от заголовка статьи до следующего заголовка, поэтому числа соседних '
        'аппаратов на той же странице в таблицу не попадают. Статья короткая — в таблице '
        'только те параметры, которые в ней есть.')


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
        print('  стр. %3d  %-44s %2d строк' % (page, title[:44], len(rows)))
    print('удержано, хотя числа рядом есть:', len(HELD_BACK))
    for card_id, why in HELD_BACK.items():
        print('  ', card_id, '—', why)
    if missing:
        raise RuntimeError('Нет в каталоге: ' + ', '.join(missing))

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'changed': len(changed), 'shortArticlesLeft': len(short), 'catalogVersion': VERSION}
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
