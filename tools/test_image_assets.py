"""Every packaged image must belong to a card, and every card image must exist.

Unreferenced files are dead weight in the APK: assets/images and assets/thumbs are
copied into the application as-is. The check also catches the opposite mistake — a
catalog entry pointing at a missing file — which would only surface as a blank
picture on a phone.
"""
import json
import os
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'app/src/main/assets'
CARDS = json.loads((ROOT / 'content/catalog.json').read_text(encoding='utf-8'))['cards']
IMAGES = {os.path.basename(image['localPath']) for card in CARDS for image in card['images']}
THUMBS = {os.path.basename(image['thumbnailPath']) for card in CARDS for image in card['images']}


def names(directory):
    return {entry.name for entry in (ASSETS / directory).iterdir() if entry.is_file()}


class ImageAssetTests(unittest.TestCase):
    def test_packaged_images_are_all_referenced(self):
        for directory, referenced in (('images', IMAGES), ('thumbs', THUMBS)):
            with self.subTest(directory=directory):
                orphans = sorted(names(directory) - referenced)
                self.assertEqual([], orphans[:10],
                                 f'{len(orphans)} unreferenced files in assets/{directory}')

    def test_referenced_images_exist(self):
        for directory, referenced in (('images', IMAGES), ('thumbs', THUMBS)):
            with self.subTest(directory=directory):
                missing = sorted(referenced - names(directory))
                self.assertEqual([], missing[:10],
                                 f'{len(missing)} catalog entries have no file in assets/{directory}')

    def test_bindings_match_the_bundled_database(self):
        import sqlite3
        with sqlite3.connect(f'file:{ASSETS / "database/guide-v29.db"}?mode=ro', uri=True) as db:
            stored = {row[0].split('/')[-1] for row in db.execute('SELECT localPath FROM images')}
        self.assertEqual(IMAGES, stored)


if __name__ == '__main__':
    unittest.main()
