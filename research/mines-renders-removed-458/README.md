# Партия 458: удаление восьми иллюстративных реконструкций мин

Решение владельца проекта: процедурные рендеры партий 454—457 выглядят неубедительно, убрать.

## Что убрано

Восемь изображений `reconstruction-v454-*` (карточки остались без изображения, как до партии 454):

| Карточка | Удалённое изображение |
| --- | --- |
| `mine-audit-v26-su-plt-4m` | `reconstruction-v454-plt-4m` |
| `mine-audit-v26-su-plt-5` | `reconstruction-v454-plt-5` |
| `mine-audit-v26-su-plt-6` | `reconstruction-v454-plt-6` |
| `ordnance-v27-krab-m-oboznachenie-ne-podtverzhdeno` | `reconstruction-v454-krab-m` |
| `ordnance-v27-udm-3-oboznachenie-ne-podtverzhdeno` | `reconstruction-v454-udm-3` |
| `mine-audit-v25-yu-pmb-1` | `reconstruction-v454-pmb-1` |
| `mine-audit-v25-yu-pmb-2` | `reconstruction-v454-pmb-2` |
| `mine-audit-v25-yu-pmb-3` | `reconstruction-v454-pmb-3` |

- файлы удалены из `app/src/main/assets/images` и `thumbs` (по 8);
- из карточек убраны записи источников `source-reconstruction-v454-*`;
- текст карточек не менялся.

## Что сохранено

- Фактическая правка карточки `eng-pma-1a` из партии 457: ошибочная таблица мины МРУД убрана,
  добавлены строки «Длина/Ширина/Толщина корпуса (ERDC) 144 / 64 / 35 мм», источник
  `eng-pma-1a-erdc-dimensions` и пояснение в примечаниях.
- Отчёты партий 454—457 и их скрипты (`tools/apply_mines_renders_454.py` … `_457.py`) остались
  в репозитории как история; сами изображения в каталог больше не входят.
- Таймаут `ImportContentTest` (30 с) из партии 457.

## Состояние

Каталог 458, карточек 2949, изображений 3125 (было 3133), без изображений 117 карточек.
Тесты 131 Python (17 skipped), OK; база пересобрана через `tools/build_database_wsl.sh`.
Скрипт: `tools/remove_mines_renders_458.py` (`--apply`). Релиз app-0.3.208 (каталог 458).
