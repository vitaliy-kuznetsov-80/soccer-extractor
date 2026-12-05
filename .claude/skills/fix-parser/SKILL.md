---
name: fix-parser
description: Диагностика и починка парсера, когда betcity.ru поменял вёрстку или названия рынков. Используй, когда регион упал с TimeoutException / NoSuchElementException, в логе "Не удалось найти: ...", коэффициенты в Excel пустые или съехали, или пользователь пишет "сломался парсер", "сайт поменялся", "не парсится игра/линия".
---

# Починка парсера

Сайт: `https://betcity.ru/ru/` (`BASE_URL` в `src/utils/utils.py`), список линий: `line/soccer?ts=24` (`main.py`).
Почти всегда причина — изменился CSS-класс, текст заголовка таблицы или структура DOM. Цель — найти конкретный селектор и поправить его точечно, не переписывая парсер.

## 1. Собрать улики

- Лог: `logs/<дата>_<регион>.log` (если `log_in_console: false`). Ищи:
  - `- ОШИБКА -` и строки `File: ..., Line: ..., Func.Name: ...` — место падения;
  - `Не удалось найти: <класс/xpath>` / `Элемент не скрылся: ...` — из `Page.wait` / `Page.wait_disappear`;
  - `Таблица "<имя>" не найдена`, `Блок "..." в таблице "..." не найден` — из `ParserUtils.get_rows`, значит поменялось название рынка;
  - последнюю строку вида `N: дд.мм.гг чч:мм: <чемпионат>: <команды>: <line_id>/<game_id>` — id игры, на которой упало.
- Скриншот: `logs/*_error_screen.png` (снимается в `main.py` при исключении) — открой через Read.

## 2. Воспроизвести на одной игре

Создай/правь `config/appsettings.local.json` (он в `.gitignore`, перекрывает `appsettings.json`; примеры в `docs/appsettings.local_*.json`). Ключи в нижнем регистре:

```json
{
  "debug": {
    "log_in_console": true,
    "lines_limit": 0,
    "only_line_id": "<line_id>",
    "only_game_id": "<line_id>/<game_id>"
  }
}
```

- `only_game_id` сравнивается с полным id `line_id/game_id`.
- Если падает до игр (диалоги, часовой пояс, список линий) — оставь `only_*` пустыми и поставь `lines_limit: 1`.
- Если `appsettings.local.json` уже существовал — сначала прочитай его и сохрани исходное содержимое, чтобы вернуть в конце.

Запуск: `python run_europe.py` (или `run_america.py` / `run_asia.py` — тот регион, что упал; результаты — `python main_results.py`).

## 3. Сравнить селекторы с живым DOM

Открой страницу через Playwright MCP (`browser_navigate` на `https://betcity.ru/ru/line/soccer?ts=24`, далее `browser_snapshot`, `browser_evaluate`, `browser_take_screenshot`). Проверяй старый селектор, например:

```js
() => document.querySelectorAll('.line-event__dops-toggle').length
```

Если 0 — найди новый класс у того же визуального элемента. Учитывай, что Selenium работает с отключёнными картинками, `page_load_strategy = 'eager'` и выставленным часовым поясом «Москва».

Где какие селекторы:

| Этап | Файл | Селекторы |
|---|---|---|
| Диалоги куки/уведомлений | `src/page/page.py` `_close_dialogs` | `cookie-modal__button`, `push-confirm__button` |
| Часовой пояс | `src/page/page.py` `_set_region_by_name` | `sub-header__icon-settings`, `pa-settings__section`, `pa-list-item__content` (текст «часовой пояс»), `pa-selection-list`, `pa-list-item`, `pa-settings__button` (текст «сохранить») |
| Контейнер / готовность | `src/page/page.py`, `main.py` | `container`, `champs__sport` |
| Список линий, чекбоксы | `src/parcer/lines_parser.py` | `champs__sport`, `champs__champ`, `champs__champ-name`, `checkbox__mark`, `line__controls-button`, `line-event` |
| Игры в линии | `src/parcer/games_parser.py` | `line__champ`, `line-event`, `line-champ__header-link`, `line-champ__date`, `line-event__name`, `line-event__time-static`, `line-event__name-teams`, `line-event__dops-toggle`, `dops`, XPath `//span[starts-with(., 'Тотал')]` |
| Заголовок игры (1X2, тотал) | `src/parcer/Header/header_parser.py` | `line-event__main-bets` |
| Таблицы рынков | `src/parcer/parcer_utils.py` `get_rows` | `//span[text()='<имя таблицы>']`, `dops-item-row`, `dops-item-row__title`, `dops-item-row__section` |
| Конкретный рынок | `src/parcer/<Рынок>/*.py` | имя таблицы и ключи строк (`'Тотал'`, `'2.5Мен'` и т.п.) |
| Результаты | `../../../src/parcer/Results/results_parser.py` | `results-event__time`, `results-event__score`, XPath по `href` |

Текстовые сравнения хрупкие: `get_rows` склеивает колонки и делает замены (`'Не забьет' → 'Незабьет'` и др.). Если сайт поменял формулировку — правь замену или ключ в парсере рынка, а не общий код.

## 4. Исправить

- Меняй минимально: только сломанный селектор/текст. Сохраняй стиль файла (комментарии на русском, `self.__log.print(...)` для диагностики).
- Если один класс используется в нескольких местах (например `line-event` в `games_parser.py` и `lines_parser.py`) — поправь везде, найди через Grep.
- Не увеличивай таймауты как «фикс», если элемент реально не найден по селектору.

## 5. Проверить

1. Повторить запуск из шага 2: в консоли должны появиться коэффициенты по рынкам (`  - Тотал`, `     2.5Мен: ... | Бол: ...`) без `не найдена`.
2. Открыть свежий `.xls` в `results/` (через `xlrd`) и убедиться, что строка игры заполнена.
3. Снять фильтр `only_*`, поставить `lines_limit: 1` и прогнать регион целиком по одной линии.
4. Вернуть `config/appsettings.local.json` в исходное состояние (или удалить, если его не было).
5. `pylint` по изменённым файлам (CI гоняет `.github/workflows/pylint.yml`).

## 6. Зафиксировать

Предложи пользователю добавить пункт в `../../../config/history.md` в раздел `#### Фикс` следующей версии (см. skill `release`). Коммит — только по просьбе пользователя.
