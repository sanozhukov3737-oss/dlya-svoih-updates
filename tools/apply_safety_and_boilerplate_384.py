#!/usr/bin/env python3
"""Give ammunition cards a safety section and drop the empty image boilerplate (catalog 384).

Two text-only repairs, chosen because they change what a reader sees without needing new documents.

## A. 1001 ammunition card had no «## При обнаружении»

In the `AMMUNITION` section 1116 cards lacked the section; 115 of them are reference articles about
how to read a section, sensor overviews and contact-sensor boards, where a «do not touch» warning
makes no sense. The remaining 1001 are real items — mines, grenades, shells, submunitions, fuzes,
warheads, mortars, small-arms cartridges, charges — and 793 of them even carry a photograph.

This matters beyond tidiness: the share button (`buildShareText` in `DetailScreen.kt`) lifts exactly
that section into the shared text, so sharing one of those cards sent the name and the summary with
no safety line at all.

The wording is not invented. The catalogue already carries it in 1246 cards, and two sentences cover
almost all of them:

* the neutral one, used 619 times: «Не приближайтесь, не трогайте и не перемещайте предмет…»;
* the mine one, used 478 times, which adds «При подозрении на мину оставайтесь на месте до помощи
  специалистов».

The mine sentence goes to the mine categories, the neutral one to everything else. Nothing else in
the card changes.

## B. 938 cards carried a note about our own work instead of information

The section «## Иллюстрация» exists in 1020 cards, and 995 of those hold one of two sentences:

| Текст | Сколько | Что с ним сделано |
| --- | --- | --- |
| «Наружный вид приведён по странице, указанной в подписи; исходная окраска сохранена» | 536 | убрано |
| «Отдельный подтверждённый наружный вид этого исполнения в карточку не добавлен» | 402, **все с фотографией** | убрано |
| то же самое | 44, **без фотографии** | оставлено: здесь оно честно объясняет, почему картинки нет |
| содержательные (какой лист памятки, что на нём, про реконструкцию) | 38 | оставлены |

The first sentence now duplicates the caption, which since catalog 379 lives in the sources block.
The second one is worse than useless on those 402 cards: the card has a photograph and the text says
the exterior view was not added. Both are removed where they say nothing.

## Что осталось намеренно

The 44 cards without a photograph keep the sentence, because there it is a real statement: an
exterior view exists in the source, it was not added, and the reader is told so.
"""
import argparse
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, PARA, insert_before_notes, write_short_report

VERSION = 384
SQLITE_PIN = (3, 45, 1)

SAFETY_HEADING = '## При обнаружении'
SAFETY_NEUTRAL = ('Не приближайтесь, не трогайте и не перемещайте предмет. Отойдите по уже '
                  'пройденному пути, предупредите окружающих и сообщите местным экстренным службам.')
SAFETY_MINE = ('Внешний вид не подтверждает безопасность предмета. Остановитесь, не приближайтесь, '
               'не трогайте и не перемещайте его. Предупредите окружающих и сообщите местным '
               'экстренным службам. При подозрении на мину оставайтесь на месте до помощи '
               'специалистов.')

MINE_CATEGORIES = {'mines-antipersonnel', 'mines-antitank', 'mines-antibottom', 'mines-special',
                   'mines-naval', 'mines-antivehicle', 'mines-antiland', 'mine-fuzes'}

# обзорные и справочные статьи: предупреждение о находке к ним не относится
EXEMPT_CATEGORIES = {'engineering-reference', 'reference', 'engineering', 'target-sensors-boards'}
EXEMPT_IDS = {'suspected-object', 'ammo-reference-scope', 'sensors-contact-overview',
              'sensors-noncontact-overview', 'sensors-initiation-boards-overview'}

IMAGE_HEADING = '## Иллюстрация'
IMAGE_BOILERPLATE = {
    'Наружный вид приведён по странице, указанной в подписи; исходная окраска сохранена.',
    'Отдельный подтверждённый наружный вид этого исполнения в карточку не добавлен.',
}


def drop_empty_image_section(body):
    """Убрать «## Иллюстрация», если под ней только служебная фраза, а фото в карточке есть."""
    blocks = [block for block in body.split(PARA) if block.strip()]
    out, dropped, index = [], False, 0
    while index < len(blocks):
        block = blocks[index]
        if (block.strip() == IMAGE_HEADING and index + 1 < len(blocks)
                and blocks[index + 1].strip() in IMAGE_BOILERPLATE):
            dropped = True
            index += 2
            continue
        out.append(block)
        index += 1
    return PARA.join(out) + NL, dropped


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))

    # --- A: раздел безопасности
    safety, skipped = [], []
    for card in data['cards']:
        if card['section'] != 'AMMUNITION':
            continue
        if SAFETY_HEADING in card['body']:
            continue
        if card['categoryId'] in EXEMPT_CATEGORIES or card['id'] in EXEMPT_IDS:
            skipped.append(card['id'])
            continue
        text = SAFETY_MINE if card['categoryId'] in MINE_CATEGORIES else SAFETY_NEUTRAL
        card['body'] = insert_before_notes(card['body'], [SAFETY_HEADING, text])
        safety.append(card['id'])
    print('раздел «При обнаружении» добавлен: %d карточек' % len(safety))
    print('пропущено справочных статей: %d' % len(skipped))

    # --- B: пустой раздел «Иллюстрация»
    cleaned, kept = [], []
    for card in data['cards']:
        if IMAGE_HEADING not in card['body']:
            continue
        if not card.get('images'):
            kept.append(card['id'])
            continue
        body, dropped = drop_empty_image_section(card['body'])
        if dropped:
            card['body'] = body
            cleaned.append(card['id'])
        else:
            kept.append(card['id'])
    print('пустой «## Иллюстрация» убран: %d карточек' % len(cleaned))
    print('раздел «Иллюстрация» сохранён: %d карточек' % len(kept))

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'safetyAdded': len(safety), 'imageSectionsRemoved': len(cleaned),
              'catalogVersion': VERSION, 'cards': len(data['cards']),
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
