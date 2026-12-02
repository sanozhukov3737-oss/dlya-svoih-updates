#!/usr/bin/env python3
"""Read «Тактико-технические характеристики» blocks from «Инженерные боеприпасы иностранных армий».

The reference prints, for most items, a block that starts with the heading
«Тактико-технические характеристики» and then lists pairs: parameter, then value, with no
separator. The parameter names are a known vocabulary, which makes the pairs recoverable
without guessing where one value ends and the next name begins.

Dry run: prints what would be written.
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PDF = ROOT / 'build/sources/pdf/school/Инж. боеприпасы иностр армий.pdf'
CATALOG = ROOT / 'content/catalog.json'
HEADING = 'Тактико-технические характеристики'
NEXT_HEADING = re.compile(r'(Противопехотн\w+ мина|Противотанков\w+ мина|ПРОТИВОПЕХОТНЫЕ МИНЫ|'
                          r'ПРОТИВОТАНКОВЫЕ МИНЫ|Заряды ВВ|Мина |Боеприпас )')

# Parameter names as the reference prints them. Ordered by length so the longest wins.
PARAMS = sorted([
    'Тип мины', 'Материал корпуса', 'Материал тела мины', 'Корпус', 'Вес общий', 'Общий вес',
    'Вес общий (без бетонного основания)', 'Масса общая', 'Масса мины', 'Масса', 'Вес мины',
    'Масса основного заряда ВВ', 'Масса основного заряда ВВ мины', 'Вес заряда ВВ',
    'Масса заряда ВВ', 'ВВ основного заряда', 'Тип ВВ', 'Тип ВВ основного заряда мины',
    'Тип взрывчатого вещества', 'Диаметр', 'Диаметр корпуса', 'Диаметр датчика цели',
    'Диаметр датчика цели взрывателя', 'Диаметр нажимного датчика цели', 'Высота',
    'Высота корпуса', 'Высота по корпусу', 'Длина', 'Ширина', 'Толщина корпуса',
    'Усилие срабатывания', 'Усилие срабатывания нажимного датчика',
    'Усилие срабатывания натяжного датчика цели', 'Усилие нажатия', 'Усилие', 'Чувствительность',
    'Температурный диапазон', 'Температурный диапазон применения',
    'Количество готовых осколочных элементов', 'Количество поражающих элементов',
    'Готовые поражающие элементы', 'Поражающие элементы', 'Радиус сплошного поражения',
    'Радиус поражения', 'Бронепробиваемость', 'Высота разрыва', 'Срок боевой работы',
    'Время боевой работы', 'Время приведения в боевое положение',
    'Время приведения боевое положение', 'Время перевода в боевое положение', 'Время',
    'Основной взрыватель', 'Основные взрыватели', 'Основной штатный взрыватель',
    'Применяемый взрыватель', 'Применяемые взрыватели', 'Возможно применение взрывателей',
    'Взрыватели неизвлекаемости', 'Взрыватель', 'Датчик цели', 'Размеры датчика цели',
    'Длина натяжного датчика цели в одну', 'Длина натяжного датчика цели',
    'Элементы неизвлекаемости', 'Элементы необезвреживаемости', 'Извлекаемость',
    'Неизвлекаемость', 'Обезвреживаемость', 'Самоликвидация', 'Самонейтрализация',
    'Источники электропитания', 'Цвет корпуса', 'Окраска корпуса', 'Тип заряда',
], key=len, reverse=True)


def norm(text):
    return re.sub(r'\s+', ' ', text.replace('\u00ad', '')).strip()


def block_for(pages, key):
    for index, page in enumerate(pages):
        if key not in page:
            continue
        start = page.find(HEADING)
        if start < 0:
            continue
        body = page[start + len(HEADING):]
        stop = NEXT_HEADING.search(body)
        if stop and stop.start() > 60:
            body = body[:stop.start()]
        return index + 1, body
    return None, None


def pairs(lines):
    """Pair a parameter line with the value lines that follow it.

    The reference prints one parameter per line and the value underneath it, sometimes over
    two or three lines, so a value runs until the next parameter name.
    """
    result = []
    current, value_parts = None, []
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        is_param = any(stripped == name or stripped.startswith(name + ' ')
                       or stripped.startswith(name + '(') for name in PARAMS)
        if is_param:
            if current and value_parts:
                result.append((current, ' '.join(value_parts)))
            current, value_parts = stripped, []
            continue
        # A parameter name may wrap onto the next line («Усилие» / «срабатывания …»):
        # when the value starts lowercase and carries no figure yet, it belongs to the name.
        if current is not None and not value_parts and stripped[:1].islower()                 and not re.search(r'\d', stripped):
            current = current + ' ' + stripped
            continue
        if current is None:
            # Anything before the first parameter is prose, not a value.
            continue
        if len(value_parts) > 3:
            if value_parts:
                result.append((current, ' '.join(value_parts)))
            current, value_parts = None, []
            continue
        value_parts.append(stripped)
    if current and value_parts:
        result.append((current, ' '.join(value_parts)))
    cleaned = []
    for name, value in result:
        value = value.strip(' :.,;–-')
        value = re.sub(r'(\d)\.(\d)', r',', value)
        if value and len(value) < 90:
            cleaned.append((name, value))
    return cleaned


def card_key(title):
    return re.split(r'[—(]', title)[0].strip()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--report', type=Path)
    parser.add_argument('--limit', type=int, default=6)
    args = parser.parse_args()

    import pymupdf
    doc = pymupdf.open(PDF)
    pages = [doc[i].get_text() for i in range(doc.page_count)]
    catalog = json.loads(CATALOG.read_text(encoding='utf-8'))
    extracted, missing = [], []
    for card in catalog['cards']:
        key = card_key(card['title'])
        if len(key) < 4:
            continue
        page, body = block_for(pages, key)
        if body is None:
            continue
        found = pairs(body.splitlines())
        if len(found) < 4:
            missing.append({'cardId': card['id'], 'page': page, 'found': len(found)})
            continue
        extracted.append({'cardId': card['id'], 'title': card['title'], 'page': page,
                          'bodyCharacters': len(card['body']),
                          'hasTable': '## Характеристики' in card['body'],
                          'facts': found})

    print(f'карточек с ТТХ: {len(extracted)} | без достаточных данных: {len(missing)}')
    for row in extracted[:args.limit]:
        print(f"\n--- {row['cardId']} | {row['title'][:48]} | стр.{row['page']} "
              f"| было {row['bodyCharacters']} симв.")
        for name, value in row['facts']:
            print(f'      {name:40s} {value}')
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps({'extracted': extracted, 'rejected': missing},
                                          ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print(f'\nотчёт: {args.report}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
