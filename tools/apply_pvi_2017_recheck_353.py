#!/usr/bin/env python3
"""Verify the cards already covered by the 2017 Perm textbook and fill their gaps (catalog 353).

Source: «Инженерные боеприпасы: учебное пособие» (Пономарёв, Анисимов, Синицын, Яренских; Пермь,
ПВИ войск национальной гвардии, 2017, 151 с.), djvu.online/file/ii9D4FABhZCPY. The scan has no text
layer, so the pages were read as images.

Batch 352 created МВЭ-НС from this book. The remaining topics already had cards, so they were left
alone there. This batch goes back through them and compares the book with what the cards say:

* **МУВ / МВУ-2 / МУВ-3 / МУВ-4** — page 56 prints one comparison table for all four executions:
  masses, body diameters, three lengths (bare, with МД-2, with МД-5М), long-arming times and the
  pull force of the Р- and Т-shaped safety pins. The card had four rows. Page 62 adds the МУВ-4
  striker travel of 5—8 мм before the long-arming mechanism releases.
* **МВЭ-72** — page 64 prints the full «Основные тактико-технические характеристики» block. The
  card had only a class row and took mass and size from GICHD.
* **ПМН** — page 8 gives 550 г / 200 г of TNT / 110 мм / 53 мм, while the card carries 580 г / 240 г
  NEQ / 112 мм / 55 мм from GICHD and HALO. Both sets are kept, each with its own source named: the
  book is an older edition and the discrepancy is not explained by either side.
* **МВЗ-57** — page 105 gives no figures of its own, only the purpose (mines laid by ПМР-3 and
  ПМЗ-4) and the note that its striker mechanism repeats МВ-57. The card's 92 мм / 0,44 кг come from
  CAT-UXO; the book's own МВ-57 figures (88 мм, 55 мм, 240 г, 40—110 кгс) are recorded next to them
  so the difference between the two indexes is visible.
* **МОН-90** — pages 45—46 describe the ready-made fragments (7 × 7 мм steel cylinders, 2 г each,
  two layers), the epoxy potting and the fuzes of the controllable variant.
* **МВН-80** — page 144 prints the full characteristics block, including the magnetic non-contact /
  contact type, the 30—100 кгс cover-shear force, the power source and the laying means.
* **ТМ-62 family** — page 109 prints one table for all seven executions. The cards already carry its
  masses and charge weights (earlier batches read the same figures from the 1979 edition), so only
  the rows they lack are added: case material, overall diameter, heights with МВШ-62 and its two
  extension rods, the ВВО-32 filling of ТМ-62Б, the temperature range and the laying means.
* **МВП-62 / МВП-62М** — batch 352 appended the book's rows but left two «## Характеристики»
  headings in the card, because the section already existed. The tables are merged here, and page
  133 adds the difference between МВП-62 and МВП-62М.

Two things are recorded as discrepancies instead of being smoothed over: the ПМН mass and charge
(pages 8 vs GICHD) and the ТМ-62Б filling (page 109 gives only ВВО-32 of 8,2 кг, the 1979 edition
gives 7,5 кг of TNT). The laying means of ТМ-62Д on page 109 falls under a merged cell, so no row is
added for it: the book does not say unambiguously whether ТМ-62Д is laid by the ПМЗ-4 or only by
mechanised means and by hand.
"""
import argparse
import io
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build, ROOT  # noqa: F401
from apply_historical_mines_304 import NL, PARA, insert_before_notes, table, write_short_report

VERSION = 353
SQLITE_PIN = (3, 45, 1)
DOC = '«Инженерные боеприпасы: учебное пособие» (Пермь, 2017)'
ACCESSED = '2026-12-05'
H_CHARS = '## Характеристики'
H_EXTRA = '## Дополнительные характеристики'

# ---------------------------------------------------------------- МУВ ----
MUV_ROWS = [
    ('Тип', 'механический; МУВ-4 — с гидромеханическим механизмом дальнего взведения'),
    ('Применение', 'ОЗМ-72, ПОМЗ-2 (ПОМЗ-2М), ПМД-6М, сигнальные мины типа СМ, мины-ловушки; '
                   'как приспособление неизвлекаемости противотанковых мин'),
    ('Масса неснаряжённого', 'МУВ — 31 г; МУВ-2 — 43 г; МУВ-3 — 38 г; МУВ-4 — 32 г'),
    ('Диаметр корпуса (по изданию 2017 года)', 'МУВ, МУВ-2, МУВ-3 — 12,3 мм; МУВ-4 — 17 мм'),
    ('Длина неснаряжённого (по изданию 2017 года)',
     'МУВ — 74 мм; МУВ-2 и МУВ-3 — 86 мм; МУВ-4 — 113 мм'),
    ('Длина с запалом МД-2', 'МУВ — 126 мм; МУВ-2 и МУВ-3 — 132 мм'),
    ('Длина с запалом МД-5М', 'МУВ — 120 мм; МУВ-2 и МУВ-3 — 126 мм'),
    ('Время дальнего взведения',
     'МУВ-2 и МУВ-3 — от 2,5 минут до 2,5 суток; МУВ-4 — от 1 до 30 минут'),
    ('Усилие выдёргивания Р-образной боевой чеки',
     'МУВ и МУВ-2 — 0,5—1,0 кгс; МУВ-3 — 1,5—6,0 кгс; МУВ-4 — 2,0—2,5 кгс'),
    ('Усилие выдёргивания Т-образной боевой чеки',
     'МУВ — 2,0—15,0 кгс; МУВ-2 и МУВ-3 — 1,5—10,0 кгс; МУВ-4 — 3,0—11,0 кгс'),
    ('Температурный диапазон применения',
     'МУВ-2 и МУВ-3 — от −40 до +40 °C; МУВ-4 — от −40 до +50 °C'),
    ('Ход ударника до срабатывания МДВ (МУВ-4)', '5—8 мм'),
    ('Форма боевой чеки', 'Р-образная — в минах натяжного действия; Т-образная — в минах '
                          'нажимного действия (ПМД-6М)'),
]
MUV_NOTE = ('Страница 56 %s даёт одну сравнительную таблицу на все четыре исполнения: МУВ, МУВ-2, '
            'МУВ-3 и МУВ-4. Значения приведены так, как они напечатаны, с указанием исполнения в '
            'строке, — сводить их в одно число нельзя, потому что исполнения различаются и массой, и '
            'длиной. Длина 74 мм для базового МУВ и диаметр 12,3 мм расходятся с 56 и 13 мм, '
            'приведёнными в карточке по историческому очерку Ю. Г. Веремеева: там речь идёт об '
            'образцах 1940 и 1942 годов, а пособие 2017 года описывает послевоенную линию, поэтому '
            'обе пары размеров сохранены со своим источником. По странице 62 ход ударника МУВ-4 до '
            'освобождения шариков составляет 5—8 мм; там же указано, что при установке в ПМД-6М '
            'Р-образная боевая чека заменяется Т-образной, а обезвреживать мины с МУВ-4 запрещается.'
            % DOC)

# -------------------------------------------------------------- МВЭ-72 ----
MVE_ROWS = [
    ('Тип', 'электромеханический'),
    ('Назначение', 'взрыв противопехотных осколочных мин ОЗМ-72, ПОМЗ-2М и типа МОН при '
                   'воздействии противника на обрывной датчик'),
    ('Время взведения', '50—180 с'),
    ('Источник тока', 'элемент 373'),
    ('Диапазон применения', 'от −40 до +50 °C'),
    ('Время боевой работы', '4 месяца'),
    ('Обрывной датчик', 'эмалированный обмоточный провод диаметром 0,14 мм, сложенный вдвое'),
    ('Накальный механизм', 'электровоспламенитель НХ-ПЧ и ударник; в корпусе — резьба для '
                           'навинчивания на втулку мины или ввинчивания запала МД-5М'),
    ('Состав', 'корпус с электронным блоком и пиротехническим включателем, стакан с источником '
               'тока, наклонный механизм, обрывной датчик на катушке'),
]
MVE_NOTE = ('Характеристики переписаны со страницы 64 %s; масса 600 г и габариты 150 × 65 мм '
            'приведены там же и совпадают с данными GICHD, которые уже были в карточке. Строка '
            '«поле GICHD (Основное наполнение)» с пометкой «Not applicable» удалена: это служебное '
            'поле западного справочника, а не характеристика изделия, и в карточке оно читалось как '
            'обрывок. Происхождение прибора в пособии не указано.' % DOC)

# ----------------------------------------------------------------- ПМН ----
PMN_ROWS = [
    ('Тип', 'фугасная, с временным предохранителем (металлоэлементом), неокончательно снаряжённая'),
    ('Год принятия на вооружение', '1950'),
    ('Исполнение в Китае', 'с 1963 года под индексом «мина типа 58»'),
    ('Прозвище', '«Чёрная вдова» (на Западе)'),
    ('Усилие срабатывания', '8—25 кгс'),
    ('Температурный диапазон применения', 'от −40 до +50 °C'),
    ('Способ установки', 'вручную'),
    ('Масса (по изданию 2017 года)', '550 г'),
    ('Масса ВВ (по изданию 2017 года)', '200 г тротила'),
    ('Диаметр (по изданию 2017 года)', '110 мм'),
    ('Высота (по изданию 2017 года)', '53 мм'),
    ('Запал', 'МД-9'),
]
PMN_NOTE = ('Страница 8 %s даёт другой набор основных данных, чем справочники, по которым карточка '
            'составлена раньше: пособие печатает 550 г массы, 200 г тротила, 110 мм диаметра и '
            '53 мм высоты, тогда как GICHD и HALO приводят 580 г, 240 г (NEQ), 112 мм и 55 мм. '
            'Ни один из источников не объясняет расхождение, поэтому обе пары величин оставлены в '
            'таблице с указанием, откуда они взяты, — подменять одно другим значило бы выдать выбор '
            'редакции за данные источника. Устройство мины по той же странице: пластмассовый корпус '
            'с двумя каналами, заряд из тротиловой шашки на лаке, нажимное устройство из резинового '
            'колпака и пластмассового щитка, спусковой механизм со штоком, пружиной и разрезным '
            'кольцом, ударный механизм и запал МД-9.' % DOC)

# -------------------------------------------------------------- МВЗ-57 ----
MVZ_ROWS = [
    ('Назначение', 'мины, устанавливаемые минным раскладчиком ПМР-3 и минным заградителем ПМЗ-4'),
    ('Устройство ударного механизма', 'аналогично взрывателю МВ-57'),
]
MVZ_NOTE = ('Страница 105 %s описывает назначение МВЗ-57, но собственных числовых характеристик '
            'для него не приводит; размеры 92 мм и масса 0,44 кг в карточке взяты из CAT-UXO. В том '
            'же пособии для родственного МВ-57 напечатано: срабатывание при усилии 40—110 кгс, '
            'высота 55 мм, диаметр по крышке 88 мм, масса 240 г. Эти числа сюда не перенесены — они '
            'относятся к другому индексу, — но приведены в примечании, чтобы разница между МВ-57 и '
            'МВЗ-57 была видна и не складывалась в один усреднённый паспорт.' % DOC)

# -------------------------------------------------------------- МОН-90 ----
MON90_ROWS = [
    ('Тип', 'противопехотная осколочная направленного поражения, контактная; возможен '
            'управляемый вариант'),
    ('Готовые осколки', 'стальные цилиндрики диаметром 7 мм и высотой 7 мм'),
    ('Масса одного осколка', '2 г'),
    ('Расположение осколков', 'два слоя, прилегающие к выпуклой стороне корпуса, залиты '
                              'эпоксидным компаундом'),
    ('Взрыватели управляемого варианта', 'ЭДП-р (ЭДП); МВЭ-72 с запалом МД-5М; ВЗД-3М, ВЗД-6ч '
                                        'или ВЗД-144ч с запалом МД-5М'),
    ('Приспособление для установки', 'штанга с фланцем и рукояткой, штырь для крепления на '
                                     'стволах деревьев и столбах'),
]
MON90_NOTE = ('Страницы 45—46 %s добавляют к карточке устройство осколочной части и варианты '
              'взрывателей. Числовых габаритов и массы пособие для МОН-90 не печатает: оно '
              'ограничивается указанием, что устройство аналогично МОН-50, а различия — в размерах, '
              'количестве готовых осколков и массе. Поэтому уже имевшиеся в карточке 337 × 130 × '
              '164 мм и 10 кг остаются со своими источниками (ESAG/CPADD, HALO, GICHD), а не '
              'приписываются этой книге.' % DOC)

# -------------------------------------------------------------- МВН-80 ----
MVN_ROWS = [
    ('Тип взрывателя', 'неконтактно-контактный магнитного действия'),
    ('Принцип действия', 'срабатывание мины под всей проекцией танка'),
    ('Механизм дальнего взведения', 'гидромеханический'),
    ('Усилие срыва крышки предохранителя', '30—100 кгс'),
    ('Температурный диапазон применения', 'от −30 до +50 °C'),
    ('Источник тока', 'элемент 1,54-ПМЦ-У-48ч (КБ-У-1,5)'),
    ('Способ установки мин', 'заградителем ГМЗ-3; вертолётом Ми-8Т с ВМР-2; вручную'),
    ('Гарантийный срок хранения без источника тока', '10 лет'),
    ('Управление', 'допускает включение электрической схемы прибором управления ПУВ-80 с '
                   'последующим ручным переводом из боевого положения в транспортное'),
]
MVN_NOTE = ('Характеристики добавлены со страницы 144 %s. Время боевой работы в пособии указано '
            'как 30 суток — это то же значение, что «1 месяц» в уже имевшейся строке, поэтому строка '
            'не дублировалась. Диаметр 128,5 мм, высота 97 мм и масса 1,3 кг в книге совпадают с '
            'данными, перенесёнными раньше из справочника «Basic Identification of Ammunition in '
            'Ukraine» v9 (Bomb Techs Without Borders, 2025), страница 63. Оттуда же остаются строки '
            '«Масса ВВ (ТЭН)», «Время взведения» и «Время боевой работы»; остальные строки добавлены '
            'по книге, и значения из одного издания в единицы другого не пересчитывались.' % DOC)
MVN_STRAY = ('Сведения — «Basic Identification of Ammunition in Ukraine» v9 (Bomb Techs Without '
             'Borders, 2025), страница 63; значения перенесены из описания изделия без пересчёта, '
             'отсутствующие в источнике поля не заполнялись.')

# ------------------------------------------------------ семейство ТМ-62 ----
TM_COMMON = [
    ('Тип', 'противогусеничная фугасная'),
    ('Температурный диапазон применения', 'от −50 до +50 °C'),
]

TM62B_ROWS = TM_COMMON + [
    ('Материал корпуса (оболочки)', 'бескорпусная'),
    ('Диаметр', '315 мм'),
    ('Высота с взрывателем МВ-62', '125 мм'),
    ('Высота с МВШ-62 и коротким удлинителем', '330 мм'),
    ('Высота с МВШ-62 и длинным удлинителем', '1000 мм'),
    ('Снаряжение ВВО-32', '8,2 кг'),
    ('Способ установки', 'только вручную'),
]
TM62B_NOTE = ('Страница 109 %s даёт для ТМ-62Б только снаряжение ВВО-32 массой 8,2 кг, а в графах '
              '«тротилом», «смесью МС или ТГА» и «аммонитом» у этого исполнения стоят прочерки. '
              'Ранее в карточке был записан основной заряд из 7,5 кг тротила по изданию 1979 года. '
              'Обе записи сохранены с указанием источника: расхождение относится к разным редакциям '
              'справочника, и какая из них описывает более позднее снаряжение, по этим двум '
              'страницам установить нельзя.' % DOC)

TM62D_ROWS = TM_COMMON + [
    ('Материал корпуса (оболочки)', 'дерево'),
    ('Высота с МВШ-62 и коротким удлинителем', '380 мм'),
    ('Высота с МВШ-62 и длинным удлинителем', '1050 мм'),
]
TM62D_NOTE = ('Страница 109 %s добавляет материал оболочки и полную высоту с взрывателем МВШ-62 — '
              'с коротким и с длинным удлинителем. Строка «Способ установки» для ТМ-62Д не '
              'перенесена: в таблице книги эта графа объединена, и по разметке страницы нельзя '
              'однозначно сказать, относится ли к ТМ-62Д вариант «средствами механизации и вручную» '
              'или вариант «минным заградителем ПМЗ-4 (ИМР-3) и вручную».' % DOC)

TM62P2_ROWS = TM_COMMON + [
    ('Материал корпуса (оболочки)', 'пластмасса АГ-4В'),
    ('Высота с МВШ-62 и коротким удлинителем', '320 мм'),
    ('Высота с МВШ-62 и длинным удлинителем', '1000 мм'),
    ('Способ установки', 'средствами механизации и вручную'),
]
TM62P2_NOTE = ('Страница 109 %s добавляет материал корпуса АГ-4В, высоту с взрывателем МВШ-62 и '
              'способ установки. Там же перечислены взрыватели серии ТМ-62 (МВЧ-62, МВЗ-62, '
              'МВП-62М, МВП-62, МВШ-62, МВ-62, МВД-62) и указано, что пособие рекомендует для '
              'ТМ-62П2 взрыватели МВП-62М и МВП-62, обеспечивающие необнаруживаемость индукционными '
              'миноискателями.' % DOC)

TM62T_ROWS = TM_COMMON + [
    ('Материал корпуса (оболочки)', 'капроновая ткань'),
    ('Высота с МВШ-62 и коротким удлинителем', '330 мм'),
    ('Способ установки', 'средствами механизации и вручную'),
]
TM62T_NOTE = ('Страница 109 %s добавляет материал оболочки — капроновую ткань — и высоту с '
              'взрывателем МВШ-62 с коротким удлинителем. Высота с длинным удлинителем для ТМ-62Т в '
              'таблице не приведена: в этой графе у исполнения стоит прочерк, поэтому строка не '
              'добавлена и значение не восстановлено по аналогии с другими исполнениями.' % DOC)

# ------------------------------------------------------------- МВП-62 ----
MVP_ROWS = [
    ('Применение', 'с минами серии ТМ-62 при отсутствии взрывателя МВП-62М'),
    ('Отличие от МВП-62М', 'не обеспечивает перевод из боевого положения в транспортное без '
                           'вывинчивания из мины'),
]
MVP_NOTE_ADD = ('Страница 133 %s дополняет строки, добавленные на страницах 130—132: МВП-62 '
                'применяется с минами серии ТМ-62 при отсутствии МВП-62М и, в отличие от него, не '
                'переводится обратно в транспортное положение без вывинчивания из мины; заглушку '
                'МВП-62М отвинчивать запрещается. Заголовок одного раздела книги читается как '
                '«Взрыватель МВП-2М», хотя текст и подписи к рисункам относятся к МВП-62М; на этом '
                'основании отдельная карточка для «МВП-2М» не заводилась.' % DOC)


def table_rows(block):
    rows = []
    for line in block.split(NL):
        if not line.startswith('| ') or line.startswith('| Параметр') or line.startswith('| ---'):
            continue
        parts = line.split('|')
        rows.append((parts[1].strip(), '|'.join(parts[2:-1]).strip()))
    return rows


def add_rows(body, heading, new_rows):
    """Append rows to the table that follows `heading`, skipping labels already present."""
    blocks = body.split(PARA)
    if heading not in blocks:
        raise RuntimeError('нет раздела ' + heading)
    index = blocks.index(heading) + 1
    if index >= len(blocks) or not blocks[index].startswith('|'):
        raise RuntimeError('нет таблицы после ' + heading)
    existing = table_rows(blocks[index])
    labels = {row[0] for row in existing}
    added = [row for row in new_rows if row[0] not in labels]
    if not added:
        return body, 0
    blocks[index] = table(existing + added)
    return PARA.join(blocks) + NL, len(added)


def merge_duplicate_chars(body):
    """Fold a second «## Характеристики» section into the first one (МВП-62, batch 352)."""
    blocks = body.split(PARA)
    positions = [i for i, block in enumerate(blocks) if block == H_CHARS]
    if len(positions) < 2:
        return body, 0
    first = positions[0] + 1
    merged = table_rows(blocks[first])
    labels = {row[0] for row in merged}
    dropped = 0
    for pos in reversed(positions[1:]):
        extra = table_rows(blocks[pos + 1])
        for row in extra:
            if row[0] in labels:
                continue
            merged.append(row)
            labels.add(row[0])
            dropped += 1
        del blocks[pos:pos + 2]
    blocks[first] = table(merged)
    return PARA.join(blocks) + NL, dropped


def drop_row(body, heading, label):
    """Remove one row from the table that follows `heading`."""
    blocks = body.split(PARA)
    index = blocks.index(heading) + 1
    kept = [row for row in table_rows(blocks[index]) if row[0] != label]
    if len(kept) == len(table_rows(blocks[index])):
        return body, 0
    blocks[index] = table(kept)
    return PARA.join(blocks) + NL, 1


def drop_paragraph(body, text):
    """Remove an exact paragraph from the body."""
    blocks = body.split(PARA)
    if text not in blocks:
        raise RuntimeError('нет абзаца: ' + text[:40])
    blocks.remove(text)
    return PARA.join(blocks) + NL


def merge_notes(body):
    """Fold several «## Примечания» sections into the first one."""
    blocks = body.split(PARA)
    positions = [i for i, block in enumerate(blocks) if block == '## Примечания']
    if len(positions) < 2:
        return body, 0
    tail = []
    for pos in reversed(positions[1:]):
        tail.append(blocks[pos + 1].strip())
        del blocks[pos:pos + 2]
    blocks[positions[0] + 1] = (blocks[positions[0] + 1].rstrip() + ' '
                                + ' '.join(reversed(tail))).strip()
    return PARA.join(blocks) + NL, len(positions) - 1


def patch(body, heading, rows, note):
    body, added = add_rows(body, heading, rows)
    if note:
        body = insert_before_notes(body, ['## Примечания', note])
    return body, added


def main():
    if hasattr(sys.stdout, 'buffer'):
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    if args.apply and data['contentVersion'] not in (VERSION - 1, VERSION):
        raise RuntimeError('Expected catalog %d or %d, got %s'
                           % (VERSION - 1, VERSION, data['contentVersion']))
    cards = {card['id']: card for card in data['cards']}

    plan = [
        ('ref-v9-muv', H_CHARS, MUV_ROWS, MUV_NOTE),
        ('ref-v9-mve72', H_EXTRA, MVE_ROWS, MVE_NOTE),
        ('eng-pmn', H_CHARS, PMN_ROWS, PMN_NOTE),
        ('ref-v9-mvz57', H_EXTRA, MVZ_ROWS, MVZ_NOTE),
        ('ref-v8-mon-90', H_CHARS, MON90_ROWS, MON90_NOTE),
        ('pdf198-4-e6461edc8f40', H_CHARS, MVN_ROWS, MVN_NOTE),
        ('mine-audit-v25-su-tm-62b', H_CHARS, TM62B_ROWS, TM62B_NOTE),
        ('mine-audit-v25-su-tm-62d', H_CHARS, TM62D_ROWS, TM62D_NOTE),
        ('mine-audit-v25-su-tm-62p2', H_CHARS, TM62P2_ROWS, TM62P2_NOTE),
        ('mine-audit-v25-su-tm-62t', H_CHARS, TM62T_ROWS, TM62T_NOTE),
        ('ref-v9-mvp62', H_CHARS, MVP_ROWS, MVP_NOTE_ADD),
    ]

    total = 0
    for card_id, heading, rows, note in plan:
        card = cards.get(card_id)
        if card is None:
            raise RuntimeError('нет карточки ' + card_id)
        card['body'], added = patch(card['body'], heading, rows, note)
        if card_id == 'ref-v9-mve72':
            card['body'], junk = drop_row(card['body'], H_EXTRA,
                                          'поле GICHD (Основное наполнение)')
            print('  удалена служебная строка GICHD:', junk)
        if card_id == 'pdf198-4-e6461edc8f40':
            card['body'] = drop_paragraph(card['body'], MVN_STRAY)
        total += added
        print('%-28s +%-2d строк' % (card_id, added))
        source_id = card_id + '-pvi-2017-recheck'
        if not any(s.get('id') == source_id for s in card['sources']):
            card['sources'].append({
                'id': source_id,
                'title': 'Учебное пособие «Инженерные боеприпасы» (Пермь, 2017)',
                'url': None,
                'accessedAt': ACCESSED,
            })

    mvp = cards['ref-v9-mvp62']
    mvp['body'], merged_notes = merge_notes(mvp['body'])
    print('объединено лишних разделов «Примечания» в МВП-62:', merged_notes)
    mvp['body'], dropped = merge_duplicate_chars(mvp['body'])
    if '| поле GICHD' in cards['ref-v9-mve72']['body']:
        raise RuntimeError('служебная строка GICHD осталась в карточке МВЭ-72')
    if mvp['body'].count(H_CHARS) != 1:
        raise RuntimeError('в карточке МВП-62 осталось несколько разделов «Характеристики»')
    print('объединён дубль раздела «Характеристики» в МВП-62, строк слито:', dropped)
    print('всего добавлено строк:', total, '| новых карточек: 0')

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'enriched': len(plan), 'rowsAdded': total, 'shortArticlesLeft': len(short),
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
