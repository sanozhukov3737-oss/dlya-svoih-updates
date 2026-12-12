"""Card structure guards: no repeated section headings, no empty sections.

Both bugs this file guards against actually happened. Batches of zapal cards («Сборка Евгений
Кравченко.pdf») applied the same section twice, so five cards carried «## Устройство» and
«## Характеристики по листу плаката» three times each. And batch 376 appended a block that ended
with «## При обнаружении» to a card that already had that section. In the reader both look like a
broken article: navigation lists the same heading several times and the text repeats.
"""
import collections
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / 'content/catalog.json'


def paragraphs(body):
    return [block.strip() for block in body.split('\n\n') if block.strip()]


class CardStructureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(CATALOG.read_text(encoding='utf-8'))

    def test_no_repeated_section_headings(self):
        failures = []
        for card in self.data['cards']:
            headings = [block for block in paragraphs(card['body']) if block.startswith('##')]
            repeated = {name: count for name, count in collections.Counter(headings).items()
                        if count > 1}
            if repeated:
                failures.append((card['id'], repeated))
        self.assertEqual([], failures[:10],
                         '%d карточек с повторяющимися заголовками разделов' % len(failures))

    def test_no_empty_sections(self):
        failures = []
        for card in self.data['cards']:
            blocks = paragraphs(card['body'])
            for index, block in enumerate(blocks):
                if not block.startswith('##'):
                    continue
                if index == len(blocks) - 1 or blocks[index + 1].startswith('##'):
                    failures.append((card['id'], block))
        self.assertEqual([], failures[:10], '%d пустых разделов' % len(failures))

    def test_no_duplicated_sections(self):
        """Один и тот же раздел не должен идти дважды.

        Повтор таблицы под разными заголовками — это норма: в семейных карточках два исполнения
        могут иметь одинаковые числа, и каждая таблица стоит под именем своей модели. Ошибка —
        когда совпадают и заголовок, и первый абзац под ним.
        """
        failures = []
        for card in self.data['cards']:
            blocks = paragraphs(card['body'])
            sections, heading = [], None
            for block in blocks:
                if block.startswith('##'):
                    heading = block
                    sections.append([heading, None])
                elif sections and sections[-1][1] is None:
                    sections[-1][1] = block
            seen = collections.Counter((head, first or '') for head, first in sections)
            duplicated = [pair[0] for pair, count in seen.items() if count > 1]
            if duplicated:
                failures.append((card['id'], duplicated))
        self.assertEqual([], failures[:10], '%d карточек с повторяющимися разделами'
                         % len(failures))


if __name__ == '__main__':
    unittest.main()
