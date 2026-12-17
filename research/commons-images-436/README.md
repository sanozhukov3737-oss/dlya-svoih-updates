# Партия 436: 13 иллюстраций из Wikimedia Commons для воздушных боеприпасов

В каталоге было 155 карточек без изображений. Первой взята группа `air-munitions` (46 карточек):
для 13 из них в Википедии (en) есть статья с изображением на Commons под открытой лицензией —
public domain (фото правительства США) или CC BY-SA 4.0. Новых карточек нет, счётчик
`PackagedDatabaseTest.kt` не менялся (2926), изображений стало **2955** вместо 2942.

## Что добавлено

| Карточка | Изделие | Файл Commons | Лицензия |
| --- | --- | --- | --- |
| `zvo-2005-11-gbu-12` | GBU-12 Paveway II | GBU-12s_loading_on_F-14.jpg | Public domain (US Navy) |
| `zvo-2005-11-gbu-15` | GBU-15 | GBU-15_profile_view_picture.jpg | Public domain (USAF) |
| `zvo-2005-11-gbu-16` | GBU-16 Paveway II | US_Navy_030320-N-6817C-025_…GBU-16…jpg | Public domain (US Navy) |
| `zvo-2005-11-gbu-24` | GBU-24 Paveway III | Image-GBU-24_Missile_testmontage-gi_BLU-109_bomb.jpg | Public domain |
| `zvo-2020-12-agm-86-calcm` | AGM-86C/D CALCM | AGM-86_ALCM.JPEG | Public domain (R.L. House, USAF) |
| `zvo-2020-12-agm-158-jassm` | AGM-158 JASSM | Agm-158_JASSM.jpg | Public domain (USAF) |
| `zvo-2020-12-agm-158c-lrasm` | AGM-158C LRASM | A_LRASM_at_NAS_Patuxent_River_2015_Aug._12,_2015.jpg | Public domain (US Navy) |
| `zvo5-2020-gbu-57` | GBU-57A/B MOP | USAF_MOP_test_release_crop.jpg | Public domain (DoD) |
| `zvo-2020-12-gbu-53-stormbreaker` | GBU-53/B StormBreaker | Stormbreaker_mockup_at_Dubai_Air_Show_2019.jpg | CC BY-SA 4.0, Mztourist |
| `zvo-2020-12-agm-179-jagm` | AGM-179 JAGM | AGM-179_JAGM.png | Public domain (US Army) |
| `zvo-2020-12-agm-176-griffin` | AGM-176 Griffin | AGM-176_Griffin_launch.jpg | Public domain |
| `zvo-2020-12-spear` | SPEAR 3 | SPEAR3Deployed.jpg | CC BY-SA 4.0, Bumper12 |
| `zvo5-2020-blu-109` | BLU-109/B | BLU-109_aboard_F-15E.jpg | Public domain (Avriette) |

Метод — как в партиях v201—v206: файл берётся с Commons (Special:FilePath, ширина 1600), затем
уменьшается до 1600 px по длинной стороне и сохраняется в `images/` и `thumbs/` как webp; автор и
лицензия записаны в подпись и добавлены отдельным источником `source-photo-v436-…` с URL страницы
Commons. Исходное изображение просмотрено: на каждом снимке — изделие, соответствующее карточке.

## Что не вошло и почему

- **8 ФАБ 50М2…50М9** (советские авиабомбы 1930—1940-х) — на Commons нет изображений этих марок.
- **BLU-110/B, BLU-111/B, BLU-113/B, BLU-116/B, BLU-122/B, BLU-137/B, BLU-118/B** — в английских
  статьях отдельных изображений в карточке `pageimages` нет; у некоторых статей нет вовсе.
- **GBU-10, GBU-27, GBU-28** — у статей нет главного изображения в `pageimages`; отдельно файлы
  искались через API, но он отдал лимит (HTTP 429), а подбирать без подтверждения лицензии не
  стали.
- **AGM-88G AARGM-ER** — статья перенаправляет на AGM-88 HARM; фото HARM это другое изделие,
  поэтому пропущено.
- **JSM, ASMP-A, BLU-118** — у статей нет картинки (`pageimages` пуст).
- **NEB**, **MPR-500**, **BPU** и прочие карточки ЗВО-выборок — изображений в Википедии нет.

Остальные группы без изображений (патроны 17, ПП-мины 15, взрыватели 15, атлас 21 и прочие)
оставлены на следующие партии; для атласа и неидентифицированных образцов иллюстраций в Commons
не существует.

## Состояние

Каталог 436, карточек 2926, изображений 2955. Тесты: 131 Python (17 skipped), OK; база
пересобрана через `build_database_wsl.sh`.
