#!/usr/bin/env python3
"""Fill mines-naval cards from what their own sources already print (catalog 327).

Eighteen cards of the category had no «Характеристики» section. Two groups of them have a source
that can actually be read here:

* eight cards are the «Военная энциклопедия» (Сытин, 1911—1915) article «Мины заграждения». The
  article itself is a wikisource page and there is no copy of it in the repository, but these
  cards were written from it and already carry its figures in prose: «заряд 30–50 пудов»,
  «заряд в 5 пудов», «запас плавучести 5–7 пудов», «заряд из 2 пудов влажного пироксилина»,
  «заряд влажного пироксилина (3–4 пуда)», «5–6 минут», «наклон в 30°». Those figures were never
  put into a table, so the cards read as short and are hard to compare. Nothing new is claimed:
  every row is the figure the card already states, with the conversion the source's own unit
  implies (1 пуд = 16,38 кг), and the row says the conversion is a conversion. Five sibling cards
  of the same article were handled exactly this way in catalog 304;
* one card, СРМ, cites page 156 of «Информационно-справочный материал 2025.pdf», which is in the
  repository and prints a «ТАКТИКО – ТЕХНИЧЕСКИЕ ХАРАКТЕРИСТИКИ» block.

The other nine cards (МНП, МШМ, МТПК-2, ПЛТ-4М, ПЛТ-5, ПЛТ-6, ПМР-2М, ПМР-2У, УДМ-М) cite
oboron-prom.ru, gidropribor.ru, allmines.net, submarine-at-war.ru and kpma.smtu.ru; none of those
pages is in the repository, and the cards themselves carry no figures at all, so those cards are
left alone.
"""
import argparse
import io
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build, ROOT  # noqa: F401
from apply_historical_mines_304 import NL, insert_before_notes, table, write_short_report

VERSION = 327
SQLITE_PIN = (3, 45, 1)

PUD = 16.38  # 1 пуд = 16,38 кг


def poods(low, high=None):
    if high is None:
        return 'около %s кг (1 пуд = 16,38 кг)' % round(low * PUD, 1)
    return 'около %s—%s кг (1 пуд = 16,38 кг)' % (round(low * PUD, 1), round(high * PUD, 1))


# ---------------------------------------- «Военная энциклопедия», статья «Мины заграждения»
VES = {
    'ves-mine-bottom': [
        ('Тип', 'донная, как правило обсервационная'),
        ('Заряд', '30—50 пудов взрывчатого вещества'),
        ('Заряд, пересчёт', poods(30, 50)),
        ('Управление взрывом', 'с берега, когда судно оказывалось в сфере разрушительного '
                               'действия мины'),
        ('Способ определения момента', 'засечки с наблюдательных пунктов'),
        ('Автоматический взрыв', 'плавучие электроконтактные приспособления на специальных '
                                 'буйках'),
    ],
    'ves-mine-electrocontact': [
        ('Тип', 'плавучая, электроконтактная'),
        ('Корпус', 'стальной, склёпанный или сваренный из листов'),
        ('Заряд', '5 пудов взрывчатого вещества'),
        ('Заряд, пересчёт', poods(5)),
        ('Запас плавучести', '5—7 пудов'),
        ('Запас плавучести, пересчёт', poods(5, 7)),
        ('Связь с берегом', 'кабель на береговую минную станцию'),
        ('Перевод в опасное и безопасное положение', 'включением боевой электрической батареи '
                                                     'на берегу'),
        ('Взрыв', 'автоматический, при замыкании контакта ударом или наклоном мины судном'),
    ],
    'ves-mine-electroimpact': [
        ('Тип', 'электроударная (гальваноударная)'),
        ('Питание', 'электрическая батарея в самой мине или возле неё'),
        ('Связь с берегом', 'отсутствует'),
        ('Замыкатели на крышке', '5 свинцовых колпаков со склянками жидкости'),
        ('Принцип замыкания', 'при ударе судна колпаки изгибаются, склянки ломаются, жидкость '
                              'заряжает батарею и ток взрывает запал'),
        ('Недостаток по источнику', 'поставленные мины обоюдоопасны, в отличие от '
                                    'электроконтактных, управляемых с берега'),
    ],
    'ves-mine-french': [
        ('Тип', 'ударная (Франция)'),
        ('Заряд', '2 пуда влажного пироксилина'),
        ('Заряд, пересчёт', poods(2)),
        ('Запальный стакан', 'сухой пироксилин'),
        ('Капсюль', 'гремучая ртуть'),
        ('Взрыватель', 'терочный'),
        ('Передача на терку', 'тяжёлый свинцовый шар на шёлковом шнуре, удерживаемый подставкой'),
        ('Предохранитель при постановке', 'кусок сахара, удерживающий подставку: в воде сахар '
                                          'таял и подставка опускалась'),
        ('Угол наклона для срабатывания', '30°'),
    ],
    'ves-mine-fulton': [
        ('Год и автор', '1804, американец Фультон'),
        ('Заряд', 'порох в металлической оболочке'),
        ('Положение в воде', 'плавала на определённом расстоянии от поверхности воды'),
        ('Удержание на месте', 'специальный якорь'),
        ('Взрыв', 'от толчка корпуса судна о мину'),
        ('Состав по рисунку источника', 'A — коробка с ударным механизмом; B — металлический '
                                        'корпус с порохом; C — деревянный ящик с пробкой, '
                                        'сообщающий плавучесть; D — минреп; E — груз; F — якорь'),
    ],
    'ves-mine-nobel': [
        ('Год', '1854'),
        ('Близость по источнику', 'очень близка к мине Якоби'),
        ('Применение', 'заграждение северного Кронштадтского рейда в кампанию 1854 г.'),
        ('Недостатки первых образцов по источнику', 'малые заряды, плохие якоря, сложная и '
                                                    'опасная постановка'),
        ('Направление развития', 'последующие типы развивались в сторону устранения этих '
                                 'недостатков'),
    ],
    'ves-mine-spherical': [
        ('Тип', 'сферическая ударная, развитие типа мины Герца'),
        ('Корпус', 'шар'),
        ('Заряд', 'влажный пироксилин, 3—4 пуда'),
        ('Заряд, пересчёт', poods(3, 4)),
        ('Замыкатели на крышке', '5 втулок с углецинковыми батарейками, поверх них '
                                 'навинчиваются колпаки со склянками Герца'),
        ('Горловина', 'для заряжания и осмотра; через неё в зарядную камору укладывались '
                      'лекальные шашки пироксилина'),
        ('Предохранитель', 'соляной разъединитель в донышке: пока сахар между пластинками '
                           'контакта не растаял, стержень не мог замкнуть цепь'),
        ('Время таяния сахара', '5—6 минут'),
    ],
    'ves-mine-ubichini': [
        ('Год и автор', '1870, итальянец Убичини'),
        ('Тип по источнику', 'первая гальваноударная мина'),
        ('Главное отличие от ударных мин', 'электрический прибор взрыва'),
        ('Состав прибора взрыва', 'батарея Лекланше, проводники через катушку Румкорфа, ряд '
                                  'контактов в запале'),
        ('Срабатывание', 'при ударе судна сминаются колпачки, прикрывающие контакты A и B; '
                         'контакты замыкают ток, и заряд C воспламеняется'),
        ('Безопасность при постановке', 'проводники выводились наружу и соединялись сростком D '
                                        'лишь после постановки мины'),
    ],
}

# ------------------------------------- «Информационно-справочный материал 2025.pdf», печатные ТТХ
SRM = [
    ('Тип', 'сплавная, речная, контактная'),
    ('Масса', '40 кг'),
    ('Масса ВВ', '20 кг (тротил)'),
    ('Время замедления', 'от 5 мин до 40 мин'),
    ('Диаметр', '310 мм'),
    ('Высота с взрывателем и штангой', '1,8—2,4 м'),
    ('Усилие срабатывания', '0,25—0,6 кгс'),
    ('Время самоликвидации', 'от 6 ч до 16 суток'),
    ('Замыкатели по устройству', 'шесть боковых замыкателей и центральный замыкатель со штангой'),
    ('Состав по устройству', 'корпус, заряд ВВ, дополнительный детонатор, поплавок, замыкатели, '
                             'предохранительное устройство, элемент необезвреживаемости, '
                             'самоликвидатор ЧМВ-16, источник тока, КД-8А'),
    ('Взведение', 'после погружения вода через отверстия в крышке растворяет сахарную шашку, и '
                  'шток замыкает контакты электровзрывной цепи'),
]

NOTE_VES = ('Строки собраны из тех цифр и формулировок, которые уже напечатаны в описании этой '
            'карточки: источник — «Военная энциклопедия» (Сытин, 1911—1915), статья «Мины '
            'заграждения». Новых данных таблица не добавляет. Единицы оставлены как в источнике; '
            'там, где стоит пересчёт пудов в килограммы, это пересчёт (1 пуд = 16,38 кг), а не '
            'печатное значение, и строка помечена словом «пересчёт». {extra}')

NOTE_SRM = ('Характеристики переписаны со страницы 156 «Информационно-справочный материал '
            '2025.pdf», указанной в источнике карточки. Там напечатан блок «ТАКТИКО – ТЕХНИЧЕСКИЕ '
            'ХАРАКТЕРИСТИКИ»; строки таблицы — его строки, две последние взяты из разделов '
            '«Устройство» и «Принцип действия» на той же странице и названы так прямо. {extra}')

EXTRA = {
    'ves-mine-bottom': ('Число «30—50 пудов» напечатано в описании как заряд донных мин вообще, а '
                        'не одного образца; интервал пересчитан целиком, обе границы.'),
    'ves-mine-nobel': ('По этой мине источник не печатает ни массы заряда, ни габаритов: в '
                       'описании карточки цифр нет вовсе. Поэтому в таблице только качественные '
                       'строки, ни одна цифра не подставлена — в том числе из описания мины '
                       'Якоби, к которой она по источнику близка.'),
    'ves-mine-fulton': ('Масса заряда в описании карточки не названа — источник её не печатает; '
                        'в таблицу перенесены только год, положение в воде и состав по рисунку.'),
    'ves-mine-ubichini': ('Ни массы заряда, ни габаритов источник в описании карточки не '
                          'называет; в таблице только год, тип и состав прибора взрыва.'),
    'ves-mine-electroimpact': ('Ни массы заряда, ни габаритов в описании карточки нет; в таблице '
                               'только тип, питание и число замыкателей, как напечатано.'),
}

# ---------------------------------------------------------------- без локального источника
NO_LOCAL_SOURCE = [
    'mine-audit-v26-su-mnp',
    'mine-audit-v26-su-mshm',
    'mine-audit-v26-su-mtpk-2',
    'mine-audit-v26-su-plt-4m',
    'mine-audit-v26-su-plt-5',
    'mine-audit-v26-su-plt-6',
    'mine-audit-v26-su-pmr-2m',
    'mine-audit-v26-su-pmr-2u',
    'mine-audit-v26-su-udm-m',
]


def strip_section(body):
    mark = '## Характеристики'
    while mark in body:
        at = body.find(mark)
        end = body.find(NL + '## ', at + len(mark))
        body = body[:at] + (body[end + 1:] if end > 0 else '')
    return body


def fill(cards, card_id, blocks, count, changed, missing, where):
    card = cards.get(card_id)
    if card is None:
        missing.append(card_id)
        return
    card['body'] = insert_before_notes(strip_section(card['body']), blocks)
    changed.append((card_id, card['title'], count, where))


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

    for card_id, rows in VES.items():
        note = NOTE_VES.format(extra=EXTRA.get(card_id, '')).strip()
        fill(cards, card_id, ['## Характеристики', table(rows), note], len(rows), changed,
             missing, 'ВЭС, «Мины заграждения» (по описанию карточки)')

    note = NOTE_SRM.format(extra='').strip()
    fill(cards, 'pdf198-4-9259951d9222', ['## Характеристики', table(SRM), note], len(SRM),
         changed, missing, 'ИСМ 2025, стр. 156')

    print('карточек получило таблицу:', len(changed))
    for card_id, title, rows, where in changed:
        print('  %-34s %-30s %2d строк  %s' % (card_id, title[:28], rows, where))
    print(NL + 'без локального источника, оставлено как было:')
    for card_id in NO_LOCAL_SOURCE:
        card = cards.get(card_id)
        print('  %-34s %s' % (card_id, card['title'][:44] if card else 'НЕТ В КАТАЛОГЕ'))
    if missing:
        raise RuntimeError('Нет в каталоге: ' + ', '.join(missing))
    if len(changed) + len(NO_LOCAL_SOURCE) != 18:
        raise RuntimeError('группа расписана не полностью: %d + %d'
                           % (len(changed), len(NO_LOCAL_SOURCE)))

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'changed': len(changed), 'shortArticlesLeft': len(short),
              'catalogVersion': VERSION}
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
