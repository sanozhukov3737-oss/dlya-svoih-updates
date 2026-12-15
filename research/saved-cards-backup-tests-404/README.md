# Партия 404 — восстановление резервной копии избранного на устройстве

## Что было

Текст формата копии (`SavedCardsCodec`) покрыт тестом на хосте с партии 401, а стороны хранилища
— `GuideRepository.exportSavedCards()` и `importSavedCards()` — не покрывались.

## Что добавлено: `SavedCardsBackupTest` (4 теста)

| Тест | Проверяет |
| --- | --- |
| `exportContainsFavouritesAndReadingOfThisInstall` | выгрузка содержит избранное и историю только этого устройства, подписывает карточки названиями (не id) |
| `restoreBringsFavouritesAndReportsCardsMissingFromTheCatalog` | восстановление добавляет найденные карточки, отсутствующие перечисляет по названию в списке пропущенных (`hasMissing`) |
| `restoreDoesNotOverwriteExistingReadingProgress` | существующий прогресс чтения не перезаписывается, новая карточка получает запись |
| `restoringTheSameExportTwiceDoesNotDuplicateFavourites` | повторное восстановление того же файла не дублирует избранное |

## Состояние

| | Было | Стало |
| --- | --- | --- |
| Инструментальных тестов | 75 | **79** |
| Тестов резервной копии (устройство) | 0 | **4** |
| Тестов кодека (хост) | 8 | 8 |
| Каталог | 403 | 404 (содержимое не менялось) |

## Проверки

* `python -m unittest discover -s tools -p "test_*.py"` — 131 тест, 17 skipped, OK.
* Релиз `app-0.3.160` (versionCode 165): конвейер на эмуляторе прошёл, `contentVersion 404`.
