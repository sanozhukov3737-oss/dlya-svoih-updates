# Партия 460: сверка 55 кандидатов с открытыми справочниками

Пункт 2 остатка работ. Проверены CAT-UXO, JMU CISR Munitions Reference Guide, HALO Land Mines
Identification Guide (2005), High-Risk Munitions Identification Guide (2025), ICBL-CMC Landmine
Monitor и страницы производителей.

## Закрыты (candidate → source_only / source-listed) — 3 карточки

- `ordnance-v27-ym-4-iran` — страница CAT-UXO «Ym 4 landmine» существует; в карточке также
  отчёт по ст. 7 Афганистана и экспортный каталог MINDEX (страница сейчас отдаёт 404, запись
  остаётся как прежний источник);
- `ordnance-v27-km14-respublika-koreya` — страница Koryo Pyrotechnics жива
  (연습비금속대인지뢰 KM14 — учебная неметаллическая противопехотная мина KM14);
- `ordnance-v27-km16-respublika-koreya` — страница Koryo Pyrotechnics жива (연습대인지뢰 KM16)
  и фото учебной KM16 морской пехоты Кореи (KMEP 24.2, август 2024, MarForPac).

## Остались кандидатами — 52

- 37 `atlas-unidentified-*` — образцы атласа ZMops-V, обозначения для подтверждения нет;
- 5 `generic-designation`: вьетнамские 100/150/200-мм ПТ мины, Model 1948 AP, MIN grenade-shaped —
  строки CISR есть и процитированы, но национального индекса нет;
- 4 `designation-conflict`: PMB-1/2/3 (FM 3-34.2 перечисляет PMB-1..3, FM 20-32 — PMA-1..3;
  в HALO 2005 PMB нет), ALCM-82/ALCM-83 (в CISR заголовок ALCM-82 с описанием ALCM-83);
- 2 `disputed-origin`: Z-001M, ПМН-Э — Landmine Monitor (Армения, 21.11.2025) по-прежнему
  называет происхождение неустановленным;
- 1 `candidate-review`: МОН-500 — только упоминание в таблице B-5 FM 3-34.2 рядом с МОН-100/200;
- 3 `source-confirmed-candidate`: УДМ-3, ПРМ-2М, КРАБ-М — только строка в отраслевом перечне
  «Оборонпром».

Скрипт: `tools/apply_candidates_audit_460.py`.
