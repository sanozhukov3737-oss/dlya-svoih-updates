# Карточки без раздела «Характеристики» — состояние после каталога 330

Остаток после 329 был 622. В каталоге 330 таблицы получили 16 карточек группы `uav-identification`, осталось 606. В самой группе осталось без таблиц 131.

## Что закрыто в 330 и по какому источнику

Все шестнадцать карточек ссылаются на «Классификатор БПЛА ВСУ.pdf», который лежит в репозитории. Листы набраны как изображения без текстового слоя, поэтому таблицы прочитаны по картинке, каждый блок отдельно, при 430 dpi.

- `pdf198-school5-fury` — PDF-стр. 2 — FURY
- `pdf198-school5-ghost-hunter` — PDF-стр. 3 — Ghost Hunter
- `pdf198-school5-shukach` — PDF-стр. 3 — Шукач
- `pdf198-school5-shulika-k1` — PDF-стр. 3 — Shulika-K1
- `pdf198-school5-sirko-2` — PDF-стр. 4 — Sirko 2
- `pdf198-school5-skif-uav` — PDF-стр. 4 — Скиф
- `pdf198-school5-wiman-2` — PDF-стр. 4 — Wiman 2
- `pdf198-school5-bsh-20` — PDF-стр. 5 — БШ 20
- `pdf198-school5-pryvid-c1` — PDF-стр. 6 — Привид С1
- `pdf198-school5-puma-le` — PDF-стр. 7 — Puma LE
- `pdf198-school5-skynetua` — PDF-стр. 8 — SkynetUA
- `pdf198-school5-ua-beta` — PDF-стр. 8 — UA-BETA
- `pdf198-school5-leleka-100-eft` — PDF-стр. 9 — Leleka-100 (EFT)
- `pdf198-school5-fdg33` — PDF-стр. 12 — FDG33
- `pdf198-school5-leleka-100-vtol` — PDF-стр. 12 — Leleka-100 (VTOL)
- `pdf198-school5-poseidon-h6` — PDF-стр. 12 — Poseidon H6

## Почему пришлось читать дважды

Первый проход по целым листам дал ошибки двух видов, и обе придётся помнить, если эту подборку будут проверять заново.

**Строки попадали не в ту карточку.** Листы двухколоночные, по четыре блока на колонку, и при чтении целого листа значения правой колонки легко приписываются соседнему изделию. В первом проходе Ghost Hunter получил строки Gray Widow.

**Мелкие числа терялись.** При чтении целого листа FURY вышел с радиусом 45 км и изготовителем, которого на листе нет; Sirko 2 — с размахом 0,92 м и длиной фюзеляжа 0,6 м; Скиф — с размахом 1,3 м и «SILVER AVIATION»; БШ 20 — с потолком 2050 м; Poseidon H6 — с 4 часами автономности вместо 4—8. После перечитывания каждого блока крупным планом в таблицы попали печатные значения: FURY — 40 км и «UAVTEK», Sirko 2 — 0,93 м и 0,4 м, Скиф — 1,5 м и «CULVER AVIATION», БШ 20 — 2200 м, Poseidon H6 — 4—8 часов.

## Где лист печатает меньше строк, чем у соседей

- Shulika-K1 и Привид С1 — без строки «Производитель»; таблица заканчивается типом двигателя;

- БШ 20 — без максимальной скорости, только крейсерская; Привид С1 — без взлётной массы;

- Wiman 2 — вместо изготовителя напечатано «частное пр-во»;

- Poseidon H6 — единственный лист подборки с типом двигателя «гибрид»;

- SkynetUA — крейсерская скорость напечатана выше максимальной, порядок листа сохранён в таблице.

Ни одна строка не добавлена «по смыслу»: если параметра на листе нет, его нет и в таблице.

## Остаток по группам

| Категория | Карточек | С источником-ссылкой |
| --- | --- | --- |
| `uav-drop-munitions` | 150 | 18 |
| `uav-identification` | 131 | 3 |
| `target-sensors-boards` | 93 | 6 |
| `uav-warheads` | 43 | 2 |
| `mines-antipersonnel` | 18 | 11 |
| `mine-fuzes` | 14 | 7 |
| `mines-antitank` | 13 | 6 |
| `air-munitions` | 11 | 0 |
| `ied` | 11 | 1 |
| `grenades` | 10 | 2 |
| `mines-special` | 10 | 6 |
| `mortars` | 10 | 7 |
| `mines-antivehicle` | 9 | 3 |
| `mines-naval` | 9 | 9 |
| `charges` | 8 | 1 |
| `fuzes` | 8 | 7 |
| `small-arms-ammunition` | 8 | 4 |
| `grenade-fuzes` | 6 | 2 |
| `rocket-motors` | 5 | 0 |
| `vehicle-components` | 5 | 0 |
| `weapon-components` | 5 | 0 |
| `audit-candidates` | 3 | 3 |
| `engineering-reference` | 3 | 1 |
| `uav-release-systems` | 3 | 3 |
| `artillery` | 2 | 2 |
| `artillery-fuzes` | 2 | 1 |
| `ignition-tubes` | 2 | 0 |
| `reference` | 2 | 2 |
| `rockets-recoilless` | 2 | 1 |
| `atgm-reference` | 2 | 2 |
| `launchers-reference` | 2 | 0 |
| `detonators-caps` | 1 | 0 |
| `engineering` | 1 | 1 |
| `ignition-electric` | 1 | 1 |
| `mines-antibottom` | 1 | 1 |
| `mines-antiland` | 1 | 1 |
| `submunitions` | 1 | 0 |

Числа взяты из самого каталога; ни одна карточка не получила характеристик, которых нет в её источниках.

