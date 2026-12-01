"""Check aligned fields and the real Room comparison query, including wrong-category family IDs."""
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class QuickComparisonTests(unittest.TestCase):
    def test_labels_order_missing_values_variants_and_full_table(self):
        java = shutil.which('java')
        self.assertIsNotNone(java)
        sources = [ROOT / f'app/src/main/java/ru/dlyasvoih/app/ui/content/{name}.java'
                   for name in ('ReferenceBodyParser', 'ReaderContent', 'ComparisonContent')]
        sources.append(ROOT / 'test-common/HostComparisonChecks.java')
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run([java, '-m', 'jdk.compiler/com.sun.tools.javac.Main', '-encoding', 'UTF-8',
                                     '-d', directory, *map(str, sources)],
                                    capture_output=True, text=True, encoding='utf-8', timeout=30)
            self.assertEqual(0, result.returncode, result.stderr)
            result = subprocess.run([java, '-cp', directory, 'ru.dlyasvoih.app.ui.content.HostComparisonChecks'],
                                    capture_output=True, text=True, encoding='utf-8', timeout=30)
            self.assertEqual(0, result.returncode, result.stderr)

    def test_comparison_never_crosses_categories_or_sections(self):
        dao = (ROOT / 'app/src/main/java/ru/dlyasvoih/app/data/local/GuideDao.kt').read_text(encoding='utf-8')
        query = re.search(r'@Query\("""((?:(?!""").)*)"""\)\s*fun comparisonCards', dao, re.S).group(1)

        def compare(db, current, family):
            sql = query.replace(':familyIds', ','.join('?' for _ in family) if family else 'NULL').replace(':id', '?')
            params = []
            for match in re.finditer(r':id|:familyIds', query):
                params.extend([current] if match.group() == ':id' else family)
            return db.execute(sql, params).fetchall()

        with sqlite3.connect(':memory:') as db:
            db.execute('CREATE TABLE cards(id TEXT, section TEXT, categoryId TEXT, archived INT, sortTitle TEXT, title TEXT DEFAULT "", summary TEXT DEFAULT "", thumbnailPath TEXT, contentStatus TEXT DEFAULT "demo", modelStatus TEXT DEFAULT "legacy")')
            db.execute('CREATE TABLE card_countries(cardId TEXT, countryId TEXT)')
            db.executemany('INSERT INTO cards(id,section,categoryId,archived,sortTitle) VALUES(?,?,?,?,?)', [
                ('current', 'S1', 'C1', 0, 'a'), ('correct', 'S1', 'C1', 0, 'b'),
                ('wrong-category', 'S1', 'C2', 0, 'c'), ('wrong-section', 'S2', 'C1', 0, 'd'),
                ('archived', 'S1', 'C1', 1, 'e')])
            self.assertEqual(['correct'], [r[0] for r in compare(db, 'current',
                ['current', 'correct', 'wrong-category', 'wrong-section', 'archived'])])
            db.executemany('INSERT INTO cards(id,section,categoryId,archived,sortTitle) VALUES(?,?,?,?,?)',
                [(f'option-{i}', 'S1', 'C1', 0, f'z{i:02}') for i in range(25)])
            rows = compare(db, 'current', [])
            self.assertEqual(26, len(rows))
            self.assertTrue(all(len(r) == 8 for r in rows), 'Candidates must not load article bodies')
        with sqlite3.connect(ROOT / 'app/src/main/assets/database/guide-v29.db') as db:
            for current, section, category in db.execute('SELECT id,section,categoryId FROM cards'):
                rows = compare(db, current, ['eng-pmn', 'grenade-rgn', 'first-aid-burn'])
                self.assertTrue(all(r[0] != current and (r[1], r[5]) == (section, category) for r in rows), current)


if __name__ == '__main__':
    unittest.main()
