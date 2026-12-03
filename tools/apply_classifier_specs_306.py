#!/usr/bin/env python3
"""Fill the recoilless and special-mine cards from the ammunition classifier (catalog 306).

The 19 cards in rockets-recoilless and 15 of the 25 in mines-special were written from two
supplied PDFs and cite them page by page. Each body still only repeats the designation and the
nominal calibre: the classifier's own table — shell, fuzing, explosive, masses — was left out.

pdftotext -layout mixes the columns up on these pages, so the tables are read with pdfplumber,
which returns cell by cell. A row is taken only when a table on the card's own page has a
«Масса, кг» column and the first cell names the round or mine the card is about; that keeps one
article's figures from landing in another's card.

Usage:
    python tools/apply_classifier_specs_306.py            # отчёт в research/classifier-306/
    python tools/apply_classifier_specs_306.py --apply    # запись в каталог
"""
import argparse
import io
import json
import re
import sqlite3
import sys
from pathlib import Path

import pdfplumber

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build, ROOT
from apply_historical_mines_304 import NL, insert_before_notes, table, write_short_report

VERSION = 306
SQLITE_PIN = (3, 45, 1)
REPORT_DIR = ROOT / 'research/classifier-306'
PARA = NL + NL

PDFS = {
    'классификатор': ROOT / 'build/sources/pdf/school/Классификатор боеприпасов (1) (1).pdf',
    'информационно': ROOT / 'build/sources/pdf/school/Информационно-справочный материал 2025.pdf',
    'гранатометы': ROOT / 'build/sources/pdf/school/Гранатометы РФ и гранаты к ним.pdf',
}
PAGE_HINT = re.compile(r'PDF-стр\.\s*(\d+)')
MASS_HEAD = re.compile(r'масса', re.IGNORECASE)


def pdf_of(card):
    """Какой из PDF и какая страница указаны в источнике карточки."""
    for source in card['sources']:
        title = str(source.get('title'))
        found = PAGE_HINT.search(title)
        if not found:
            continue
        lowered = title.lower()
        for key, path in PDFS.items():
            if key in lowered:
                return path, int(found.group(1))
    return None, None


def clean(cell):
    if not cell:
        return ''
    return re.sub(r'\s+', ' ', str(cell)).strip(' -–—')


# Одни и те же обозначения печатаются то латиницей, то кириллицей: 9M27Ф / 9М27Ф.
HOMOGLYPH = str.maketrans({'A': 'А', 'B': 'В', 'C': 'С', 'E': 'Е', 'H': 'Н', 'K': 'К',
                           'M': 'М', 'O': 'О', 'P': 'Р', 'T': 'Т', 'X': 'Х', 'Y': 'У'})
TOKEN = re.compile(r'[A-Za-zА-Яа-яЁё0-9][A-Za-zА-Яа-яЁё0-9\-]{2,}')
DESIGNATION = re.compile(r'[A-Za-zА-ЯЁ0-9][A-Za-zА-ЯЁ0-9\-]{1,}')


def tokens(text):
    """Обозначения изделия: токены, в которых есть цифра."""
    result = set()
    for token in TOKEN.findall(text.upper()):
        token = token.translate(HOMOGLYPH).strip('-')
        if re.search(r'\d', token):
            result.add(token)
    return result


def row_matches(card_tokens, index_cell, name_cell, allow_prefix=False):
    """Строка таблицы — про то же изделие: совпадает индекс или обозначение целиком.

    Сравнение идёт по целым токенам, поэтому 9М27К не совпадёт с 9М27К2, а ПГ-15В —
    с ПГ-15ВС1.
    """
    row_tokens = tokens(index_cell) | tokens(name_cell)
    if card_tokens & row_tokens:
        return True
    if allow_prefix:
        # 9М27К2 напечатан в таблице как 9М27К с кассетной головной частью
        for mine in card_tokens:
            for row in row_tokens:
                if len(row) >= 4 and (mine.startswith(row) or row.startswith(mine)):
                    return True
    return False


def tables_on_page(pdf, page_number):
    if not 1 <= page_number <= len(pdf.pages):
        return []
    return pdf.pages[page_number - 1].extract_tables()


def mass_column(rows):
    for index, cell in enumerate(rows[0]):
        if MASS_HEAD.search(clean(cell)):
            return index
    return None


THEME = re.compile(r'противотанков|осколочн|осколочно|зажигательн|фугасн|кумулятивн|'
                    r'инертн|дымов|кассетн|практическ|бронебойн', re.IGNORECASE)


def rows_from_tables(card, tables):
    """Масса и главные части изделия из строки, где стоит обозначение карточки.

    На странице бывает несколько таблиц с одинаковым индексом (9М27К и его кассетное
    исполнение с противотанковыми минами), поэтому выбирается таблица, где к обозначению
    добавляется тема карточки.
    """
    wanted = tokens(card['title'])
    themes = {word.lower() for word in THEME.findall(card['title'] + ' ' + card['summary'])}
    best = None
    for allow_prefix in (False, True):
      for rows_all in tables:
        if not rows_all or len(rows_all) < 2:
            continue
        column = mass_column(rows_all)
        if column is None:
            continue
        rows, start = [], None
        for index, cells in enumerate(rows_all[1:], start=1):
            name = clean(cells[0])
            idx = clean(cells[1]) if len(cells) > 1 else ''
            if row_matches(wanted, idx, name, allow_prefix):
                start = index
                rows.append(('Масса изделия', clean(cells[column]) + ' кг'))
                if idx:
                    label = 'Индекс' if idx in card['title'] else 'Индекс по источнику'
                    rows.insert(0, (label, idx))
                break
        if start is None:
            continue
        for cells in rows_all[start + 1:]:
            name = clean(cells[0]).lower()
            mass = clean(cells[column]) if column < len(cells) else ''
            if not mass or mass == '-':
                continue
            pair = None
            if name.startswith('головная часть'):
                pair = ('Масса головной части', mass + ' кг')
            elif name.startswith(('разрывной заряд', 'взрывчатое')):
                pair = ('Масса разрывного заряда', mass + ' кг')
            elif name.startswith('заряд реактивн'):
                pair = ('Масса заряда двигателя', mass + ' кг')
            if pair and acceptable(*pair):
                rows.append(pair)
            if pair and name.startswith('заряд реактивн'):
                break
        body = ' '.join(clean(cell) for row in rows_all for cell in row)
        score = len(themes & {word.lower() for word in THEME.findall(body)})
        if best is None or score > best[0]:
            best = (score, rows)
    return best[1] if best else []


SPEC_HEAD = re.compile(r'(?:ТАКТИКО\s*[–—-]\s*ТЕХНИЧЕСКИЕ|'
                       r'Тактико-технические характеристики|Т\s*А\s*К\s*Т\s*И\s*К\s*О\s*'
                       r'[–—-]\s*Т\s*Е\s*Х\s*Н\s*И\s*Ч\s*Е\s*С\s*К\s*И\s*Е)',
                       re.IGNORECASE)
SPEC_LINE = re.compile(r'^(?P<label>[А-ЯЁ][^0-9]{3,58}?)\s*[-–—:]\s*(?P<value>\d.*)$')
LATIN_RUN = re.compile(r'\s+[A-Za-z][A-Za-z .,]{2,}')
HAS_DIGIT = re.compile(r'\d')
# Значение без единицы — это обозначение тяги или заголовок, а не характеристика
MEASURED = re.compile(r'(?<![а-яё])(?:мм|см|км|кг|гр|г|м|мин|сек|с|час|сут|шт|т|м/с|км/ч|°|х)(?![а-яё])',
                      re.IGNORECASE)



def acceptable(label, value):
    """Строка похожа на характеристику, а не на заголовок соседнего раздела."""
    if not label or not value or not HAS_DIGIT.search(value):
        return False
    if label.lower() == 'индекс' or label.lower().startswith('масса'):
        return True
    if STOP_LABEL.search(label) or LATIN_WORD.search(label):
        return False
    return bool(MEASURED.search(value) or MEASURED.search(label))


def repair(label):
    """Перенос внутри слова при наборе: «Масс а» → «Масса»."""
    label = re.sub(r'(?<=[А-Яа-яЁё])\s+(?=[а-яё]{1,2}$)', '', label)
    label = re.sub(r'\s+(?:от|до|не более|около)$', '', label, flags=re.IGNORECASE)
    return re.sub(r'\s+', ' ', label).strip(' ,')


def squash(text):
    """Обозначение без различия регистра, пробелов, дефисов и похожих букв."""
    text = text.replace('–', '-').replace('—', '-')
    text = text.upper().translate(HOMOGLYPH)
    return re.sub(r'[^0-9A-ZА-ЯЁ]', '', text)


def sections(page):
    """Секции страницы: (название перед блоком ТТХ, строки блока)."""
    text = page.extract_text() or ''
    marks = list(SPEC_HEAD.finditer(text))
    result = []
    for index, mark in enumerate(marks):
        previous = marks[index - 1].end() if index else 0
        title = text[previous:mark.start()]
        end = marks[index + 1].start() if index + 1 < len(marks) else len(text)
        result.append((title, text[mark.end():end]))
    return result


STOP_LABEL = re.compile(r'основные цели|класс|группа|^код|артикул|предназначен|'
                        r'обеспечива|применя|состоит|позволя|масса груза|после |после$|'
                        r'взрывател|^мина |^выстрел |^снаряд |^граната |^через|магнитов|'
                        r'^запал', re.IGNORECASE)
LATIN_WORD = re.compile(r'[A-Za-z]{3,}')
TEXT_ROW = re.compile(r'^(?P<label>[А-ЯЁ][^\d]{3,60}?)\s*[-–—:,]?\s*(?P<value>\d.*)$')
SENTENCE = re.compile(r'(?<=[.;])\s+(?=[А-ЯЁ][а-яё])')
MEASURE_AT = re.compile(r'^\d[\d\s,.;()/\-–—х×°]*?\s*(?:км/ч|м/с|мин|сек|час|сут|шт|мм|см|'
                        r'км|кгс|кг|гр|г|м|т|с|Вт|В|А|%|°\s?[Сс])', re.IGNORECASE)
ENDS_WITH_UNIT = re.compile(r'(?:\s(?:мм|см|км|кг|гр|г|м|мин|сек|с|час|сут|шт|т|км/ч|м/с)'
                            r'\.?|°\s?[Сс]|%)$')
HIDDEN = re.compile('\u00a7([\ue000-\ue0ff])\u00a7')


def hide_brackets(line):
    """Марки взрывчатого вещества в скобках: «(А-IX-1)» — не цифра массы."""
    found = []

    def replace(match):
        found.append(match.group(0))
        return '\u00a7' + chr(0xE000 + len(found) - 1) + '\u00a7'

    return re.sub(r'\([^)]{0,30}\)', replace, line), found


def restore_brackets(text, found):
    return HIDDEN.sub(lambda match: found[ord(match.group(1)) - 0xE000], text)


def split_text_row(line):
    """«Масса ВВ (А-IX-1) - 0,08 кг» → («Масса ВВ (А-IX-1)», «0,08 кг»)."""
    hidden, found = hide_brackets(line)
    match = TEXT_ROW.match(hidden)
    if not match:
        return None
    label = restore_brackets(match.group('label'), found)
    value = restore_brackets(match.group('value'), found).strip()
    # двуязычный каталог печатает следом английский повтор
    value = LATIN_RUN.split(value)[0].strip(' ,.')
    # и продолжает абзацем, который к характеристике уже не относится
    value = SENTENCE.split(value)[0].strip(' ,.')
    measured = MEASURE_AT.match(value)
    if measured:
        tail = value[measured.end():].strip(' .;')
        value = measured.group(0).strip() + (' ' + tail if tail.startswith('(') else '')
    return repair(label).strip(' ,-–—:'), value


def rows_from_text(page, card):
    """ТТХ бывают набраны не таблицей, а строками «Параметр - значение» или «Параметр, ед NN»."""
    wanted = tokens(card['title'])
    blocks = sections(page)
    if not blocks:
        return []
    chosen = None
    names = [name for name in DESIGNATION.findall(card['title'].upper()) if len(name) >= 2]
    for title, body in blocks:
        head = squash(title)
        if tokens(title) & wanted or any(squash(name) in head for name in names):
            chosen = body
            break
    if chosen is None:
        # На странице с одним изделием заголовок стоит перед «ТТХ», а не внутри названия
        # секции; принимаем такую секцию только если обозначение карточки есть в её начале,
        # иначе числа соседнего изделия уедут в чужую карточку.
        if len(blocks) > 1:
            return []
        title, body = blocks[0]
        head = squash((title + ' ' + body)[:300])
        names = DESIGNATION.findall(card['title'].upper())
        if not any(squash(name) in head for name in names if len(name) >= 2):
            return []
        chosen = body
    rows, seen = [], set()
    for line in chosen.split(chr(10)):
        pair = split_text_row(line.strip())
        if pair is None:
            continue
        label, value = pair
        if not acceptable(label, value):
            continue
        if not MEASURED.search(label) and not MEASURE_AT.search(value):
            continue
        if label.lower() in seen or len(label) < 4:
            continue
        seen.add(label.lower())
        rows.append((label, value[:50]))
    return rows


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

    targets = [card for card in data['cards']
               if card['categoryId'] in ('rockets-recoilless', 'mines-special')
               and '## Характеристики' not in card['body'] and pdf_of(card)[0] is not None]
    print('карточек-кандидатов:', len(targets))

    extracted, skipped = {}, []
    open_pdfs = {}
    for card in targets:
        path, page = pdf_of(card)
        if path not in open_pdfs:
            open_pdfs[path] = pdfplumber.open(str(path))
        page_object = open_pdfs[path].pages[page - 1]
        from_table = rows_from_tables(card, tables_on_page(open_pdfs[path], page))
        from_text = rows_from_text(page_object, card)
        # таблица и текст описывают одну и ту же вещь по-разному; берём тот набор,
        # где есть масса, а при равенстве — более полный
        def massy(rows):
            return any(label.lower().startswith('масса') for label, _ in rows)
        found = max((from_table, from_text), key=lambda rows: (massy(rows), len(rows)))
        if not found:
            skipped.append((card['id'], card['title'], 'на странице %d нет строки с этим изделием'
                            % page))
            continue
        extracted[card['id']] = {'title': card['title'], 'page': page,
                                 'pdf': path.name, 'rows': found}
    for handle in open_pdfs.values():
        handle.close()

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    (REPORT_DIR / 'extracted.json').write_text(json.dumps(
        {'catalogVersion': data['catalogVersion'], 'cards': extracted,
         'skipped': [{'cardId': c, 'title': t, 'reason': r} for c, t, r in skipped]},
        ensure_ascii=False, indent=2) + NL, encoding='utf-8')
    lines = ['# Числа из классификатора боеприпасов', '',
             'Извлечено карточек: ' + str(len(extracted)) + ', пропущено: ' + str(len(skipped)) +
             '.', '',
             'Числа берутся только со страницы, указанной в источнике карточки: из таблицы,',
             'где строка называет то же изделие, либо из текстового блока «ТТХ» этого изделия.',
             'Блок соседнего изделия на той же странице не используется: у РПГ-18 на его',
             'странице ТТХ нет вовсе, поэтому карточка осталась без чисел.', '']
    for card_id, item in extracted.items():
        lines.append('- `' + card_id + '` — ' + item['title'] + ': ' +
                     ', '.join(label + ' ' + value for label, value in item['rows']))
    if skipped:
        lines += ['', '## Пропущено', '']
        for card_id, title, reason in skipped:
            lines.append('- `' + card_id + '` — ' + title + ': ' + reason)
    (REPORT_DIR / 'review.md').write_text(NL.join(lines) + NL, encoding='utf-8')
    print('извлечено', len(extracted), '| пропущено', len(skipped))
    for card_id, item in extracted.items():
        print(' ', card_id[:28], item['rows'])

    if not args.apply:
        print(NL + 'сухой прогон: отчёт в research/classifier-306/, каталог не изменён')
        return 0
    if not extracted:
        raise RuntimeError('Нечего записывать')
    cards = {card['id']: card for card in data['cards']}
    changed = []
    for card_id, item in extracted.items():
        card = cards[card_id]
        card['body'] = insert_before_notes(card['body'], [
            '## Характеристики',
            table(item['rows']),
            'Значения — из «' + item['pdf'] + '», страница ' + str(item['page']) +
            '. Масса приведена так, как напечатана в источнике. Часть граф того же'
            ' описания (категория опасности, метод утилизации) в карточку не переносилась.'])
        changed.append(card_id)
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    report = {'changed': len(changed), 'shortArticlesLeft': len(short),
              'catalogVersion': VERSION, 'skipped': len(skipped)}
    if sqlite3.sqlite_version_info > SQLITE_PIN:
        report['database'] = (f'skipped: SQLite {sqlite3.sqlite_version} is newer than the '
                              '3.45.1 pin; run tools/build_database_wsl.sh')
        print(report['database'], file=sys.stderr)
    else:
        report['build'] = build(PRODUCTION_CATALOG, PRODUCTION_DATABASE)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
