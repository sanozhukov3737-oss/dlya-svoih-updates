#!/usr/bin/env python3
"""Merge two genuine duplicate cards and cross-link two designation collisions (catalog 390).

Found by grouping cards whose titles normalise to the same string within one category. Of the 20
such groups, most are honest variants (M23 is a mine, a fuze and a rifle grenade; M19 is a mine and
an artillery shell). Two were real duplicates and two needed a visible cross-reference.

## 1. APP M-57 — my own mistake in batch 376

`ordnance-v30-app-m57-kndr` («APP M57 (КНДР)») already existed and already carried the correct
attribution, including the sentence that the Cuban M57 is a separate record. In batch 376 I renamed
`ordnance-v27-m57-app-m57-kuba` to «APP M-57 (КНДР)» and rewrote it around the North Korean
identification — without checking that the correct card already existed. The catalogue ended up with
two cards for one mine, and both visible.

Fixed the other way round: the surviving card is `ordnance-v30-app-m57-kndr`, because it has the
photograph and an id that does not claim Cuba. It absorbs from the duplicate:

* the section «Обозначение M57 и две атрибуции» — the analysis of the two attributions, which the
  surviving card did not have in that form;
* the HALO figures (250 г NEQ, низкое металлосодержание, нажимной) as their own table, kept apart
  from the card's own 200 г TNT row because the two sources disagree;
* the two sources added in batch 376 (HALO, ICBL-CMC Monitor по КНДР).

The duplicate `ordnance-v27-m57-app-m57-kuba` is archived: `archived: 1` hides it in the app, the id
stays in the database so nothing that referred to it breaks.

## 2. TS-50 — one Italian mine, two cards from two books

`eng-ts-50` (photo, ten sources, deployment prose) and `nato-mines-2024-it-ts50` (full table from the
2024 NATO handbook: 203 г total, 52 г ВВ, 90 мм, 48,5 мм, 7—12,5 кгс, mechanised scatter) describe
the same Italian mine. The survivor is `eng-ts-50`; the NATO table moves into it as its own section
«По методическому пособию НАТО (2024)» together with the source record, and the second card is
archived.

The two books disagree (this card's own row says 50 г ВВ and 9 × 4,5 см), so the numbers are not
merged into one row — each keeps its own table, as everywhere else in the catalogue.

## 3. Two collisions that must stay separate, now visible

* `grenade-f1-soviet` (боевая Ф-1) and `pdf198-7-37d5d65e751a` (historical execution with УЗРГ-42,
  its own 215 г and 121 × 68 × 29 мм) — different objects under one name, both kept.
* `mine-audit-v25-yu-pmr-3` (museum pattern with ribs) and `pdf198-school4-pmr3-new-yu` («новая
  модель» with a smooth body, the source's own wording) — the book itself distinguishes them.

Each of these four cards gains a short section «## Смежные записи» naming the sibling card and saying
why they are not merged, so a reader who finds one can find the other.
"""
import argparse
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, PARA, write_short_report

VERSION = 390
SQLITE_PIN = (3, 45, 1)

APP_SURVIVOR = 'ordnance-v30-app-m57-kndr'
APP_ARCHIVED = 'ordnance-v27-m57-app-m57-kuba'
TS_SURVIVOR = 'eng-ts-50'
TS_ARCHIVED = 'nato-mines-2024-it-ts50'

ADJACENT = {
    'grenade-f1-soviet': ('pdf198-7-37d5d65e751a',
                          'Ф-1 (историческое исполнение с УЗРГ-42)',
                          'В каталоге есть отдельная карточка исторического исполнения Ф-1 с '
                          'взрывателем УЗРГ-42: у неё собственные 215 г массы и габариты '
                          '121 × 68 × 29 мм. Это другой описанный предмет под тем же названием, '
                          'поэтому записи не объединены: общая масса и размеры сведены бы не были.'),
    'pdf198-7-37d5d65e751a': ('grenade-f1-soviet', 'Ф-1 — советская ручная осколочная граната',
                              'Основная карточка семейства даёт параметры боевой Ф-1 из других '
                              'источников. Совпадение названия не делает эти наборы одним '
                              'паспортом: здесь описано конкретное историческое исполнение.'),
    'mine-audit-v25-yu-pmr-3': ('pdf198-school4-pmr3-new-yu', 'PMR-3 — «новая модель» по справочнику',
                                'По справочнику существует исполнение PMR-3 с гладким корпусом без '
                                'боковых рёбер — источник называет его «новой моделью». Здесь '
                                'описан музейный образец с рёбрами. Два разных предмета под одним '
                                'обозначением, поэтому записи не сведены.'),
    'pdf198-school4-pmr3-new-yu': ('mine-audit-v25-yu-pmr-3', 'PMR-3',
                                   'Музейный образец PMR-3 с кольцевыми рёбрами описан в другой '
                                   'карточке. Источник, по которому составлена эта запись, '
                                   'показывает иную конструкцию корпуса и сам называет её «новой '
                                   'моделью».'),
}

APP_ATTRIBUTION = (
    '## Обозначение M57 и две атрибуции',
    'Атрибуция пересмотрена по четырём независимым определителям: справочник HALO (страница 20, '
    '«APP M-57 … Origin: North Korea»), база CAT-UXO («the North-Korean APP M-57»), база METIS / '
    'Fenix Insight и страновой обзор ICBL-CMC Monitor по КНДР, где APP M-57 названа среди мин '
    'местного производства.',
    'Кубинская версия опирается на одну фразу Human Rights Watch 1997 года: в отчёте «Still '
    'Killing: Landmines in Southern Africa» среди мин, выявленных в Анголе, стоит строка «Cuba: '
    'M57». В том же обзоре Кубы 1999 года по данным Министерства обороны США перечислены мины, '
    'которые Куба производила, — PMFC-1, PMFH-1 и PMM-1, и M57 среди них нет. Поэтому кубинское '
    'упоминание сохранено как историческое и не подтверждённое.')

APP_HALO_TABLE = (
    '## По справочнику HALO',
    '| Параметр | Значение |\n| --- | --- |\n'
    '| Тип | противопехотная фугасная, нажимного действия |\n'
    '| Корпус | пластмассовый, ящичного типа |\n'
    '| Масса заряда ВВ (NEQ) | 250 г |\n'
    '| Металлосодержание | низкое |\n'
    '| Габариты, длина × ширина × высота | 20,5 × 7,2 × 4 см |\n'
    '| Страна производства по справочнику | КНДР |',
    'Значения — HALO, «Land Mines Identification Guide» (ред. Itamar Levy), страница 20; '
    'перенесены без пересчёта. Набор не объединён с таблицей выше: HALO даёт 250 г по тротиловому '
    'эквиваленту, тогда как основная таблица приводит 200 г тротила по другому источнику.')

TS_NATO = (
    '## По методическому пособию НАТО (2024)',
    '| Параметр | Значение |\n| --- | --- |\n'
    '| Тип мины | фугасная |\n'
    '| Масса общая | 203 г |\n'
    '| Масса взрывчатого вещества | 52 г |\n'
    '| Диаметр | 90 мм |\n'
    '| Высота | 48,5 мм |\n'
    '| Усилие срабатывания | 7—12,5 кгс |\n'
    '| Ход нажимной крышки до срабатывания взрывателя | 5 мм |\n'
    '| Способ установки | механизированно внаброс на поверхность грунта, в том числе с '
    'вертолётов; вручную — на поверхность или в грунт под маскировочный слой до 3 см |\n'
    '| Устойчивость | к ударам и воздействию взрывной волны |',
    'Значения — «Противотанковые, противопехотные мины стран НАТО» (2024), страница 145; '
    'перенесены без пересчёта. Набор не объединён с таблицами выше: пособие даёт 203 г общей массы '
    'и 52 г ВВ, тогда как другие источники этой карточки приводят 50 г ВВ и 9 × 4,5 см. Пособие '
    'отдельно оговаривает устойчивость мины к ударам и взрывной волне — отсюда допуск на установку '
    'внаброс с вертолёта.')


def raise_verified(card):
    """После переноса источников дата проверки не может остаться раньше их."""
    accessed = [source.get('accessedAt') for source in card.get('sources', [])
                if source.get('accessedAt')]
    if accessed and card.get('verifiedAt') and max(accessed) > card['verifiedAt']:
        card['verifiedAt'] = max(accessed)


def blocks_of(body):
    return [block.strip() for block in body.split(PARA) if block.strip()]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    cards = {card['id']: card for card in data['cards']}
    for cid in (APP_SURVIVOR, APP_ARCHIVED, TS_SURVIVOR, TS_ARCHIVED, *ADJACENT):
        if cid not in cards:
            raise RuntimeError('нет карточки: ' + cid)
    if cards[APP_ARCHIVED].get('archived') or cards[TS_ARCHIVED].get('archived'):
        raise RuntimeError('слияние уже выполнено')

    # --- 1. APP M-57
    app = cards[APP_SURVIVOR]
    dup = cards[APP_ARCHIVED]
    if '## По справочнику HALO' in app['body']:
        raise RuntimeError('APP: данные уже перенесены')
    app['body'] = app['body'].replace(PARA + '## При обнаружении', PARA, 1)
    extra = list(APP_ATTRIBUTION) + list(APP_HALO_TABLE) + ['## При обнаружении',
             'Не приближайтесь, не трогайте и не перемещайте предмет. Отойдите по уже пройденному '
             'пути, предупредите окружающих и сообщите местным экстренным службам.']
    app['body'] = app['body'].rstrip() + PARA + PARA.join(extra) + NL
    known = {source['id'] for source in app['sources']}
    moved = [source for source in dup['sources'] if source['id'] not in known]
    app['sources'].extend(moved)
    dup['archived'] = 1
    # source.id обязан быть уникальным глобально, поэтому записи не копируются в архивной карточке:
    # у неё остаётся один служебный след объединения
    dup['sources'] = [{'id': '%s-merged-into-%s' % (APP_ARCHIVED, APP_SURVIVOR),
                       'title': 'Запись объединена с карточкой %s' % APP_SURVIVOR,
                       'url': None, 'accessedAt': None}]
    dup['body'] = (PARA.join([
        '## Запись объединена',
        'Эта карточка дублировала другую запись о той же мине: APP M-57 (КНДР). Содержимое '
        'перенесено в карточку `%s`, которая остаётся основной; здесь сохранён только след '
        'объединения.' % APP_SURVIVOR]) + NL)
    raise_verified(app)
    print('APP M-57: объединено в %s, перенесено источников: %d' % (APP_SURVIVOR, len(moved)))

    # --- 2. TS-50
    ts = cards[TS_SURVIVOR]
    tsdup = cards[TS_ARCHIVED]
    if '## По методическому пособию НАТО (2024)' in ts['body']:
        raise RuntimeError('TS-50: данные уже перенесены')
    body = ts['body'].replace(PARA + '## При обнаружении', PARA, 1).rstrip()
    ts['body'] = body + PARA + PARA.join(list(TS_NATO) + [
        '## При обнаружении',
        'Внешний вид не подтверждает безопасность предмета. Остановитесь, не приближайтесь, '
        'не трогайте и не перемещайте его. Предупредите окружающих и сообщите местным экстренным '
        'службам. При подозрении на мину оставайтесь на месте до помощи специалистов.']) + NL
    known = {source['id'] for source in ts['sources']}
    moved = [source for source in tsdup['sources'] if source['id'] not in known]
    ts['sources'].extend(moved)
    tsdup['archived'] = 1
    tsdup['sources'] = [{'id': '%s-merged-into-%s' % (TS_ARCHIVED, TS_SURVIVOR),
                         'title': 'Запись объединена с карточкой %s' % TS_SURVIVOR,
                         'url': None, 'accessedAt': None}]
    tsdup['body'] = (PARA.join([
        '## Запись объединена',
        'Эта карточка дублировала другую запись о той же мине: TS-50. Содержимое перенесено в '
        'карточку `%s`, которая остаётся основной.' % TS_SURVIVOR]) + NL)
    raise_verified(ts)
    print('TS-50: объединено в %s, перенесено источников: %d' % (TS_SURVIVOR, len(moved)))

    # --- 3. перекрёстные ссылки
    for cid, (sibling_id, sibling_title, why) in ADJACENT.items():
        card = cards[cid]
        if '## Смежные записи' in card['body']:
            raise RuntimeError('%s: ссылка уже есть' % cid)
        blocks = blocks_of(card['body'])
        insert_at = next((index for index, block in enumerate(blocks)
                          if block in ('## При обнаружении', '## Примечания', '## Достоверность')),
                         len(blocks))
        blocks[insert_at:insert_at] = ['## Смежные записи',
                                       'Похожая запись: «%s» (`%s`). %s'
                                       % (sibling_title, sibling_id, why)]
        card['body'] = PARA.join(blocks) + NL
    print('перекрёстных ссылок добавлено: %d' % len(ADJACENT))

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'merged': 2, 'archived': 2, 'crossLinks': len(ADJACENT),
              'catalogVersion': VERSION, 'cards': len(data['cards']),
              'shortArticlesLeft': len(short)}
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
