"""Card structure guards: no repeated section headings, no empty sections.

Both bugs this file guards against actually happened. Batches of zapal cards («Сборка Евгений
Кравченко.pdf») applied the same section twice, so five cards carried «## Устройство» and
«## Характеристики по листу плаката» three times each. And batch 376 appended a block that ended
with «## При обнаружении» to a card that already had that section. In the reader both look like a
broken article: navigation lists the same heading several times and the text repeats.
"""
import collections
import sys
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
                following = blocks[index + 1] if index + 1 < len(blocks) else ''
                # «####» — подзаголовок внутри раздела, он тоже содержимое
                if not following or (following.startswith('##') and not following.startswith('####')):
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


class ImageVariantTests(unittest.TestCase):
    """Два снимка в карточке должны показывать два вида, а не один кадр дважды.

    Один снимок мины редко даёт понять форму, поэтому два изображения — это норма и польза.
    Ошибка — когда под ними лежит одна и та же фотография: обычно меньшая копия из другой книги.
    """

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(ROOT / 'tools'))
        from audit_image_variants import DUPLICATE_DISTANCE, dhash, distance
        cls.data = json.loads(CATALOG.read_text(encoding='utf-8'))
        cls.assets = ROOT / 'app/src/main/assets'
        cls.limit = DUPLICATE_DISTANCE
        cls.hash = staticmethod(dhash)
        cls.distance = staticmethod(distance)

    def test_no_card_repeats_one_photograph(self):
        failures = []
        for card in self.data['cards']:
            images = card.get('images', [])
            if len(images) < 2:
                continue
            hashed = []
            for image in images:
                path = self.assets / image['localPath']
                if path.is_file():
                    hashed.append((image['localPath'], self.hash(path)))
            for index, (first_path, first) in enumerate(hashed):
                for second_path, second in hashed[index + 1:]:
                    gap = self.distance(first, second)
                    if gap <= self.limit:
                        failures.append((card['id'], first_path, second_path, gap))
        self.assertEqual([], failures[:10], '%d пар одинаковых снимков в одной карточке'
                         % len(failures))

    def test_no_caption_claims_a_smaller_copy_of_the_same_shot(self):
        """Формулировка, которая оказалась ложной в 27 карточках."""
        failures = []
        for card in self.data['cards']:
            for image in card.get('images', []):
                if 'ранее использованного снимка' in image.get('caption', ''):
                    failures.append((card['id'], image['id']))
        self.assertEqual([], failures[:10])


class SafetySectionTests(unittest.TestCase):
    """Боеприпас без раздела «При обнаружении» — это карточка без инструкции по безопасности.

    Кнопка «Поделиться» вытягивает из карточки именно этот раздел (`buildShareText` →
    `findingsSection` в DetailScreen.kt). Если раздела нет, в пересланном тексте не остаётся ни
    слова о том, что предмет нельзя трогать, — поэтому раздел проверяется здесь, а не глазами.
    """

    MINE_CATEGORIES = {'mines-antipersonnel', 'mines-antitank', 'mines-antibottom', 'mines-special',
                       'mines-naval', 'mines-antivehicle', 'mines-antiland', 'mine-fuzes'}
    EXEMPT_CATEGORIES = {'engineering-reference', 'reference', 'engineering',
                         'target-sensors-boards'}
    EXEMPT_IDS = {'suspected-object', 'ammo-reference-scope', 'sensors-contact-overview',
                  'sensors-noncontact-overview', 'sensors-initiation-boards-overview'}

    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(CATALOG.read_text(encoding='utf-8'))

    def test_every_ammunition_card_has_the_safety_section(self):
        failures = []
        for card in self.data['cards']:
            if card['section'] != 'AMMUNITION' or card.get('archived'):
                continue          # архивные записи скрыты в приложении и содержат только след слияния
            if card['categoryId'] in self.EXEMPT_CATEGORIES or card['id'] in self.EXEMPT_IDS:
                continue
            if '## При обнаружении' not in card['body']:
                failures.append((card['id'], card['categoryId']))
        self.assertEqual([], failures[:10],
                         '%d карточек боеприпасов без раздела «При обнаружении»' % len(failures))

    def test_the_safety_section_actually_says_what_not_to_do(self):
        """Раздел должен содержать запрет, а не общую фразу.

        Формулировок в каталоге несколько («не приближайтесь», «не трогайте», вариант с оговоркой
        про мину), и сводить их к одной не нужно: важно, что запрет в разделе есть.
        """
        failures = []
        for card in self.data['cards']:
            blocks = paragraphs(card['body'])
            for index, block in enumerate(blocks):
                if block != '## При обнаружении':
                    continue
                body = []
                for following in blocks[index + 1:]:
                    if following.startswith('##'):
                        break
                    body.append(following)
                text = ' '.join(body).lower()
                if not body or ('не приближайтесь' not in text and 'не трогайте' not in text):
                    failures.append(card['id'])
        self.assertEqual([], failures[:10],
                         '%d карточек с пустым или бессодержательным разделом «При обнаружении»'
                         % len(failures))

    def test_no_image_section_that_only_repeats_the_caption(self):
        """Раздел, который сообщает «фото не добавлено» в карточке с фотографией, — противоречие."""
        boilerplate = {
            'Наружный вид приведён по странице, указанной в подписи; исходная окраска сохранена.',
            'Отдельный подтверждённый наружный вид этого исполнения в карточку не добавлен.',
        }
        failures = []
        for card in self.data['cards']:
            blocks = paragraphs(card['body'])
            for index, block in enumerate(blocks):
                if block != '## Об иллюстрации' or index + 1 >= len(blocks):
                    continue
                if blocks[index + 1] in boilerplate and card.get('images'):
                    failures.append(card['id'])
        self.assertEqual([], failures[:10],
                         '%d карточек с пустым разделом «Об иллюстрации» при наличии фото'
                         % len(failures))


class StatusTokenTests(unittest.TestCase):
    """`modelStatus` — токен, а не фраза: приложение и схема БД ждут латиницу в kebab-case."""

    TOKEN = __import__('re').compile(r'^[a-z][a-z0-9]*(-[a-z0-9_]+)*$')

    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(CATALOG.read_text(encoding='utf-8'))

    def test_model_status_is_a_latin_token(self):
        failures = [(card['id'], card.get('modelStatus')) for card in self.data['cards']
                    if not self.TOKEN.match(card.get('modelStatus', ''))]
        self.assertEqual([], failures[:10], '%d карточек с нетипичным modelStatus' % len(failures))

    def test_characteristics_section_is_not_a_second_title(self):
        """Раздел «Характеристики» не должен состоять из одной строки «Класс»."""
        failures = []
        for card in self.data['cards']:
            blocks = paragraphs(card['body'])
            for index, block in enumerate(blocks):
                if block != '## Характеристики' or index + 1 >= len(blocks):
                    continue
                if not blocks[index + 1].startswith('|'):
                    continue
                rows = [line for line in blocks[index + 1].split('\n') if line.startswith('|')][2:]
                keys = [row.strip('|').split('|')[0].strip() for row in rows]
                if len(rows) == 1 and keys[0] in ('Класс', 'Категория', 'Обозначение', 'Тип'):
                    failures.append(card['id'])
        self.assertEqual([], failures[:10],
                         '%d карточек с таблицей характеристик из одной строки-повтора'
                         % len(failures))


class SourceRecordTests(unittest.TestCase):
    """Записи источников не должны повторяться и не должны называть документ по-разному."""

    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(CATALOG.read_text(encoding='utf-8'))

    PROTECTED_SECTIONS = {'MEDICINE'}

    def test_no_duplicated_source_records(self):
        """Медицинские карточки исключены: там набор источников закреплён клинической проверкой."""
        failures = []
        for card in self.data['cards']:
            if card.get('section') in self.PROTECTED_SECTIONS:
                continue
            keys = collections.Counter(
                (source.get('url'), (source.get('title') or '').strip())
                for source in card.get('sources', []) if source.get('url'))
            repeated = {key: count for key, count in keys.items() if count > 1}
            if repeated:
                failures.append((card['id'], len(repeated)))
        self.assertEqual([], failures[:10],
                         '%d карточек с повторной записью источника' % len(failures))

    def test_the_mine_handbook_has_one_spelling(self):
        """Один документ под четырьмя именами путал и поиск, и самого читателя."""
        variants = {'«Справочник сапера “Минлей”»'}
        failures = []
        for card in self.data['cards']:
            for source in card.get('sources', []):
                title = source.get('title') or ''
                for match in __import__('re').finditer(r'«[^«»]*Минлей[^«»]*»', title):
                    if match.group(0) not in variants:
                        failures.append((card['id'], match.group(0)))
        self.assertEqual([], failures[:10],
                         '%d записей с иным написанием справочника' % len(failures))


class VerificationDateTests(unittest.TestCase):
    """Дата проверки не может быть раньше источника, на который карточка опирается.

    В каталоге было 1141 такой карточки: `verifiedAt` стояла 2026-09-09 из первоначального импорта,
    а источники добавлялись вплоть до декабря. Приложение печатает эту дату читателю как
    «Проверено», поэтому она обязана быть согласована с содержимым карточки.
    """

    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(CATALOG.read_text(encoding='utf-8'))

    def test_verification_is_not_earlier_than_the_newest_source(self):
        failures = []
        for card in self.data['cards']:
            if card.get('archived'):
                continue
            verified = card.get('verifiedAt')
            if not verified:
                continue
            accessed = [source.get('accessedAt') for source in card.get('sources', [])
                        if source.get('accessedAt')]
            if not accessed:
                continue
            latest = max(accessed)
            if latest > verified:
                failures.append((card['id'], verified, latest))
        self.assertEqual([], failures[:10],
                         '%d карточек, проверенных раньше собственных источников' % len(failures))


class CountryFieldTests(unittest.TestCase):
    """Страна, названная в таблице карточки, должна попадать в поле `countries`.

    Поле питает меню стран и фильтр «Страна → …». В каталоге было 45 карточек, где таблица прямо
    говорит «Страна по листу | Россия», а поле оставалось пустым: читатель видел страну в карточке,
    но не мог найти её через фильтр.
    """

    ROW = __import__('re').compile(r'\|\s*([^|]*?(?:страна|происхожд)[^|]*?)\s*\|\s*([^|]*?)\s*\|',
                                   __import__('re').I)
    SKIP_LABELS = ('исходная ссылка', 'редакция')
    SKIP_VALUES = ('проверяется', 'не установлен', 'не подтвержд', 'спорн', 'неизвест')

    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(CATALOG.read_text(encoding='utf-8'))

    def test_named_country_is_not_lost(self):
        failures = []
        for card in self.data['cards']:
            if card.get('countries'):
                continue
            for match in self.ROW.finditer(card['body']):
                label = match.group(1).strip().lower()
                value = match.group(2).strip()
                if any(skip in label for skip in self.SKIP_LABELS):
                    continue
                if any(skip in value.lower() for skip in self.SKIP_VALUES):
                    continue
                # значения-страны перечислены в tools/apply_country_field_389.py
                if value.lower().strip(' .') in {
                        'россия', 'russia', 'ссср', 'ussr', 'франция', 'france', 'бельгия',
                        'belgium', 'бельгия (belgium)', 'италия', 'italy', 'чехословакия',
                        'czechoslovakia', 'германия', 'germany', 'сша', 'usa',
                        'великобритания', 'united kingdom', 'китай', 'china', 'швеция', 'sweden',
                        'польша', 'poland', 'украина', 'ukraine'}:
                    failures.append((card['id'], value))
        self.assertEqual([], failures[:10],
                         '%d карточек с названной в таблице страной и пустым countries'
                         % len(failures))


class NumericCellTests(unittest.TestCase):
    """В поле с единицами измерения должно стоять число, а не описание изделия.

    Дефект из партии 391: на странице книги было несколько блоков, по одному на модель, и при
    переносе они склеились в один список. Заголовки моделей попали в поле «Длина ракеты/БЧ, мм»,
    а настоящие длины из карточки исчезли.
    """

    NUMERIC_KEY = __import__('re').compile(r'(мм|кг|калибр|длина|масса|высота|диаметр)', __import__('re').I)
    # настоящий дефект: значение ячейки — это ЦЕЛИКОМ заголовок блока книги, попавший не в ту
    # колонку («80-мм НАРС с кумулятивно-осколочной боевой частью С-8КО», «Осколочно-фугасная
    # авиабомба ОФАБ-250ШН»). Строки вроде «Масса ВВ кумулятивного заряда З-38» — законные.
    DESCRIPTION = __import__('re').compile(
        r'^(\d+-?\s?мм\s+НАРС|Осколочно-фугасная авиабомба|Фугасная авиабомба|'
        r'Зажигательная авиабомба|Осветительная авиабомба)', __import__('re').I)

    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(CATALOG.read_text(encoding='utf-8'))

    def test_a_unit_field_does_not_hold_a_description(self):
        failures = []
        for card in self.data['cards']:
            for block in paragraphs(card['body']):
                if not block.startswith('|'):
                    continue
                for row in [line for line in block.split('\n') if line.startswith('|')][2:]:
                    cells = [cell.strip() for cell in row.strip('|').split('|')]
                    if len(cells) < 2:
                        continue
                    key, value = cells[0], cells[1]
                    if self.NUMERIC_KEY.search(key) and self.DESCRIPTION.search(value):
                        failures.append((card['id'], key, value[:40]))
        self.assertEqual([], failures[:10],
                         '%d строк, где в поле с единицами лежит описание изделия'
                         % len(failures))


class ValueSanityTests(unittest.TestCase):
    """Ячейка значения должна что-то сообщать и подходить к своему параметру.

    Три дефекта из партии 392, которые ловятся здесь:
    * значение дословно повторяет название параметра («Осветительный состав | Осветительный
      состав»);
    * в поле года стоит единица массы/длины («Принята на вооружение | 1,962 кг» — это 1962 г.);
    * значение равно названию соседнего параметра (сдвиг колонок, как в РБК-500У).
    """

    YEAR_KEY = __import__('re').compile(r'^(год|принят|дата|годы)', __import__('re').I)
    MEASURE = __import__('re').compile(r'\d+[.,]?\d*\s*(кг|г(?!\.)|мм|см|км|м/с|м)')
    PARAM_NAME = __import__('re').compile(r'^[А-ЯA-Z][а-яa-z]+(?: [а-яa-z]+)*, (?:кг|мм)$')

    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(CATALOG.read_text(encoding='utf-8'))

    def rows(self):
        for card in self.data['cards']:
            for block in paragraphs(card['body']):
                if not block.startswith('|'):
                    continue
                for row in [line for line in block.split('\n') if line.startswith('|')][2:]:
                    cells = [cell.strip() for cell in row.strip('|').split('|')]
                    if len(cells) >= 2:
                        yield card['id'], cells[0], cells[1]

    def test_value_is_not_the_parameter_repeated(self):
        failures = [(cid, key) for cid, key, value in self.rows()
                    if key and value.lower() == key.lower()]
        self.assertEqual([], failures[:10],
                         '%d строк, где значение повторяет параметр' % len(failures))

    def test_year_field_holds_a_year(self):
        failures = [(cid, key, value) for cid, key, value in self.rows()
                    if self.YEAR_KEY.search(key) and self.MEASURE.search(value)
                    and not value.lower().startswith(('с ', 'с.'))]
        self.assertEqual([], failures[:10],
                         '%d строк, где в поле года стоит масса или длина' % len(failures))

    def test_value_is_not_a_neighbouring_parameter_name(self):
        failures = [(cid, key, value) for cid, key, value in self.rows()
                    if self.PARAM_NAME.match(value)]
        self.assertEqual([], failures[:10],
                         '%d строк, где значение — имя соседнего параметра' % len(failures))


class CatalogArchiveFlagTests(unittest.TestCase):
    """В каталоге не должно быть карточек с archived != 0.

    Это правило не наше: его проверяет валидатор импорта в приложении
    (`ContentUpdater.validate`: `require(card.rowId > 0 && !card.archived)`). Партия 390
    заархивировала две карточки-дубликата, и выпуск с таким каталогом не доехал бы до устройств:
    импорт упал бы на проверке. Исчезнувшие карточки приложение обрабатывает само — при импорте
    помечает старые и удаляет те, которых нет в избранном или истории чтения.
    """

    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(CATALOG.read_text(encoding='utf-8'))

    def test_no_archived_cards_in_the_catalog(self):
        failures = [card['id'] for card in self.data['cards'] if card.get('archived')]
        self.assertEqual([], failures[:10],
                         '%d карточек с archived != 0 в каталоге' % len(failures))
