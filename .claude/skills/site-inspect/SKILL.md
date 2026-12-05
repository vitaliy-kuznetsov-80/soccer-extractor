---
name: site-inspect
description: Инспекция живой вёрстки betcity.ru через Playwright MCP без запуска Python-скрапера — для проектирования новой фичи, уточнения селектора перед правкой кода или проверки гипотезы о структуре страницы. Используй, когда нужно посмотреть DOM "как есть сейчас" (не после падения с ошибкой — для этого смотри skill `fix-parser`), например перед OpenSpec-предложением, или когда пользователь просит "посмотри на сайте", "проверь вёрстку", "как это выглядит на странице игры".
---

# Инспекция сайта (site-inspect)

Лёгкая, доступная только для чтения разведка `https://betcity.ru/` через Playwright MCP-инструменты
(`browser_navigate`, `browser_evaluate`, `browser_snapshot`, `browser_click`), в обход Selenium-стека
проекта. Не запускает `run_europe.py`/`run_asia.py`/`run_america.py` и ничего не пишет в `results/`/`logs/`.
Отличие от `fix-parser`: тот разбирает падение реального прогона (лог, скриншот, `only_game_id`); этот —
смотрит, что сайт отдаёт прямо сейчас, когда повода для падения ещё нет (новая фича, гипотеза, уточнение).

## 1. Открыть список линий

```
browser_navigate -> https://betcity.ru/ru/line/soccer?ts=24
```

Сразу после загрузки — баннер cookie и окно уведомлений (как в `Page._close_dialogs`). Если мешают или
нужен доступ к интерактивным элементам под ними:

```js
() => {
  const cookieBtn = Array.from(document.querySelectorAll('button'))
    .find(b => b.textContent.trim() === 'Принять');
  if (cookieBtn) cookieBtn.click();
}
```

На голом списке линий (`.champs__champ`) ссылок на конкретные игры ещё нет — видны только ссылки вида
`/ru/line/soccer/<line_id>` (сама линия). Чтобы получить реальные игры (`line-event`, ссылки
`/ru/line/soccer/<line_id>/<game_id>`), нужно отметить чекбокс линии и нажать «Показать»:

```js
() => {
  const champs = Array.from(document.querySelectorAll('.champs__champ'))
    .filter(c => c.querySelector('.champs__champ-name'));
  const target = champs.find(c => c.querySelector('.champs__champ-name').textContent.includes('Премьер-лига'));
  target.querySelector('.checkbox__mark').click();
  return target.querySelector('.champs__champ-name').textContent.trim();
}
```

```js
() => document.querySelector('.line__controls-button').click()
```

После клика URL меняется на `.../line/bets?ts=24` — подожди ~2 сек перед запросом `.line-event`
(рендер Angular асинхронный, как и в реальном парсере — см. `Page.wait`/`time.sleep` в `page.py`).

## 2. Часовой пояс (если важно время/дата)

Сайт по умолчанию открывается в случайном часовом поясе гостя (видел `GMT +7:00`), а не в «Москва»,
которую выставляет `Page._set_region_by_name`. Если инспектируешь что-то зависящее от времени/даты,
повтори тот же выбор:

```js
async () => {
  document.querySelector('.sub-header__icon-settings').click();
  await new Promise(r => setTimeout(r, 500));
  Array.from(document.querySelectorAll('.pa-list-item__content'))
    .find(i => i.textContent.toLowerCase().includes('часовой пояс')).click();
  await new Promise(r => setTimeout(r, 500));
  Array.from(document.querySelectorAll('.pa-list-item'))
    .find(i => i.textContent.toLowerCase().includes('москва')).click();
  await new Promise(r => setTimeout(r, 300));
  Array.from(document.querySelectorAll('.pa-settings__button'))
    .find(b => b.textContent.toLowerCase().includes('сохранить')).click();
}
```

## 3. Открыть страницу конкретной игры

```js
() => {
  const row = document.querySelector('.line-event');
  return row.querySelector('a').getAttribute('href'); // -> /ru/line/soccer/<line_id>/<game_id>?ts=24
}
```

```
browser_navigate -> https://betcity.ru<href из шага выше>
```

Страница игры показывает ровно один `.line-event` (уже в состоянии `line-event__dops-toggle_toggled`,
без клика), а рынки (`.dops`, `.dops-item`, …) рендерятся не внутри него, а как сосед —
`app-ext-dops-container-v2` под общим родителем `app-line-event-unit`; существующий
`GamesParser._parse_game()` уже это учитывает через `row.find_element(By.XPATH, '..')`.

## 4. Проверять гипотезы — не угадывать

Для любого предположения о структуре/тексте — проверяй фактическим `querySelector`/`textContent`/
`outerHTML`, а не By.CLASS_NAME из памяти:

```js
() => document.querySelectorAll('.line-event').length
```

```js
() => {
  const el = document.querySelector('.line-champ__date');
  return { exists: !!el, text: el && el.textContent.trim() };
}
```

Если элемент — лист/набор похожих узлов (например, поиск даты по regex в нескольких уровнях
родителей), проверь **все** совпадения на странице целиком, а не только первое — иначе легко словить
ложное срабатывание (на реальной проверке регэксп "число + месяц" без привязки к классу зацепил
случайную склейку текста внутри блока коэффициентов — "5  дек" — вместо реальной даты).

Таблица актуальных селекторов (по файлам/этапам) — в skill `fix-parser`, раздел 3; дополняй её, если
нашёл новый класс при инспекции.

## 5. После инспекции

- Браузер Playwright MCP — отдельная сессия, не Selenium-профиль проекта; ничего возвращать/закрывать
  не нужно, состояние (куки, часовой пояс) не пересекается с реальными прогонами `run_*.py`.
  Исключение — если в рамках этой же задачи менялся `config/appsettings.local.json` для реального
  Selenium-прогона (см. `fix-parser`, раздел 2) — его нужно вернуть в исходное состояние отдельно.
- Если нашёл новый/изменившийся селектор и чинишь из-за него парсер — дальше по шагам `fix-parser`
  (раздел 4: правь только сломанное, раздел 6: предложи запись в `../../../config/history.md`).
- Сайт иногда отвечает нестабильно на первый запрос (таймаут загрузки контейнера) — это не ошибка
  селектора, просто повтори навигацию.
