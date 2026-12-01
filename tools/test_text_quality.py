"""Guard catalog text invariants: unique bodies, present sources, reportable gaps.

The quality audit (tools/audit_card_quality.py) groups cards by identical body text and
lists articles below its length threshold. Two of those findings are mechanical and belong
in the test suite: no two cards may share an identical article, and every card must keep at
least one source. Short articles are allowed — a terser card is better than an invented
one — but the count is tracked so a regression is visible.
"""
import hashlib
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
CATALOG = json.loads((ROOT / 'content/catalog.json').read_text(encoding='utf-8'))
CARDS = CATALOG['cards']
SHORT_LIMIT = 350  # same threshold as tools/audit_card_quality.py
SHORT_REPORT = ROOT / 'research/text-quality-272/short-articles.json'


class TextQualityTests(unittest.TestCase):
    def test_no_two_cards_share_an_identical_article(self):
        seen = {}
        duplicates = []
        for card in CARDS:
            digest = hashlib.sha256(card['body'].encode()).hexdigest()
            if digest in seen:
                duplicates.append([seen[digest], card['id']])
            else:
                seen[digest] = card['id']
        self.assertEqual([], duplicates)

    def test_every_card_keeps_a_source(self):
        missing = [card['id'] for card in CARDS if not card['sources']]
        self.assertEqual([], missing)

    def test_titles_are_unique(self):
        titles = {}
        duplicates = []
        for card in CARDS:
            if card['title'] in titles:
                duplicates.append([titles[card['title']], card['id'], card['title']])
            titles[card['title']] = card['id']
        self.assertEqual([], duplicates)

    def test_every_article_has_text_after_a_heading(self):
        # Articles may open with a heading or with a lead paragraph, but a heading with no
        # text under it is a broken card.
        broken = []
        for card in CARDS:
            body = card['body'].strip()
            if not body:
                broken.append(card['id'])
                continue
            blocks = [b for b in body.split('\n\n') if b.strip()]
            for index, block in enumerate(blocks):
                if block.startswith('## ') and (index == len(blocks) - 1
                                                or blocks[index + 1].startswith('## ')):
                    broken.append(card['id'])
                    break
        self.assertEqual([], broken)

    def test_short_articles_match_the_recorded_work_list(self):
        """Expanding a card needs its source text, so the list is recorded, not guessed."""
        short = {card['id'] for card in CARDS if len(card['body']) < SHORT_LIMIT}
        self.assertTrue(SHORT_REPORT.is_file(), 'Run tools/apply_text_quality_272.py first')
        recorded = {row['cardId'] for row in
                    json.loads(SHORT_REPORT.read_text(encoding='utf-8'))['cards']}
        self.assertEqual(recorded, short)

    def test_caption_caliber_matches_the_card_title(self):
        """A caption naming a different caliber than the card is a copy error."""
        sys.path.insert(0, str(ROOT / 'tools'))
        from audit_shared_images import calibers
        mismatched = []
        for card in CARDS:
            title_numbers = {number for number, _ in calibers(card['title'])}
            if not title_numbers:
                continue
            for image in card['images']:
                caption_numbers = {number for number, _ in calibers(image['caption'])}
                if caption_numbers and not (title_numbers & caption_numbers):
                    mismatched.append({'cardId': card['id'], 'title': sorted(title_numbers),
                                       'caption': sorted(caption_numbers)})
        self.assertEqual([], mismatched)


if __name__ == '__main__':
    unittest.main()
