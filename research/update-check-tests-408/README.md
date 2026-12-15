# Партия 408 — периодическая проверка обновлений под тестом

## Что было

`UpdateNotifications.check()` — сетевая проверка, которую запускает периодическая задача
`UpdateNotificationJob`. Она создавала `RemoteFiles()` прямо внутри и не имела ни одного теста.

## Изменение приложения

В `check` добавлен необязательный параметр: `check(context, files: RemoteFiles = RemoteFiles())`.
Поведение приложения не изменилось; тест может подставить подставной сетевой клиент.

## Что добавлено: `UpdateCheckTest` (5 тестов, пакет `data.update`)

| Тест | Проверяет |
| --- | --- |
| `aCompatibleHigherAppOfferIsCachedAndNotified` | подходящее предложение новой версии кешируется и отмечается как оповещённое |
| `anOfferSignedWithAnotherKeyIsNotCached` | предложение с чужой подписью не кешируется и не оповещается |
| `aFeedWithOnlyTheCatalogStillChecksTheCatalog` | лента без описания приложения читается без ошибок |
| `anUnreachableFeedIsAnErrorNotACrash` | недоступный сервер даёт ошибку наружу (её глотает задача и повторит позже) |
| `disabledNotificationsSkipTheNetworkEntirely` | при отключённых уведомлениях проверка выходит до обращения к сети |

## Состояние

| | Было | Стало |
| --- | --- | --- |
| Инструментальных тестов | 98 | **103** |
| Тестов периодической проверки обновлений | 0 | **5** |
| Каталог | 407 | 408 (содержимое не менялось) |

## Проверки

* `python -m unittest discover -s tools -p "test_*.py"` — 131 тест, 17 skipped, OK.
* Релиз `app-0.3.164` (versionCode 169): конвейер на эмуляторе прошёл, `contentVersion 408`.
