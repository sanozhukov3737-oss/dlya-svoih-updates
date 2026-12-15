# Партия 409 — импорт скачанного каталога из файла

## Что добавлено: `ImportContentTest` (3 теста)

`GuideRepository.importContent { открыть поток }` — импорт пакета каталога, выбранного пользователем.

| Тест | Проверяет |
| --- | --- |
| `aValidPackIsImportedAndUpdatesTheCatalogVersion` | корректный пакет устанавливается, состояние Done(версия), версия каталога обновляется |
| `aPackWithAWrongChecksumEndsInAnErrorAndKeepsTheCatalog` | неверная контрольная сумма → Error, установленная версия не меняется |
| `aFileThatIsNotAPackEndsInAnError` | файл не пакет → Error, каталог не тронут |

## Состояние

| | Было | Стало |
| --- | --- | --- |
| Инструментальных тестов | 103 | **106** |
| Каталог | 408 | 409 (содержимое не менялось) |

## Проверки

* `python -m unittest discover -s tools -p "test_*.py"` — 131 тест, 17 skipped, OK.
* Релиз `app-0.3.165` (versionCode 170): конвейер на эмуляторе прошёл, `contentVersion 409`.
