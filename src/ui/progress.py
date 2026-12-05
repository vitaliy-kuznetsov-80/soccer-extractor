"""Прогресс работы скрипта"""

import time

# Этапы работы (индекс - номер этапа)
STAGES: list[str] = ['Загрузка страницы', 'Считывание линий', 'Считывание игр']
STAGE_PAGE: int = 0
STAGE_LINES: int = 1
STAGE_GAMES: int = 2


class Progress:
    """Прогресс без отображения. Используется по умолчанию (планировщик, запуск без окна)"""

    def start_stage(self, stage: int) -> None:
        """Начало этапа"""

    def finish_stage(self, stage: int, detail: str = '') -> None:
        """Конец этапа. `detail` - итог этапа (например, кол-во линий)"""

    def start_games(self, total: int) -> None:
        """Общее кол-во игр для считывания"""

    def game(self, index: int, title: str) -> None:
        """Начало считывания игры номер `index` (с 1)"""

    def restart(self, text: str) -> None:
        """Повторный запуск после ошибки. Этапы начинаются заново, `text` - пояснение"""

    def is_cancelled(self) -> bool:
        """Пользователь запросил остановку"""
        return False

    def wait(self, seconds: float) -> bool:
        """Пауза с прерыванием по остановке. Возвращает True, если остановлено"""
        time.sleep(seconds)
        return False
