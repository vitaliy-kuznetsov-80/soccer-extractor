---
name: release
description: Выпуск новой версии soccer-extractor — поднять номер в `version`, дописать `history.md`, собрать exe через `build.cmd` и получить `release_X.Y.Z.zip`. Используй, когда пользователь просит "сделать релиз", "выпустить версию", "поднять версию", "собрать exe/архив".
---

# Релиз

Версия хранится в файле `version` (одна строка, например `3.2.0`), история — в `../../../config/history.md`. Тегов в git нет.

## 1. Определить номер версии

1. Прочитай `version` и верх `../../../config/history.md`.
2. Посмотри изменения с прошлого релиза: `git log --oneline` до последнего коммита, менявшего `version` (`git log -1 --format=%h -- version`), и `git diff <тот_коммит>..HEAD --stat`.
3. Предложи номер (semver): только фиксы → patch (`3.2.0 → 3.2.1`), новые рынки/фичи → minor (`3.2.0 → 3.3.0`). Если пользователь не назвал номер — согласуй с ним.

## 2. Обновить файлы

- `version` — новый номер, без `v`, без лишних пустых строк.
- `../../../config/history.md` — новый блок **в начало файла**, в формате существующих записей:

```markdown
### vX.Y.Z
#### Фичи

* Описание фичи

#### Фикс

* Описание исправления
```

Пиши пункты по-русски, с точки зрения пользователя (что изменилось в работе/в Excel), а не пересказом коммитов. Пустой раздел не добавляй. Ссылки на issues — в формате `[Link](https://github.com/vitaliy-kuznetsov-80/soccer-extractor/issues/N)`, если номер известен.

Покажи пользователю итоговый текст записи до сборки.

## 3. Собрать

Перед сборкой:
- рабочее дерево должно содержать только изменения релиза (`git status`);
- `config/appsettings.json` не должен содержать отладочных значений: `log_in_console: false`, `lines_limit: 0`, `only_line_id: ''`, `only_game_id: ''` — именно он копируется в архив;
- PyInstaller стоит в `.venv` (иначе `install_pyinstaller.cmd`).

Запуск (cmd, из корня проекта; долго — запускай в фоне):

```
cmd /c build.cmd
```

Скрипт собирает `--onefile` exe для `run_america/asia/europe/results/scheduler/scheduler_test.py`, копирует `assets/`, `config/appsettings.json`, создаёт пустую `results/`, пакует `dist` в `release_<version>.zip`, затем удаляет `dist`, `build` и `*.spec`.

## 4. Проверить архив

- Существует `release_X.Y.Z.zip` с новым номером.
- Внутри (`tar -tf release_X.Y.Z.zip`): 6 exe, `assets/` (template.xls, whitelist-ы, ignore-soccer.txt), `config/appsettings.json`, `results/`.
- В корне не осталось `*.spec`, `build/`, `dist/` (в прошлом `.spec` случайно попадал в коммит).

## 5. Коммит

Только по просьбе пользователя. Коммитить `version` и `../../../config/history.md` (zip в `.gitignore`). Сообщение — номер версии, например `v3.2.1`. Не пушить без явного подтверждения.
