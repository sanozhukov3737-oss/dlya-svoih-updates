#!/usr/bin/env python3
"""Tell apart two photos of one mine from two copies of one photograph.

The card shows every image it has, and that is right: one shot of a mine rarely reveals its shape,
so a second view from another angle helps. But some cards carry the same photograph twice — usually
a small crop from one book and a larger scan of the same frame from another — and there the second
copy adds nothing while it costs a tap and pack space.

The two cases are distinguished by a perceptual hash (difference hash, dHash). The same frame,
rescaled or re-compressed, keeps a small Hamming distance; a different angle of the same object does
not. Only near-identical pictures are reported as duplicates; everything else is left alone,
including two shots that look similar but differ in lighting or position.

    python tools/audit_image_variants.py            # сводка
    python tools/audit_image_variants.py --markdown research/image-variants-379/README.md
"""
import argparse
import collections
import json
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / 'content/catalog.json'
ASSETS = ROOT / 'app/src/main/assets'

# порог подобран так, чтобы пересжатие и масштаб считались копией, а смена ракурса — нет
DUPLICATE_DISTANCE = 6


def dhash(path, size=8):
    with Image.open(path) as source:
        grey = source.convert('L').resize((size + 1, size), Image.Resampling.LANCZOS)
    pixels = list(grey.get_flattened_data()) if hasattr(grey, 'get_flattened_data')         else list(grey.getdata())
    bits = 0
    for row in range(size):
        for column in range(size):
            left = pixels[row * (size + 1) + column]
            right = pixels[row * (size + 1) + column + 1]
            bits = (bits << 1) | (1 if left > right else 0)
    return bits


def distance(first, second):
    return bin(first ^ second).count('1')


def analyse():
    data = json.loads(CATALOG.read_text(encoding='utf-8'))
    cards = []
    unreadable = []
    for card in data['cards']:
        images = card.get('images', [])
        if len(images) < 2:
            continue
        hashed = []
        for image in images:
            path = ASSETS / image['localPath']
            if not path.is_file():
                unreadable.append((card['id'], image['localPath']))
                continue
            hashed.append((image, dhash(path), path.stat().st_size))
        pairs = []
        for index, (image, value, size) in enumerate(hashed):
            for other, other_value, other_size in hashed[index + 1:]:
                gap = distance(value, other_value)
                if gap <= DUPLICATE_DISTANCE:
                    keep, drop = ((image, other) if size >= other_size else (other, image))
                    pairs.append({'distance': gap, 'keep': keep['id'], 'drop': drop['id'],
                                  'keepBytes': max(size, other_size),
                                  'dropBytes': min(size, other_size),
                                  'keepPath': keep['localPath'], 'dropPath': drop['localPath']})
        if pairs:
            cards.append({'cardId': card['id'], 'title': card['title'],
                          'images': len(images), 'pairs': pairs})
    return cards, unreadable, len(data['cards'])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--markdown')
    parser.add_argument('--json')
    args = parser.parse_args()

    cards, unreadable, total = analyse()
    drops = sum(len(card['pairs']) for card in cards)
    freed = sum(pair['dropBytes'] for card in cards for pair in card['pairs'])
    print('карточек в каталоге: %d' % total)
    with_images = sum(1 for card in json.loads(CATALOG.read_text(encoding='utf-8'))['cards']
                      if len(card.get('images', [])) > 1)
    print('карточек с 2+ снимками: %d' % with_images)
    print('карточек с копией кадра: %d' % len(cards))
    print('лишних файлов: %d' % drops)
    print('освобождается: %.1f МБ' % (freed / 1048576))
    if unreadable:
        print('не найдено файлов: %d' % len(unreadable))
    if args.json:
        Path(args.json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json).write_text(json.dumps({'cards': cards, 'unreadable': unreadable},
                                              ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    if args.markdown:
        lines = ['# Копии одного кадра в карточках', '',
                 'Отчёт сгенерирован `tools/audit_image_variants.py`.', '',
                 '| | |', '| --- | --- |',
                 '| Карточек с копией кадра | %d |' % len(cards),
                 '| Лишних файлов | %d |' % drops,
                 '| Освобождается | %.1f МБ |' % (freed / 1048576), '',
                 'Порог различия — %d бит из 64. Кадры, отличающиеся ракурсом, в список не попадают.'
                 % DUPLICATE_DISTANCE, '']
        for card in cards:
            lines.append('### `%s` — %s' % (card['cardId'], card['title']))
            lines.append('')
            for pair in card['pairs']:
                lines.append('- расстояние %d: оставить `%s`, снять `%s`'
                             % (pair['distance'], pair['keep'], pair['drop']))
            lines.append('')
        target = Path(args.markdown)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text('\n'.join(lines) + '\n', encoding='utf-8')
        print('отчёт: %s' % target)
    return 0


if __name__ == '__main__':
    sys.exit(main())
