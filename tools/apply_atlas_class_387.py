#!/usr/bin/env python3
"""Say what class the atlas itself puts the unidentified boards in (catalog 387).

The 37 cards with `modelStatus: unidentified` are the ZMops-V atlas samples that the atlas own
authors did not identify. Two things were missing from those cards, and both come from the atlas
text itself, not from guesswork.

## The class name

Every page of «БРОШКА пиу.pdf» carries the same header line:

> НЛО – плата исполнительного устройства НЕ ИДЕНТИФИЦИРОВАННОЕ

So the atlas does not merely say "unknown sample": it says the sample is a **плата исполнительного
устройства** (an actuator board) whose model is not identified. None of the 37 cards said that. A
reader saw "НЛО 21 — образец атласа" and could not tell whether it was a board, a mine body or a
sense element. The section «Подпись и маркировка» now names the class and states that the class
comes from the atlas header, while the model inside it remains unidentified.

The abbreviation itself is worth spelling out: in this atlas «НЛО» is not a flying object but the
heading of the section («НЛО 21», «НЛО 22» are sample numbers), so the card says so and does not
leave the reader to guess.

## One sample shows where the board came from

`atlas-unidentified-p53-1` (НЛО 100) is photographed next to a strip of packaging with the word
**LOST MARY** on it — a brand of disposable electronic cigarettes. That is visible in the source
image and readable at magnification; it is not an inference. The card gains a note saying the board
sits next to that packaging in the atlas photograph, so the board is most likely a consumer
electronics part rather than a specialised component. Whether the atlas authors photographed a vape
board on purpose or by accident is not stated by the atlas, and the card does not decide it either.

A second sample, `atlas-unidentified-p60-1`, shows a board in a clear case with a USB connector, an
LED and a part printed «BUZZER» — again a consumer part, and the card says so as an observation of
what is visible.

## Что не делалось

The other 35 samples stay as they are. The atlas prints no designation for them, and inventing a
manufacturer from the shape of a green PCB would be exactly the kind of guess this catalogue avoids.
"""
import argparse
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, PARA, write_short_report

VERSION = 387
SQLITE_PIN = (3, 45, 1)

CLASS_SECTION = '## Класс по атласу'
CLASS_TEXT = (
    'Атлас относит образец к классу «плата исполнительного устройства»: на каждой странице бюллетеня '
    'стоит общая строка «НЛО – плата исполнительного устройства НЕ ИДЕНТИФИЦИРОВАННОЕ». Значит, '
    'неопознана именно модель внутри этого класса, а не сам тип предмета. Сокращение «НЛО» здесь — '
    'заголовок раздела атласа, а не «неопознанный летающий объект»; номера «НЛО 21», «НЛО 22» и '
    'далее — условные номера позиций.')

NOTES = {
    'atlas-unidentified-p53-1': (
        '## Что видно на снимке',
        'На фотографии атласа рядом с платой лежит полоса упаковки с надписью «LOST MARY» — это '
        'марка одноразовых электронных сигарет. Надпись читается при увеличении снимка и относится '
        'к упаковке, а не к самой плате. Из этого следует только то, что плата, вероятнее всего, '
        'бытовая, а не специализированный компонент; атлас не объясняет, попала ли она в кадр '
        'случайно, и карточка этого тоже не утверждает.'),
    'atlas-unidentified-p60-1': (
        '## Что видно на снимке',
        'Плата стоит в прозрачном корпусе с разъёмом USB; на ней видны светодиод и деталь с '
        'надписью «BUZZER». Это признаки бытового изделия (зарядное устройство или подобное), а не '
        'специализированного узла боеприпаса. Надписи приведены как прочитанные на снимке; '
        'изготовитель по ним не устанавливается.'),
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    cards = {card['id']: card for card in data['cards']}

    targets = [card for card in data['cards'] if card.get('modelStatus') == 'unidentified']
    if len(targets) != 37:
        raise RuntimeError('ожидалось 37 карточек unidentified, найдено %d' % len(targets))

    touched = 0
    for card in targets:
        if CLASS_SECTION in card['body']:
            raise RuntimeError('%s: раздел уже добавлен' % card['id'])
        blocks = [block.strip() for block in card['body'].split(PARA) if block.strip()]
        # вставляем после «Подпись и маркировка», чтобы класс шёл сразу за условным номером
        index = next((i for i, block in enumerate(blocks)
                      if block == '## Подпись и маркировка'), None)
        if index is None:
            raise RuntimeError('%s: нет раздела «Подпись и маркировка»' % card['id'])
        # тело раздела — до следующего заголовка
        insert_at = index + 1
        while insert_at < len(blocks) and not blocks[insert_at].startswith('##'):
            insert_at += 1
        blocks[insert_at:insert_at] = [CLASS_SECTION, CLASS_TEXT]
        note = NOTES.get(card['id'])
        if note:
            blocks.extend(note)
        card['body'] = PARA.join(blocks) + NL
        touched += 1
    print('класс добавлен карточкам: %d' % touched)
    print('снимков с пояснением: %d' % len(NOTES))

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'classAdded': touched, 'notes': len(NOTES), 'catalogVersion': VERSION,
              'cards': len(data['cards']), 'shortArticlesLeft': len(short)}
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
