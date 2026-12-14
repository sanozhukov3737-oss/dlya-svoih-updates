# Контракт с валидатором обновления в тестах

Ошибка из партии 393 (архивные карточки) показала: тесты проверяют содержимое каталога, но не все
правила, которые проверяет приложение при импорте пакета. Теперь каждое требование
`ContentUpdater.validate` закреплено и на стороне Python.

## Что теперь проверяется

Новый файл `tools/test_updater_contract.py` — восемь тестов, каждый со ссылкой на строку из
`ContentUpdater.kt`, откуда взято правило:

| Проверка | Требование приложения |
| --- | --- |
| размеры таблиц | `cards 1..50_000`, `countries 1..256`, `categories 1..512`, `images ≤ 20_000`, `sources ≤ 100_000`, `card_countries ≤ 200_000` |
| страны | `safeId`, `name ≤ 120`, в каталоге обязательно есть `ru` |
| категории | `safeId`, `section` из допустимых, `title ≤ 200` |
| поля карточки | `safeId`, `rowId > 0`, **`!archived`**, `section`, `title ≤ 200`, `summary ≤ 600`, `body ≤ 100_000`, `tags ≤ 2000`, допустимый `contentStatus`, `modelStatus ≤ 40`, `sourceGrade` из A/B/legacy, даты ≤ 40 |
| изображения | `safeId`, `caption ≤ 600`, `position 0..11`, путь из `images/` и `thumbs/`, не более 12 на карточку |
| источники | `safeId`, `title ≤ 500`, `url ≤ 2048` и начинается с `https://`, `accessedAt ≤ 40` |
| раздел и категория | `section` карточки совпадает с разделом её категории |
| собранная база | `archived != 0` нет, таблицы `favorites` и `reading` пусты, `metadata ≤ 16`, `foreign_key_check` чист |

Длины считаются в UTF-16 code units — ровно как Kotlin `String.length`. Правило про `https://`
и лимиты взяты из приложения дословно, чтобы при изменении на стороне Kotlin было с чем сравнить.

## Что дополнительно ужесточено

В `tools/build_catalog.py` проверка флага `archived` теперь запрещает любое значение, кроме 0 —
раньше она разрешала «0 или 1» и пропустила архивные карточки в сборку. Комментарий в коде объясняет
причину со ссылкой на `require(card.rowId > 0 && !card.archived)`.

## Состояние

| | Было | Стало |
| --- | --- | --- |
| Правил валидатора, закреплённых в Python-тестах | часть | **все** |
| Правило `archived` в `build_catalog.validate` | разрешало 0 и 1 | **запрещает 1** |
| Тестов | 120 | **128** |

## Проверки

* `python -m unittest discover -s tools -p "test_*.py"` — 128 тестов, 17 skipped, OK.
* База пересобрана через `bash tools/build_database_wsl.sh`: SQLite 3.37.2, 2926 карточек,
  58 стран, 2942 изображения, 27 090 944 байт.

Изменённые файлы: `tools/test_updater_contract.py`, `tools/build_catalog.py`,
`research/updater-contract-393/README.md`, `SHA256SUMS.txt`.
