# Партии иллюстративных реконструкций — входные данные

Здесь лежат одобренные владельцем материалы партий, из которых
`tools/apply_reconstruction_batch2NN.py` собирает изображения карточек.
Всё внутри репозитория: раньше эти файлы держали в сторонней папке
`ROOT.parent/aosearch`, её больше нет, и такая схема не воспроизводилась.

## Состав папки партии

```
content/inputs/v271/
  items.json      # список одобренных карточек
  <stem>.png      # по одному изображению на запись, имя = поле stem
```

## `items.json`

```json
[
  {
    "cardId": "ref-v8-zw-zaps",
    "stem": "zaps_ploughshear",
    "title": "ZAPS / RAPS PloughShear",
    "ref": "ZAPS PloughShear AT-прицепной, фото стенда производителя",
    "license": "CC BY 4.0",
    "author": "Simon Chadwick",
    "sourceUrl": "https://example.org/photo"
  }
]
```

Обязательны все семь полей, `sourceUrl` — только `https://`. Скрипт дополнительно
требует, чтобы `title` совпадал с названием карточки в каталоге: так партия не
попадёт в чужую карточку.

## Правила, которые проверяет скрипт

- у карточки ещё нет собственных изображений — чужие снимки не заменяются;
- карточка существует, название совпадает;
- изображение открывается и читается Pillow;
- `cardId` не повторяется внутри партии.

## Что получается на выходе

Для каждой записи в `app/src/main/assets/` появляются
`images/reconstruction-v271-<stem>.webp` (до 1600 px, quality 90) и
`thumbs/reconstruction-v271-<stem>.webp` (до 256 px, quality 84). В карточке
обновляются `images`, `thumbnailPath`, добавляется `sources` с автором и
лицензией референса. Подпись явно говорит, что это иллюстративная реконструкция
внешнего вида, а не фотография и не чертёж.

Затем версия каталога поднимается до 271 и пересобирается база.
На Windows сборка базы пропускается (SQLite новее пина 3.45.1) — после скрипта
нужно выполнить `tools/build_database_wsl.sh`.

## Порядок работы

1. `python3 tools/apply_reconstruction_batch271.py --check` — проверка входных данных.
2. `python3 tools/apply_reconstruction_batch271.py` — применение.
3. `tools/build_database_wsl.sh` — пересборка базы, если она была пропущена.
4. `python3 -m unittest discover -s tools -p "test_*.py"`.
