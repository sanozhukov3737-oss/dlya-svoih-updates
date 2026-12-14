"""Mirror every rule the app checks when it imports a catalog pack.

`ContentUpdater.validate` runs on the device before applying an update. If the catalog breaks one
of its rules, the update is refused and users stay on the old version — which is exactly what
happened in batch 390, when two cards were flagged `archived: 1` and the Kotlin side has
`require(card.rowId > 0 && !card.archived)`.

The rules below are copied from `app/src/main/java/ru/dlyasvoih/app/data/update/ContentUpdater.kt`
with the line they come from, so that a change on the Kotlin side can be compared against this file.
"""
import json
import re
import sqlite3
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / 'content/catalog.json'
DATABASE = ROOT / 'app/src/main/assets/database/guide-v29.db'

SAFE_ID = re.compile(r'^[a-z0-9][a-z0-9-]{0,95}$')
SECTIONS = {'AMMUNITION', 'ATGM', 'SVO', 'MEDICINE'}
CONTENT_STATUS = {'demo', 'medical_review_required', 'reviewed', 'source_only', 'candidate'}
SOURCE_GRADE = {'A', 'B', 'legacy'}


def android_length(value):
    """ContentUpdater uses Kotlin String.length — UTF-16 code units, not code points."""
    return len(value.encode('utf-16-le')) // 2


def limited(value, limit, allow_empty=False):
    return android_length(value) <= limit and (allow_empty or value.strip() != '')


class UpdaterContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(CATALOG.read_text(encoding='utf-8'))

    def test_table_sizes_within_updater_bounds(self):
        """`require(count(source, "cards") in 1..50_000 && … images <= 20_000 && sources <= 100_000…)`"""
        cards = self.data['cards']
        images = sum(len(card.get('images', [])) for card in cards)
        sources = sum(len(card.get('sources', [])) for card in cards)
        pairs = sum(len(card.get('countries', [])) for card in cards)
        self.assertTrue(1 <= len(cards) <= 50_000, len(cards))
        self.assertTrue(1 <= len(self.data['countries']) <= 256, len(self.data['countries']))
        self.assertTrue(1 <= len(self.data['categories']) <= 512, len(self.data['categories']))
        self.assertLessEqual(images, 20_000)
        self.assertLessEqual(sources, 100_000)
        self.assertLessEqual(pairs, 200_000)

    def test_countries_are_safe_and_russia_is_present(self):
        """`safeId(country.id); limited(country.name, 120); require(hasRussia)`"""
        failures = [country['id'] for country in self.data['countries']
                    if not SAFE_ID.match(country['id'])
                    or not limited(country.get('name', ''), 120)]
        self.assertEqual([], failures[:10])
        self.assertIn('ru', {country['id'] for country in self.data['countries']},
                      'В каталоге отсутствует Россия')

    def test_categories_are_safe(self):
        """`safeId(category.id); section(category.section); limited(category.title, 200)`"""
        failures = [category['id'] for category in self.data['categories']
                    if not SAFE_ID.match(category['id'])
                    or category.get('section') not in SECTIONS
                    or not limited(category.get('title', ''), 200)]
        self.assertEqual([], failures[:10])

    def test_card_fields_fit_updater_limits(self):
        """`safeId; rowId > 0; !archived; section; title 200; summary 600; body 100_000; tags 2000`"""
        failures = []
        for card in self.data['cards']:
            if not SAFE_ID.match(card['id']) or not isinstance(card.get('rowid'), int) \
                    or card['rowid'] < 1:
                failures.append((card['id'], 'id/rowid'))
            if card.get('archived'):
                failures.append((card['id'], 'archived'))
            if card.get('section') not in SECTIONS:
                failures.append((card['id'], 'section'))
            for field, limit in (('title', 200), ('summary', 600), ('body', 100_000)):
                if not limited(card.get(field, ''), limit):
                    failures.append((card['id'], field))
            if not limited(' · '.join(card.get('tags', [])), 2000, allow_empty=True):
                failures.append((card['id'], 'tags'))
            if card.get('contentStatus') not in CONTENT_STATUS:
                failures.append((card['id'], 'contentStatus'))
            if not limited(card.get('modelStatus', ''), 40):
                failures.append((card['id'], 'modelStatus'))
            if card.get('sourceGrade') not in SOURCE_GRADE:
                failures.append((card['id'], 'sourceGrade'))
            for field in ('reviewedAt', 'verifiedAt'):
                value = card.get(field)
                if value is not None and not limited(value, 40):
                    failures.append((card['id'], field))
        self.assertEqual([], failures[:10], failures[:10])

    def test_images_fit_updater_limits(self):
        """`safeId; caption 600; position 0..11; localPath images/; at most 12 per card`"""
        failures = []
        for card in self.data['cards']:
            if len(card.get('images', [])) > 12:
                failures.append((card['id'], 'images > 12'))
            for picture in card.get('images', []):
                if not SAFE_ID.match(picture['id']):
                    failures.append((picture['id'], 'id'))
                if not limited(picture.get('caption', ''), 600):
                    failures.append((picture['id'], 'caption'))
                if not 0 <= picture.get('position', -1) <= 11:
                    failures.append((picture['id'], 'position'))
                if not picture.get('localPath', '').startswith('images/'):
                    failures.append((picture['id'], 'localPath'))
                if not picture.get('thumbnailPath', '').startswith('thumbs/'):
                    failures.append((picture['id'], 'thumbnailPath'))
        self.assertEqual([], failures[:10], failures[:10])

    def test_sources_fit_updater_limits(self):
        """`safeId; title 500; url <= 2048 and startsWith("https://"); accessedAt 40`"""
        failures = []
        for card in self.data['cards']:
            for source in card.get('sources', []):
                if not SAFE_ID.match(source['id']):
                    failures.append((source['id'], 'id'))
                if not limited(source.get('title', ''), 500):
                    failures.append((source['id'], 'title'))
                url = source.get('url')
                if url is not None and (not url.startswith('https://')
                                        or android_length(url) > 2048):
                    failures.append((source['id'], 'url'))
                accessed = source.get('accessedAt')
                if accessed is not None and not limited(accessed, 40):
                    failures.append((source['id'], 'accessedAt'))
        self.assertEqual([], failures[:10], failures[:10])

    def test_section_matches_category(self):
        """`SELECT … WHERE c.section != k.section LIMIT 1` → «Раздел карточки не совпал с категорией»"""
        sections = {category['id']: category['section'] for category in self.data['categories']}
        failures = [card['id'] for card in self.data['cards']
                    if sections.get(card['categoryId']) != card['section']]
        self.assertEqual([], failures[:10])

    def test_no_archived_and_no_service_tables_in_the_built_database(self):
        """The pack carries no favourites or reading history; the schema must have no archived cards."""
        self.assertTrue(DATABASE.is_file(), 'База ещё не собрана')
        connection = sqlite3.connect(DATABASE)
        try:
            archived = connection.execute('SELECT COUNT(*) FROM cards WHERE archived != 0').fetchone()[0]
            self.assertEqual(0, archived, 'архивных карточек в базе быть не должно')
            for table in ('favorites', 'reading'):
                count = connection.execute('SELECT COUNT(*) FROM %s' % table).fetchone()[0]
                self.assertEqual(0, count, '%s должен быть пустым в пакете' % table)
            metadata = connection.execute('SELECT COUNT(*) FROM metadata').fetchone()[0]
            self.assertLessEqual(metadata, 16)
            broken = connection.execute('PRAGMA foreign_key_check').fetchall()
            self.assertEqual([], broken, 'нарушены связи карточек')
        finally:
            connection.close()


if __name__ == '__main__':
    unittest.main()
