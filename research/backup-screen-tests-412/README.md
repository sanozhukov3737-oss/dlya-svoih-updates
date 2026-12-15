# Партия 412 — экран резервной копии (Compose) под тестом

## Что добавлено: `BackupScreenTest` (4 Compose-теста)

| Тест | Проверяет |
| --- | --- |
| `screenExplainsWhyABackupIsNeededAndOffersBothActions` | экран объясняет, зачем копия, и предлагает «Подготовить резервную копию» и «Выбрать файл резервной копии»; до подготовки кнопок сохранения нет |
| `afterPreparingTheCountsAndSaveActionsAppear` | после подготовки появляются «Готово: 1 избранных, 0 недавних.» и кнопки «Сохранить в файл» / «Поделиться» |
| `restoringShowsWhatWasRestoredAndWhatWasMissing` | восстановление показывает счётчики и список пропавших карточек |
| `anInvalidBackupFileShowsTheErrorMessage` | чужой файл показывает ошибку |

## Две ошибки в самом тесте, обе поймал CI

* с `@RunWith(AndroidJUnit4::class)` класс не инстанцируется — рабочие Compose-тесты проекта
  (`ComparisonSheetTest`, `SourcesCardTest`) объявлены без этой аннотации; убрал;
* `@Test fun …() = runBlocking { … }` возвращал не `Unit` (последнее выражение — assert), JUnit
  требует `void`; добавил явный `: Unit`.

## Состояние

| | Было | Стало |
| --- | --- | --- |
| Инструментальных тестов | 106 | **110** |
| Тестов экрана резервной копии | 0 | **4** |
| Каталог | 409 | 412 (содержимое не менялось) |

## Проверки

* `python -m unittest discover -s tools -p "test_*.py"` — 131 тест, 17 skipped, OK.
* Релиз `app-0.3.168` (versionCode 173): конвейер на эмуляторе прошёл, `contentVersion 412`.
