# Proposal

## Why

Файлы `version` и `history.md` теперь лежат в `config/` вместе с остальными настройками, и пользователю негде быстро посмотреть текущую версию и историю изменений без открытия файлов вручную. Нужно информационное окно "О программе" по образцу уже существующих окон (`src/ui/progress_window.py`, `src/ui/scheduler_window.py`), которое показывает название, версию и отрендеренную историю изменений.

## What Changes

- Новый скрипт `main_about.py` в корне проекта: окно "О программе" с названием "Soccer Extractor", текущей версией из `config/version` и содержимым `config/history.md`, отрендеренным из Markdown (не как сырой текст)
- Рендер Markdown — через библиотеки: `markdown` конвертирует `config/history.md` в HTML, `tkhtmlview` отображает получившийся HTML внутри tkinter-окна (включая кликабельные ссылки). Полная поддержка синтаксиса Markdown, а не только того, что сейчас есть в `history.md`
- `build.cmd` дополняется сборкой `main_about.py` в exe — по аналогии с уже собираемыми `run_america/asia/europe/results/scheduler/scheduler_test`

## Capabilities

### New Capabilities
- `about-window`: отображение информационного окна с названием программы, текущей версией и отрендеренной историей изменений

### Modified Capabilities
(нет — существующие капабилити `game-odds-capture`, `match-results-collection`, `line-filtering` не затрагиваются)

## Impact

- Новый файл `main_about.py` — точка входа, запускается напрямую (`python main_about.py`), без отдельного `run_*.py`-обёртки (в отличие от `main.py`/`main_results.py`, которым нужен выбор региона/конфиг — здесь показывать нечего выбирать)
- Новый модуль `src/ui/about_window.py` (или аналогичное имя) — само окно, по стилю (`tk.Tk`, `ttk`, заголовок `Soccer extractor — ...`, `resizable(False, False)`) соответствующее `progress_window.py`/`scheduler_window.py`
- `build.cmd` — добавить сборку `main_about.py` в список `--onefile` целей
- `requirements.txt` — две новые зависимости: `markdown` (конвертация MD → HTML) и `tkhtmlview` (отображение HTML в tkinter); учесть их при сборке PyInstaller-exe (см. design.md)
