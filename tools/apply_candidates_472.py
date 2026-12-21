#!/usr/bin/env python3
"""Candidates batch (catalog 472): the documented KB-KRAB mine, candidate cross-links, and real
source titles instead of audit notes.

Three parts.

## A. New card `kb-krab` — the documented relative the KPAБ-М candidate refers to

`ordnance-v27-krab-m-oboznachenie-ne-podtverzhdeno` says the index «КРАБ-М» is not confirmed and
that the similar name «КБ-КРАБ» belongs to a separately documented ship mine — but the catalogue
had no card for that mine (only `ref-v10-su-kb`, the base КБ). The ALLMINES.NET page
«Корабельная большая неконтактная якорная мина КБ-КРАБ» gives the full story and the TTX table,
and two images: the museum photo (Морской музей, Таллинн; архив ALLMINES.NET, фото DK, 2015) and
the labelled layout scheme of the mine. The card is created in `mines-anchored` (same as КБ),
source_only / source-listed, grade B.

## B. «Смежные записи» for the open candidates

The 15 non-atlas candidates say no data exists; now each points to the documented neighbour that
it must not be confused with (МОН-100/200, ПМА-1А/2/3, ПДМ-1М, УДМ/УДМ-2/УДМ-500, ПРМ, ПМН,
КБ-КРАБ) or to its own size-series siblings (Vietnam 100/150/200 mm). The КБ card gains a note
about КБ-КРАБ.

## C. Source titles that were internal audit notes

156 source records in 59 cards were titled «Повторная проверка модели и визуалов; фото не
подтверждено», «Русскоязычная перепроверка; точное фото не подтверждено» и т. п. The reader sees
those lines in the «Источники» block, so here they are replaced with the actual document names
(JMU CISR guide, FM 3-34.2, ALLMINES.NET, Landmine Monitor, оборон-пром chronology, …). After the
rename 40 records became exact duplicates (same URL and title in one card) — those duplicates are
dropped, as the structure test requires.
"""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

from PIL import Image

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, PARA, write_short_report

ROOT = Path(__file__).resolve().parents[1]
VERSION = 472
SQLITE_PIN = (3, 45, 1)
TODAY = '2026-12-21'
WORK = ROOT / 'build' / 'tmp472'

KB_KRAB_BODY = """## Описание

КБ-КРАБ — советская корабельная большая неконтактная якорная мина: мина КБ, вооружённая
двухканальным акустическим неконтактным взрывателем «Краб». Взрыватель принят на вооружение в
1944 году; на базе КБ-КРАБ построены более поздние мины ГМ (1956) и УГМ (1960).

Корпус сферический; в верхнем полушарии мог устанавливаться автономный прибор потопления АППУ.
На музейной фотографии — экспонат Морского музея в Таллинне (Эстония): красно-белый корпус на
тележке с якорем. На схеме показано устройство мины, включая штерт-вьюшку, воздушный ящик
якоря, заряд ВВ, батарейные и релейные блоки и гидрофон.

## История

В 1940 году профессор Военно-морской академии В. Н. Тюлин разработал схему двухканального
акустического неконтактного взрывателя. Схема была реализована во взрывателе «Краб», который в
1942 году разработал для якорной мины КБ ленинградский завод № 206 «Водтрансприбор» (в то
время эвакуированный в Омск) под руководством гидроакустика З. Н. Умикова; в разработке
участвовали специалисты ЦКБ-36 Н. В. Москаленко и НИМТИ Т. Г. Смолин. В 1942—1943 годах
взрыватель прошёл предварительные испытания на Каспийском море в районе Баку и был принят на
вооружение в 1944 году.

## Принцип действия

Взрыватель имеет два канала: дежурный (ненаправленный, работающий от акустического давления
корабля в звуковом диапазоне частот) и боевой (направленный, работающий от
высокочастотного акустического давления). Приёмник дежурного канала — гидрофон; боевой канал с
кристаллическим приёмником в основании упора срабатывает, когда корабль проходит через «пятно
опасности» — круг на поверхности воды, радиус которого примерно равен заданному углублению
мины. В схеме предусмотрена проверка длительности сигнала, а от одиночных и многократных
взрывов защищает вибратор ударной защиты.

## Характеристики

| Параметр | Значение |
| --- | --- |
| Годы разработки | 1942—1943 |
| Принята на вооружение | 1944 |
| Разработчик | Военно-морская академия; СКБ завода № 206 «Водтрансприбор» |
| Главные конструкторы | В. Н. Тюлин, З. Н. Умиков |
| Диаметр, мм | 880 |
| Длина, мм | 2162 |
| Ширина, мм | 927 |
| Высота, мм | 1190 |
| Масса в сборе, кг | 1110 (без якоря — около 500) |
| Масса заряда ВВ, кг | 234—243 |
| Взрывчатое вещество | тротил |
| Тип взрывателя | двухканальный акустический неконтактный взрыватель «Краб» |
| Носители | надводные корабли с минными путями |
| Высота сброса, м | 2,4 (4,6) |
| Скорость постановки, узл. | 24 (15) |
| Способ постановки | автоматический, с поверхности, штерто-грузовой |
| Тип минрепа | стальной трос: длина 260 м, диаметр 10,2 мм |
| Глубины места постановки, м | до 280 |
| Диапазон углублений, м | 9—24 (через 5 м); 24—30 (через 6 м) |
| Цели | надводные корабли и подводные лодки в надводном положении |
| Форма опасной зоны | конус |
| Размеры опасной зоны | диаметр до 60 м; высота менее 60 м |
| Минимальный минный интервал, м | 60 |

Значения — ALLMINES.NET, таблица характеристик на странице мины (литература страницы: «Морское
минное оружие: иллюстрированная энциклопедия», кн. 1, СПб., 2007); перенесены без пересчёта. В
скобках источник печатает второй вариант значения.

## Смежные записи

Базовая мина — КБ (`ref-v10-su-kb`); на линии КБ-КРАБ построены более поздние ГМ
(`mine-audit-v26-su-gm`, 1956) и УГМ (`mine-audit-v26-su-ugm`, 1960). Неподтверждённое
обозначение «КРАБ-М» (`ordnance-v27-krab-m-oboznachenie-ne-podtverzhdeno`) с этой миной не
отождествляется.

## При обнаружении

Внешний вид и название не подтверждают безопасность предмета. Не приближайтесь, не трогайте и
не перемещайте его. Отойдите по уже пройденному пути, предупредите окружающих и сообщите
местным экстренным службам.
"""

KB_KRAB_SOURCES = [
    {
        'id': 'kb-krab-allmines',
        'title': 'ALLMINES.NET — Корабельная большая неконтактная якорная мина КБ-КРАБ: история, '
                 'ТТХ, фото и схема',
        'url': 'https://allmines.net/catalog/russia/mines/crab/',
        'accessedAt': TODAY,
    },
    {
        'id': 'kb-krab-encyclopedia-2007',
        'title': '«Морское минное оружие: иллюстрированная энциклопедия». Кн. 1: Минное оружие '
                 'флота России (СПб., 2007) — литература, указанная на странице ALLMINES.NET',
        'url': None,
        'accessedAt': TODAY,
    },
]

KB_KRAB_IMAGES = [
    {
        'src': 'KB_KRAB_T800AMN.jpg',
        'id': 'photo-v472-kb-krab',
        'caption': 'КБ-КРАБ: наружный вид музейного экспоната — корпус на тележке с якорем. '
                   'Морской музей, Таллинн, Эстония. Архив ALLMINES.NET, фото DK, 2015. Источник: '
                   'ALLMINES.NET — Корабельная большая неконтактная якорная мина КБ-КРАБ.',
    },
    {
        'src': 'krab_gen800AMN_rus.jpg',
        'id': 'scheme-v472-kb-krab',
        'caption': 'КБ-КРАБ: схема устройства по публикации ALLMINES.NET (1 — штерт-вьюшка; '
                   '2 — воздушный ящик; 3 — заряд ВВ; 4 — ЗУ; 5 — батарейный блок; 6 — релейный '
                   'блок I; 7 — гидрофон; 8 — предохранительный прибор; 9 — приёмно-усилительный '
                   'блок; 10 — гальванометрическое реле; 11 — батарейный блок II; 12 — тележка; '
                   '13 — груз). Рисунок, не фотография.',
    },
]

CROSS = {
    'mine-audit-v25-su-mon-500':
        'Документированные модели этой линии — МОН-100 (`ref-v8-mon-100`) и МОН-200 '
        '(`ref-v8-mon-200`): их характеристики относятся к своим изделиям и не подтверждают '
        'существование серийной МОН-500.',
    'mine-audit-v25-yu-pmb-1':
        'Подтверждённая югославская линия того же поколения — ПМА-1А (`eng-pma-1a`), ПМА-2 '
        '(`eng-pma-2`) и ПМА-3 (`eng-pma-3`). Сходство букв и номера не делает PMB-1 обозначением '
        'ПМА-1: характеристики ПМА здесь не используются.',
    'mine-audit-v25-yu-pmb-2':
        'Подтверждённая югославская линия — ПМА-1А (`eng-pma-1a`), ПМА-2 (`eng-pma-2`) и ПМА-3 '
        '(`eng-pma-3`); их данные не переносятся на неподтверждённое обозначение PMB-2.',
    'mine-audit-v25-yu-pmb-3':
        'Подтверждённая югославская линия — ПМА-1А (`eng-pma-1a`), ПМА-2 (`eng-pma-2`) и ПМА-3 '
        '(`eng-pma-3`). Похожее имя ПМА-3 не доказывает тождества с PMB-3.',
    'ordnance-v27-alcm-82-alcm-83-kndr':
        'Документированный прототип — советская ПДМ-1М (`ref-v8-pdm-1m`): по описанию CISR '
        'северокорейская ALCM-83 — её усовершенствованная копия, где стальную балластную плиту '
        'заменили длинные стержни. Характеристики ПДМ-1М относятся к ней самой, а не к ALCM-82 '
        'или ALCM-83.',
    'ordnance-v27-100-mm-at-mine-vetnam':
        'Две другие мины размерного ряда — 150-мм (`ordnance-v27-150-mm-at-mine-vetnam`) и '
        '200-мм (`ordnance-v27-200-mm-at-mine-vetnam`). Общим у них остаётся только способ '
        'обозначения по диаметру корпуса.',
    'ordnance-v27-150-mm-at-mine-vetnam':
        'Соседние мины того же размерного ряда — 100-мм (`ordnance-v27-100-mm-at-mine-vetnam`) и '
        '200-мм (`ordnance-v27-200-mm-at-mine-vetnam`). Сходство записи не доказывает общей '
        'конструкции.',
    'ordnance-v27-200-mm-at-mine-vetnam':
        'Соседние мины того же размерного ряда — 100-мм (`ordnance-v27-100-mm-at-mine-vetnam`) и '
        '150-мм (`ordnance-v27-150-mm-at-mine-vetnam`). Размерное имя не раскрывает заводского '
        'индекса.',
    'ordnance-v27-model-1948-ap-mine-vetnam':
        'Другие вьетнамские записи каталога без заводского индекса — MIN grenade-shaped '
        '(`ordnance-v27-min-grenade-shaped-vetnam`) и противотанковые 100/150/200-мм мины '
        '(`ordnance-v27-100-mm-at-mine-vetnam`, `ordnance-v27-150-mm-at-mine-vetnam`, '
        '`ordnance-v27-200-mm-at-mine-vetnam`). Общее у них только описательное обозначение; '
        'характеристики друг друга они не подтверждают.',
    'ordnance-v27-min-grenade-shaped-vetnam':
        'Другая вьетнамская запись без заводского индекса — Model 1948 AP Mine '
        '(`ordnance-v27-model-1948-ap-mine-vetnam`); рядом в каталоге стоят и противотанковые '
        '100/150/200-мм мины (`ordnance-v27-100-mm-at-mine-vetnam` и следующие). Их данные к MIN '
        'не относятся.',
    'ordnance-v27-z-001m-armeniya':
        'Родственная линия — советская ПМН (`eng-pmn`): по открытому описанию CAT-UXO Z-001M '
        'является её копией, но изготовитель и страна происхождения не установлены. Возможное '
        'тождество с ПМН-Э (`ordnance-v27-pmn-e-armeniya`) не доказано.',
    'ordnance-v27-pmn-e-armeniya':
        'Линия семейства — советская ПМН (`eng-pmn`). Второе спорное армянское обозначение — '
        'Z-001M (`ordnance-v27-z-001m-armeniya`); тождество двух индексов не доказано.',
    'ordnance-v27-udm-3-oboznachenie-ne-podtverzhdeno':
        'Документированные модели с близкими индексами — УДМ / УДМ-Э (`mine-audit-v26-su-udm`), '
        'УДМ-2 (`mine-audit-v26-su-udm-2`) и УДМ-500 (`mine-audit-v26-su-udm-500`); их размеры и '
        'изображения к УДМ-3 не относятся.',
    'ordnance-v27-prm-2m-oboznachenie-ne-podtverzhdeno':
        'Документированная ПРМ (`mine-audit-v26-su-prm`) — отдельная модель: её характеристики не '
        'подтверждают существование исполнения с суффиксом 2М.',
    'ordnance-v27-krab-m-oboznachenie-ne-podtverzhdeno':
        'Документированная КБ-КРАБ (`kb-krab`) — корабельная большая неконтактная якорная мина '
        '1944 года с акустическим взрывателем «Краб». Совпадение слова «КРАБ» не связывает её с '
        'индексом КРАБ-М.',
    'ref-v10-su-kb':
        'Вариант с неконтактным взрывателем — КБ-КРАБ (`kb-krab`): та же мина КБ, вооружённая '
        'двухканальным акустическим взрывателем «Краб» (1944), с собственными размерами и массой.',
}

# Part C: настоящие названия документов вместо служебных пометок аудита
URL_TITLE = {
    'https://www.jmu.edu/cisr/research/munitions-guide.shtml':
        'JMU CISR — Munitions Reference Guide (университет Джеймса Мэдисона)',
    'https://oboron-prom.ru/page%2C54%2Cpredpriyatiya-351-400.html':
        'Оборонпром — хронология НИИ-400 / ЦНИИ «Гидроприбор» (перечень разработок)',
    'https://tksu.ru/upload/iblock/23b/vvmthi12mwg7as99z6d2ob81zq2t2p35/Inostrannye-miny.pdf':
        '«Иностранные мины» — учебный материал ТулГУ (PDF)',
    'https://www.bits.de/NRANEU/others/amd-us-archive/fm3-34.2%2802%29.pdf':
        'U.S. Army — FM 3-34.2 Combined-Arms Breaching Operations (2002), PDF',
    'https://coollib.in/b/570135-oleg-vitalevich-valetskiy-minnoe-oruzhie-voprosyi-minirovaniya-i-razminirovaniya/read':
        'О. В. Валецкий. «Минное оружие: вопросы минирования и разминирования» (Coollib)',
    'https://www.rulit.me/books/minnoe-oruzhie-voprosy-minirovaniya-i-razminirovaniya-read-703907-51.html':
        'О. В. Валецкий. «Минное оружие: вопросы минирования и разминирования» (Rulit.me)',
    'https://www.dvidshub.net/news/137325/engineers-make-choice':
        'DVIDS — «Engineers make the choice» (новость)',
    'https://army.armor.photos/engenear/razminir-ov.php':
        'Armor.Photos — «Гуманитарное разминирование в бывшей Югославии»',
    'https://allmines.net/catalog/russia/nii/wolfson/':
        'Allmines — НИИ «Вольфсон»: семейство ПМР-2',
    'https://nolandmines.com/explosive_hazards/minestype72ap.htm':
        'NoLandMines.com — Type 72A anti-personnel mine',
    'https://www.hrw.org/reports/pdfs/g/general/lmmon2k.pdf':
        'Human Rights Watch — Landmine Monitor Report 2000 (PDF)',
    'https://www.hrw.org/reports/1999/landmine/WEBAM2.html':
        'Human Rights Watch — Landmine Monitor Report 1999: Americas',
    'https://www.militaryperiscope.com/weapons/munitions/anti-tank-mines/':
        'Military Periscope — раздел «Anti-Tank Mines»',
    'https://the-monitor.org/country-profile/russian-federation/2023/mine-ban-policy':
        'Landmine Monitor — Россия: Mine Ban Policy (2023)',
    'https://www.globalsecurity.org/military/library/policy/army/fm/3-34-2/appb.htm':
        'GlobalSecurity.org — FM 3-34.2, Appendix B: Threat Mine Operations',
    'https://www.nuui.com/Sections/Military/Field_Manuals/FM3-34_2/appb.htm':
        'FM 3-34.2, Appendix B — копия на nuui.com',
    'https://missilery.info/missile/type84': 'Missilery.info — Type 84',
    'https://www.militaryperiscope.com/weapons/munitions/anti-personnel-mines/pmd-1-apers-yugoslavia/overview/':
        'Military Periscope — PMD-1 (Югославия)',
    'https://bulletpicker.com/landmine_-at_-model-1953_-1954.html':
        'Bulletpicker — TM 5-280: французские Model 1953 и Model 1954',
    'https://forum.allmines.net/viewtopic.php?f=31&p=2087':
        'Allmines Forum — тема о ПЛТ-4М, ПЛТ-5 и ПЛТ-6',
    'https://forums.airbase.ru/2022/02/t103497_76--konsultatsii-po-morskim-voprosam.html':
        'Форум Airbase — консультации по морским вопросам (февраль 2022)',
    'https://allmines.net/catalog/russia/mines/mds/': 'Allmines — каталог: МДС и СМДМ',
    'https://allmines.net/catalog/russia/mines/tum/': 'Allmines — каталог: ТУМ-500 и ТУМ-1000',
    'https://metis.fenixinsight.com/munition/mine/atm-44':
        'METIS (Fenix Insight) — ATM-44 (открытая часть)',
    'https://metis.fenixinsight.com/munition/mine/atm-46n':
        'METIS (Fenix Insight) — ATM-46N (открытая часть)',
    'https://www.fmv.se/aktuellt--press/aktuella-handelser/artilleriammunition-till-archer/':
        'FMV — «Artilleriammunition till Archer» (новость)',
    'https://www.baesystems.com/en/product/81mm-mortar-ammunition':
        'BAE Systems — 81mm Mortar Ammunition',
    'https://www.waru.edu/images/Documents/AMC%2019-48-75-5%20drawing%20index.pdf':
        'WARU — AMC 19-48-75-5 drawing index (PDF)',
    'https://www.waru.edu/sites/default/files/Migrated/CopDocuments/AMC%2019-48-75-5%20drawing%20index.pdf':
        'WARU — AMC 19-48-75-5 drawing index (PDF)',
    'https://defenseammunitioncenter.army.mil/usatces/capdraw/drawings/landmines.html':
        'U.S. Army DAC — Landmine drawings index',
    'https://metis.fenixinsight.com/munition/mine/app-m-57':
        'METIS (Fenix Insight) — APP M-57 (открытая часть)',
    'https://www.hrw.org/reports/1997/safrica/Sarmines-04.htm':
        'Human Rights Watch — Still Killing: Landmines in Southern Africa (1997), гл. 4',
    'https://www.hrw.org/reports/1999/landmine/WEBAFR1.html':
        'Human Rights Watch — Landmine Monitor Report 1999: Africa',
    'https://dprom.online/unsolution/novye-orientiry-zavoda-iskra/':
        'DPROM.online — «Новые ориентиры завода „Искра“»',
    'https://miningworld.kz/ru/press-centre/exhibitor-news/exhibitor-news-4/':
        'Mining and Metals Central Asia — новость экспонента',
    'https://m.opt-union.ru/i_store/item_1001618259/elektronnye-detonatory-edez.html':
        'Opt-Union — «Электронные детонаторы (ЭДЭЗ)», Новосибирский механический завод «Искра»',
    'https://www.hrw.org/reports/1997/gen1/General-03.htm':
        'Human Rights Watch — Still Killing (1997), гл. 3',
    'https://www.ng.ru/history/2013-03-22/14_mines.html':
        '«Независимая газета» — «Советские конструкторы минного оружия начисто переиграли '
        'германских» (22.03.2013)',
    'https://www.academia.edu/7464598/British_Landmines':
        'Academia.edu — «British Landmines»',
    'https://army.armor.photos/engenear/min-uk-2.php':
        'Armor.Photos — «Минное оружие» (страница справочника)',
    'https://www.newsru.com/russia/18sep2004/vzr.html':
        'NEWSru.com — «В центре Москвы обнаружен автомобиль со взрывчаткой» (18.09.2004)',
    'https://hrvatski-vojnik.hr/wp-content/uploads/2017/10/hv_008_91_95.pdf':
        'Hrvatski vojnik — журнал, PDF (выпуск 008)',
    'https://ru.wikipedia.org/wiki/%D0%96%D0%B5%D0%BB%D1%8F%D0%B2%D0%B0_(%D0%B0%D0%B2%D0%B8%D0%B0%D0%B1%D0%B0%D0%B7%D0%B0)':
        'Википедия — «Желява (авиабаза)»',
    'https://www.globalsecurity.org/military/systems/munitions/mk56-57.htm':
        'GlobalSecurity.org — Mk 56 и Mk 57 (морские мины)',
    'https://minemen.org/Troubleshooters/TS-No1-67.pdf':
        'Minemen.org — Troubleshooters TS No. 1-67 (PDF)',
    'https://www.runyweb.com/articles/usa-today/naval-mine-washes-ashore-on-south-florida-beach.html':
        'RunyWeb (USA Today) — «Naval mine washes ashore on South Florida beach»',
    'https://cat-uxo.com/explosive-hazards/landmines/m51-landmine': 'CAT-UXO — M51 landmine',
    'https://rep.bntu.by/bitstreams/68ad8f87-6011-478a-b0e5-3129ec5388f1/download':
        'БНТУ (репозиторий) — учебный материал по инженерным боеприпасам (PDF)',
    'https://studfile.net/preview/8967788/page:7/':
        'StudFile — учебный материал по минам, с. 7',
    'https://www.rusarmy.com/forum/threads/morskie-miny.7367/':
        'RusArmy.com, форум — тема «Морские мины»',
    'https://kpma.smtu.ru/alumni_list/': 'СПбГМТУ (kpma.smtu.ru) — список выпускников',
    'https://www.smtu.ru/ru/viewperson/3709/': 'СПбГМТУ — персональная страница выпускника',
    'https://www.gidropribor.ru/upload/iblock/1e4/SBORNIK-2020.pdf':
        'ЦНИИ «Гидроприбор» — сборник 2020 (PDF)',
    'https://submarine-at-war.ru/weapons/mine.html':
        'Submarine-at-war.ru — раздел «Минное оружие»',
    'https://soumarsov.eu/armes/Armes_details/mines.htm': 'Soumarsov.eu — описание морских мин',
    'https://forum.allmines.net/viewtopic.php?t=81': 'Allmines Forum — тема о мине МНП',
    'https://nvo.ng.ru/armament/2023-08-10/7_1247_sea.html':
        '«Независимое военное обозрение» — статья о морском оружии (10.08.2023)',
    'https://allmines.net/catalog/russia/mines/': 'Allmines — каталог мин России/СССР',
    'https://metis.fenixinsight.com/munition/mine/pmfc-1':
        'METIS (Fenix Insight) — PMFC-1 (открытая часть)',
    'https://metis.fenixinsight.com/munition/mine/pmm-1':
        'METIS (Fenix Insight) — PMM-1 (открытая часть)',
    'https://www.apminebanconvention.org/fileadmin/_APMBC-DOCUMENTS/Art7Reports/2009-Angola-Article7Report.pdf':
        'Anti-Personnel Mine Ban Convention — Article 7 Report: Angola (2009, PDF)',
    'https://the-monitor.org/online-reader/landmine-monitor-2025':
        'Landmine Monitor 2025 — онлайн-версия',
    'https://uk.wikipedia.org/wiki/M18%D0%901_Claymore':
        'Википедия (укр.) — «M18A1 Claymore»',
    'https://the-monitor.org/country-profile/pakistan/mine-ban-policy':
        'Landmine Monitor — Пакистан: Mine Ban Policy',
    'https://nirmt.com/storage/uploads/E-BOOK_BE-AUTOMOBILE/Desert%20Shield.%20Mine%20Recognition%20and%20Warfare%20Handbook.pdf':
        'Desert Shield: Mine Recognition and Warfare Handbook (PDF)',
    'https://www.janes.com/osint-insights/defence-news/land/joint-production-of-122-mm-ammunition':
        'Janes — «Joint production of 122-mm ammunition»',
    'https://archive.org/details/TM43-0001-28ArmyAmmunitionDataSheetsArtilleryAmmunitionGunsHowitzersMortarsRecoillessRiflesGrenadeLaunchersAndArtilleryFuzes1994':
        'Archive.org — TM 43-0001-28 (1994): Army Ammunition Data Sheets',
    'https://archive.org/details/milmanual-tm-43-0001-28-army-ammunition-data-sheets':
        'Archive.org — TM 43-0001-28: Army Ammunition Data Sheets',
}

JUNK_PREFIXES = ('Повторная проверка', 'Русскоязычная перепроверка')


def is_junk(title):
    return (title or '').startswith(JUNK_PREFIXES)


def blocks(body):
    return body.split(PARA)


def add_section(body, heading, text):
    if heading in body:
        raise RuntimeError('раздел уже есть: ' + heading)
    items = blocks(body)
    at = len(items)
    for i, block in enumerate(items):
        if block.startswith(('## Примечания', '## Достоверность', '## При обнаружении')):
            at = i
            break
    items[at:at] = [heading, text]
    return PARA.join(items).rstrip() + NL


def save_image(src, image_id):
    raster = Image.open(src)
    raster.load()
    if raster.mode != 'RGB':
        raster = raster.convert('RGB')
    if max(raster.size) > 1600:
        raster.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
    full_rel = f'images/{image_id}.webp'
    thumb_rel = f'thumbs/{image_id}.webp'
    raster.save(ASSETS / full_rel, 'WEBP', quality=88, method=6)
    miniature = raster.copy()
    miniature.thumbnail((256, 256), Image.Resampling.LANCZOS)
    miniature.save(ASSETS / thumb_rel, 'WEBP', quality=84, method=6)
    return raster.size, full_rel, thumb_rel


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    cards = {c['id']: c for c in data['cards']}

    if 'kb-krab' in cards:
        raise RuntimeError('карточка kb-krab уже есть')
    for item in KB_KRAB_IMAGES:
        if not (WORK / item['src']).is_file():
            raise RuntimeError('нет изображения: ' + item['src'])
    missing = [cid for cid in CROSS if cid not in cards]
    if missing:
        raise RuntimeError('нет карточек для перекрёстных ссылок: %s' % missing)
    for cid in CROSS:
        if '## Смежные записи' in cards[cid]['body']:
            raise RuntimeError('%s: раздел «Смежные записи» уже есть' % cid)

    junk = [(c['id'], s) for c in data['cards'] for s in c['sources'] if is_junk(s.get('title'))]
    unmapped = sorted({s.get('url') for _, s in junk} - set(URL_TITLE))
    if unmapped:
        raise RuntimeError('нет названия для URL: %s' % unmapped)

    print('A. новая карточка kb-krab: изображений %d, источников %d'
          % (len(KB_KRAB_IMAGES), len(KB_KRAB_SOURCES)))
    print('B. перекрёстных ссылок: %d' % len(CROSS))
    print('C. служебных названий источников к замене: %d' % len(junk))
    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0

    # A. новая карточка
    images = []
    for pos, item in enumerate(KB_KRAB_IMAGES):
        size, full_rel, thumb_rel = save_image(WORK / item['src'], item['id'])
        images.append({
            'id': item['id'],
            'localPath': full_rel,
            'caption': item['caption'],
            'width': size[0],
            'height': size[1],
            'position': pos,
            'thumbnailPath': thumb_rel,
        })
        print('   %s %dx%d' % (item['id'], size[0], size[1]))
    new_card = {
        'rowid': max(c['rowid'] for c in data['cards']) + 1,
        'id': 'kb-krab',
        'section': 'AMMUNITION',
        'categoryId': 'mines-anchored',
        'title': 'КБ-КРАБ — корабельная большая неконтактная якорная мина',
        'summary': ('КБ-КРАБ — советская корабельная большая неконтактная якорная мина: мина КБ с '
                    'двухканальным акустическим взрывателем «Краб» (1944). Корпус 880 × 2162 мм, '
                    'масса в сборе 1110 кг, заряд 234—243 кг тротила.'),
        'body': KB_KRAB_BODY,
        'thumbnailPath': images[0]['thumbnailPath'],
        'contentStatus': 'source_only',
        'reviewedAt': None,
        'archived': 0,
        'modelStatus': 'source-listed',
        'sourceGrade': 'B',
        'verifiedAt': TODAY,
        'tags': ['КБ-КРАБ', 'КБ', 'корабельная большая неконтактная якорная мина',
                 'неконтактный взрыватель «Краб»', 'акустический взрыватель', 'морская: якорная',
                 'СССР', 'справочная карточка'],
        'countries': ['su'],
        'images': images,
        'sources': [dict(s) for s in KB_KRAB_SOURCES],
        'searchProjection': 'reader',
    }
    data['cards'].append(new_card)
    cards['kb-krab'] = new_card

    # B. перекрёстные ссылки
    for cid, text in CROSS.items():
        cards[cid]['body'] = add_section(cards[cid]['body'], '## Смежные записи', text)
        cards[cid]['verifiedAt'] = TODAY

    # C. названия источников и удаление появившихся дублей
    renamed = 0
    dropped = 0
    for card in data['cards']:
        if card.get('section') == 'MEDICINE':
            # медицинские карточки охраняются тестом baseline: их источники не удаляем
            for source in card['sources']:
                if is_junk(source.get('title')):
                    source['title'] = URL_TITLE[source['url']]
                    renamed += 1
            continue
        seen = set()
        kept = []
        changed = False
        for source in card['sources']:
            title = (source.get('title') or '').strip()
            if is_junk(title):
                source['title'] = URL_TITLE[source['url']]
                renamed += 1
                changed = True
            key = (source.get('url'), source.get('title'))
            if source.get('url') and key in seen:
                dropped += 1
                changed = True
                continue
            seen.add(key)
            kept.append(source)
        if changed:
            card['sources'] = kept
            card['verifiedAt'] = TODAY

    print('   переименовано: %d, удалено дублей: %d' % (renamed, dropped))

    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'newCards': 1, 'crossLinks': len(CROSS), 'renamedSources': renamed,
              'droppedDuplicates': dropped, 'catalogVersion': VERSION,
              'cards': len(data['cards']),
              'images': sum(len(c['images']) for c in data['cards']),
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
