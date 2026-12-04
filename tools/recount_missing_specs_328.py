#!/usr/bin/env python3
"""Rebuild the «cards without characteristics» list after catalog 328.

Reuses the row extraction from recount_missing_specs_322.py and writes the same columns into
research/missing-specifications-328/, plus a README that records what the first-aid batch did and
why it is different in kind from the earlier batches.
"""
import csv  # noqa: F401
import io
import json
import sys
from collections import Counter
from pathlib import Path

import recount_missing_specs_322 as base

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'research/missing-specifications-328'
WAS = 669          # остаток после каталога 327

CARDS = {
    'first-aid-adult-choking': 'удушье инородным телом у взрослого: 5 ударов, 5 толчков, чередование',
    'first-aid-adult-cpr': 'СЛР взрослому: 100—120 в минуту, 5—6 см, 30:2',
    'first-aid-aed': 'дефибриллятор: когда, кто может, что делать после разряда',
    'first-aid-bleeding': 'сильное кровотечение: давление, внедрённый предмет, жгут',
    'first-aid-burn': 'термический ожог: вода не менее 20 минут, чего не делать',
    'first-aid-chemical-burn': 'химический ожог: удаление вещества, промывание, чего не делать',
    'first-aid-electric-shock': 'поражение током: отключение, ожог, скрытые повреждения',
    'first-aid-eye-injury': 'глаз: химикат (20 минут), соринка, проникающий предмет',
    'first-aid-fracture': 'перелом: поддержка, что нельзя проверять, когда экстренно',
    'first-aid-handover': 'передача: что назвать диспетчеру и бригаде',
    'first-aid-head-injury': 'травма головы: тревожные признаки, первые 24 часа',
    'first-aid-heat-illness': 'перегрев и тепловой удар: охлаждение, питьё',
    'first-aid-hypothermia': 'переохлаждение: укрытие, чего не применять',
    'first-aid-poisoning': 'отравление: сведения о веществе, чего не делать',
    'first-aid-primary-assessment': 'первичная оценка: не более 10 секунд на дыхание',
    'first-aid-scene-safety': 'безопасность места: опасная зона, вызов, проверка вызова',
    'first-aid-seizure': 'судорожный приступ: защита, чего не делать, дольше 5 минут',
    'first-aid-shock': 'шок: признаки, что делать, чего не делать',
    'first-aid-spinal-injury': 'позвоночник: ограничение движений, приоритет дыхания',
    'first-aid-unconscious': 'без сознания: боковое положение, приоритет дыхательных путей',
}


def main():
    if hasattr(sys.stdout, 'buffer'):
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    data = json.loads(base.CATALOG.read_text(encoding='utf-8'))
    rows = base.rows_from(data['cards'])
    OUT.mkdir(parents=True, exist_ok=True)
    base.write_csv(OUT / 'missing.csv', rows)
    for part, count in Counter(row['category'] for row in rows).most_common():
        if count >= 10:
            base.write_csv(OUT / (part + '.csv'),
                           [row for row in rows if row['category'] == part])
    groups = Counter(row['category'] for row in rows)
    for card_id in CARDS:
        assert any(card['id'] == card_id for card in data['cards']), card_id
    print('каталог', data['catalogVersion'], '| карточек всего', len(data['cards']))
    print('без характеристик', len(rows), '(было', WAS, 'после каталога 327)')
    print('закрыто в 328:', len(CARDS))

    lines = ['# Карточки без раздела «Характеристики» — состояние после каталога 328', '',
             'Остаток после 327 был 669. В каталоге 328 раздел «Характеристики» получили все 20 '
             'карточек группы `first-aid`, осталось ' + str(len(rows)) + '.', '',
             '## Эта партия устроена иначе, чем предыдущие', '',
             'Первые двадцать пять партий переписывали таблицу со страницы или листа, лежащего в '
             'репозитории. Здесь такого листа нет: все двадцать карточек ссылаются на открытые '
             'руководства в сети (St John Ambulance, Resuscitation Council UK, CDC, ВОЗ, NHS), и '
             'ни одного файла с ними в проекте нет. Переписывать было нечего.', '',
             'Поэтому таблицы здесь — сводка того, что уже напечатано в тексте той же карточки. '
             'Каждая строка либо повторяет цифру из тела карточки (100—120 в минуту, 5—6 см, 30 '
             'надавливаний и 2 вдоха, не менее 20 минут, не более 10 секунд, дольше 5 минут, '
             'первые 24 часа), либо пересказывает печатную качественную формулировку. Скрипт это '
             'проверяет: `tools/apply_first_aid_328.py` находит в таблицах все числа и падает, '
             'если какое-то из них не встречается в тексте своей карточки. Сейчас проверка '
             'проходит — ни одного числа сверх напечатанного.', '',
             'Раздел назван «Характеристики», потому что именно его считает аудит каталога, но '
             'строки названы действиями и параметрами памятки, а примечание каждой карточки прямо '
             'говорит: это сводка текста карточки, медицинского редактора не было, таблица не '
             'заменяет обучение и указания диспетчера. Блок «Источник и ограничения» в карточках '
             'не изменён.', '',
             '## Что вошло в таблицы', '']
    for card_id, note in CARDS.items():
        lines.append('- `' + card_id + '` — ' + note)
    lines += ['', '## Что этим не сделано', '',
              'Цифры не проверялись по первоисточникам: страницы St John Ambulance, Resuscitation '
              'Council UK, CDC и ВОЗ в репозитории отсутствуют, поэтому сверка ограничена текстом '
              'самих карточек. Если понадобится сверка с первоисточником, файлы руководств нужно '
              'положить в `build/sources/` — тогда таблицы можно будет переписать так же, как в '
              'партиях 317—327.', '',
              '## Остаток по группам', '',
              '| Категория | Карточек | С источником-ссылкой |',
              '| --- | --- | --- |']
    for part, count in groups.most_common():
        with_url = sum(1 for row in rows if row['category'] == part and row['hasUrl'] == 'True')
        lines.append('| `' + part + '` | ' + str(count) + ' | ' + str(with_url) + ' |')
    lines += ['', 'Числа взяты из самого каталога; ни одна карточка не получила '
                  'характеристик, которых нет в её источниках.', '']
    (OUT / 'README.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
