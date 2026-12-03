#!/usr/bin/env python3
"""Rebuild the «cards without characteristics» list after catalogs 304—305.

catalog 303 shipped with 1067 cards that had no «Характеристики» section. Two batches then
filled nine of them from sources the cards already cited, so the list has to be recounted. This
script writes research/missing-specifications-322/ with the same columns and the same grouping
as the 303 package, plus a README that records what was closed and by which source.
"""
import csv
import io
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / 'content/catalog.json'
OUT = ROOT / 'research/missing-specifications-322'
BOM = 'utf-8-sig'
COLUMNS = ['cardId', 'section', 'category', 'title', 'bodyChars', 'contentStatus',
           'sourceGrade', 'sources', 'hasUrl', 'firstUrl']
CLOSED = {
    'ves-mine-jacobi': 'Военная энциклопедия: заряд 10—15 фунтов',
    'ves-mine-zinger': 'Военная энциклопедия: заряд 100 фунтов',
    'ves-mine-hertz': 'Военная энциклопедия: пироксилин около 2½ пудов',
    'ves-mine-otley': 'Военная энциклопедия: 72 английских фунта',
    'ves-mine-schreiber': 'Военная энциклопедия: взведение на 3 футах',
    'mine-audit-v26-su-prm': 'allmines.net: 980/42 кг, 3,848×0,534 м',
    'mine-audit-v26-su-mds-1-omul': 'allmines.net: 1980/300 кг, торпеда 53-65К',
    'mine-audit-v26-us-hammerhead-encapsulated-effector': 'ВМС США: тип, торпеда Mk 54',
    'mine-audit-v26-us-mk-68-clandestine-delivered-mine': 'ВМС США: тип, боевая часть Mk 67',
}


def has_specs(body):
    """Характеристики есть, если есть раздел либо готовая таблица «Параметр / Значение».

    Часть карточек (KNDS, «Арена-5» и др.) печатает таблицы прямо в тексте, по исполнениям,
    без отдельного раздела «## Характеристики». Раньше они попадали в список как «без
    характеристик», хотя цифры в них есть; теперь учитываются оба вида.
    """
    return '## Характеристики' in body or '| Параметр |' in body


def rows_from(cards):
    rows = []
    for card in cards:
        body = card['body']
        if has_specs(body):
            continue
        sources = card['sources']
        urls = [str(source.get('url')) for source in sources if source.get('url')]
        rows.append({
            'cardId': card['id'],
            'section': card['section'],
            'category': card['categoryId'],
            'title': card['title'],
            'bodyChars': str(len(body)),
            'contentStatus': card.get('contentStatus', ''),
            'sourceGrade': card.get('sourceGrade', ''),
            'sources': '; '.join(source['id'] for source in sources),
            'hasUrl': str(bool(urls)),
            'firstUrl': urls[0] if urls else '',
        })
    rows.sort(key=lambda row: (row['section'], row['category'], row['cardId']))
    return rows


def write_csv(path, rows):
    with path.open('w', encoding=BOM, newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def main():
    if hasattr(sys.stdout, 'buffer'):
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    data = json.loads(CATALOG.read_text(encoding='utf-8'))
    rows = rows_from(data['cards'])
    OUT.mkdir(parents=True, exist_ok=True)
    write_csv(OUT / 'missing.csv', rows)
    for part, count in Counter(row['category'] for row in rows).most_common():
        if count >= 10:
            write_csv(OUT / (part + '.csv'),
                      [row for row in rows if row['category'] == part])
    groups = Counter(row['category'] for row in rows)
    print('каталог', data['catalogVersion'], '| карточек всего', len(data['cards']))
    print('без характеристик', len(rows), '(было 1067)')
    print('групп', len(groups))
    print('закрыто в 304—305:', len(CLOSED))
    lines = ['# Карточки без раздела «Характеристики» — состояние после каталога 322', '',
             'Было 1067 (каталог 303). Закрыто 282 карточки в 304—322, осталось '
             + str(len(rows)) + '. Из этих 282 двадцать карточек группы `cannon-ammunition` '
             'получили таблицы в каталоге 322, а остальные 262 закрыты в 304—321. Ещё 25 карточек '
             'в этот счёт не входят: они никогда не были без цифр — у них таблица напечатана '
             'прямо в тексте по исполнениям, без заголовка раздела, и раньше аудит их считал '
             'ошибочно.', '',
             '## Что закрыто в 304—305 и по какому источнику', '']
    for card_id, note in CLOSED.items():
        lines.append('- `' + card_id + '` — ' + note)
    lines += ['', '## Остаток по группам', '',
              '| Категория | Карточек | С источником-ссылкой |',
              '| --- | --- | --- |']
    for part, count in groups.most_common():
        with_url = sum(1 for row in rows if row['category'] == part and row['hasUrl'] == 'True')
        lines.append('| `' + part + '` | ' + str(count) + ' | ' + str(with_url) + ' |')
    lines += ['', 'Ещё 31 карточка закрыта в каталоге 306 по «Классификатору боеприпасов»,',
              '«Информационно-справочному материалу 2025» и «Гранатомётам РФ»; отчёт о разборе —',
              'в `research/classifier-306/review.md`.', '',
              'Ещё 34 карточки группы `grenades` закрыты в каталоге 307: 33 по страницам',
              '«Сборки Евгения Кравченко», одна по листу «ВОГ-25П для школы». Числа переписаны',
              'с указанных в карточках страниц. Восемь карточек-прототипов остались без',
              'характеристик: на их листах только чертёж и нумерация деталей, цифр нет.', '',
              'Ещё одна карточка — полевая переделка ВОГ-25М — закрыта в каталоге 309 по',
              'открытой публикации GICHD (3-е издание, стр. 58): масса и габариты там помечены',
              'как неизвестные, поэтому в таблице только категория, ВВ, взрыватель и страна.', '',
              'Две карточки `grenades` — РГД-5Е и РГО-Ф1-Д — опираются только на каталог ДЕМЗ;',
              'этого файла нет ни в репозитории, ни у владельца проекта, поэтому обе остаются',
              'без раздела «Характеристики»: переносить на них данные базовых РГД-5 и Ф-1',
              'нельзя, это другие исполнения.', '',
              'Группа `artillery-fuzes` (55 карточек) закрыта почти вся: 21 карточка в',
              'каталоге 320 по «Классификатору боеприпасов» и ещё 32 в каталоге 321 по листам',
              '«Сборки Евгения Кравченко». Осталось две: 9Э272 опирается на GICHD, чей файл не',
              'разобран, и карточка «No.69», у которой лист 161 источника на самом деле',
              'описывает немецкий Z69 — переименование карточки требует решения владельца.', '',
              'Группа `cannon-ammunition` (23 карточки) закрыта в каталоге 322: 20 карточек',
              'получили таблицы — 15 по листам «Сборки Евгения Кравченко», 5 по страницам',
              '«Классификатора боеприпасов». Три карточки KNDS не трогались: у них таблицы по',
              'исполнениям уже напечатаны в тексте, поэтому их больше не считает и этот',
              'пересчёт — признак характеристик теперь не только заголовок раздела, но и',
              'готовая таблица «Параметр / Значение». Всего таких карточек в каталоге 25, и',
              'остаток уменьшился на них без каких-либо правок в их тексте.', '']
    lines += ['Числа взяты из самого каталога; ни одна карточка не получила',
              'характеристик, которых нет в её источниках.', '',
              '## Почему БПЛА так не закрыть', '',
              'У 240 карточек группы `uav-identification` источник — «Справочник по БПЛА',
              'Украины май 2026.pdf», и у каждого аппарата там есть свой блок «ТТХ:».',
              'Автоматическую выемку проверил и отказался: заголовки справочника в большинстве',
              'случаев совпадают с названиями карточек, но блоки идут вплотную, и любая',
              'ошибка привязки даёт чужие цифры (в проверке карточке MiniShark достались',
              '500 км/ч и 6000 м от соседнего самолёта). Разбирать нужно по блоку, глазами:',
              'около 20 аппаратов за проход. Это работа, а не отказ от неё.', '']
    (OUT / 'README.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
