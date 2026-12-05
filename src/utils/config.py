"""Загрузка конфигурации appsettings.json / appsettings.local.json"""

from pathlib import Path
import json5

# Имена полей JSON
PAGE_LOAD_TIMEOUT: str = 'page_load_timeout'
ELEMENT_LOAD_TIMEOUT: str = 'element_load_timeout'
RETRY_COUNT: str = 'retry_count'
RETRY_PERIOD: str = 'retry_period'
SHOW_WINDOW: str = 'show_window'
LOG_IN_CONSOLE: str = 'log_in_console'
LINES_LIMIT: str = 'lines_limit'
ONLY_LINE_ID: str = 'only_line_id'
ONLY_GAME_ID: str = 'only_game_id'
EUROPE_START_TIME: str = 'europe'
AMERICA_START_TIME: str = 'america'
ASIA_START_TIME: str = 'asia'
RESULTS_START_TIME: str = 'results'
DAY_OFFSET: str = 'day_offset'
SCHEDULER_RETRY_COUNT: str = 'count'
SCHEDULER_RETRY_PERIOD: str = 'period'

class Config:
    """
    Конфиг из папки config/appsettings.json считывается всегда,
    appsettings.local.json только существующие значения и если существует
    """
    __page_load_timeout: int
    __element_load_timeout: int
    __retry_count: int
    __retry_period: int
    __show_window: bool
    __log_in_console: bool
    __lines_limit: int
    __only_line_id: str
    __only_game_id: str
    __europe_start_time: str
    __america_start_time: str
    __asia_start_time: str
    __results_start_time: str
    __day_offset: int
    __scheduler_retry_count: int
    __scheduler_retry_period: int

    @property
    def page_load_timeout(self) -> float:
        """Таймаут загрузки страницы, сек"""
        return self.__page_load_timeout

    @property
    def element_load_timeout(self) -> float:
        """Таймаут ожидания элемента, сек"""
        return self.__element_load_timeout

    @property
    def show_window(self) -> bool:
        """Показывать окно прогресса при запуске региона"""
        return self.__show_window

    @property
    def log_in_console(self) -> bool:
        """Логи в консоль (иначе в файл)"""
        return self.__log_in_console

    @property
    def lines_limit(self) -> int:
        """Лимит линий, 0 - без лимита"""
        return self.__lines_limit

    @property
    def only_line_id(self) -> str:
        """Id единственной линии для парсинга"""
        return self.__only_line_id

    @property
    def only_game_id(self) -> str:
        """Id единственной игры для парсинга"""
        return self.__only_game_id

    @property
    def europe_start_time(self) -> str:
        """Время запуска Европы"""
        return self.__europe_start_time

    @property
    def america_start_time(self) -> str:
        """Время запуска Америки"""
        return self.__america_start_time

    @property
    def asia_start_time(self) -> str:
        """Время запуска Азии"""
        return self.__asia_start_time

    @property
    def results_start_time(self) -> str:
        """Время запуска сбора результатов"""
        return self.__results_start_time

    @property
    def retry_count(self) -> int:
        """Количество повторов загрузки страницы"""
        return self.__retry_count

    @property
    def retry_period(self) -> int:
        """Период между повторами загрузки страницы, сек"""
        return self.__retry_period

    @property
    def day_offset(self) -> int:
        """Смещение дня для имени файла Excel, часы"""
        return self.__day_offset
    @property
    def scheduler_retry_count(self) -> int:
        """Количество повторов региона при ошибке"""
        return self.__scheduler_retry_count

    @property
    def scheduler_retry_period(self) -> int:
        """Период между повторами региона, сек"""
        return self.__scheduler_retry_period

    def __init__(self):
        with open('config/appsettings.json', encoding='utf-8') as file:
            json_string = file.read()
            file.close()
            data = json5.loads(json_string)
            g: dict[str, str] = data['general']
            d: dict[str, str] = data['debug']
            s: dict[str, str] = data['scheduler']
            s_r: dict[str, str] = s['retry']

            # General
            self.__page_load_timeout = int(g[PAGE_LOAD_TIMEOUT])
            self.__element_load_timeout = int(g[ELEMENT_LOAD_TIMEOUT])
            self.__retry_count = int(g[RETRY_COUNT])
            self.__retry_period = int(g[RETRY_PERIOD])
            self.__show_window = bool(g.get(SHOW_WINDOW, True))

            # Debug
            self.__log_in_console = bool(d[LOG_IN_CONSOLE])
            self.__lines_limit = int(d[LINES_LIMIT])
            self.__only_line_id = d[ONLY_LINE_ID]
            self.__only_game_id = d[ONLY_GAME_ID]

            # Scheduler
            self.__asia_start_time = s[ASIA_START_TIME]
            self.__europe_start_time = s[EUROPE_START_TIME]
            self.__america_start_time = s[AMERICA_START_TIME]
            self.__results_start_time = s[RESULTS_START_TIME]
            self.__day_offset = int(s[DAY_OFFSET])
            self.__scheduler_retry_count = int(s_r[SCHEDULER_RETRY_COUNT])
            self.__scheduler_retry_period = int(s_r[SCHEDULER_RETRY_PERIOD])

            # Локальный JSON. Заполняем только существующие поля
            file_local_path = Path('config/appsettings.local.json')
            if not file_local_path.exists(): return # Игнор, если файла нет
            with open(file_local_path, encoding='utf-8') as file_local:
                json_local_string = file_local.read()
                file_local.close()
                data_local = json5.loads(json_local_string)
                if 'general' in data_local:
                    gl: dict[str, str] = data_local['general']
                    if PAGE_LOAD_TIMEOUT in gl: self.__page_load_timeout = int(gl[PAGE_LOAD_TIMEOUT])
                    if ELEMENT_LOAD_TIMEOUT in gl: self.__element_load_timeout = int(gl[ELEMENT_LOAD_TIMEOUT])
                    if RETRY_COUNT in gl: self.__retry_count = int(gl[RETRY_COUNT])
                    if RETRY_PERIOD in gl: self.__retry_period = int(gl[RETRY_PERIOD])
                    if SHOW_WINDOW in gl: self.__show_window = bool(gl[SHOW_WINDOW])
                if 'debug' in data_local:
                    dl: dict[str, str] = data_local['debug']
                    if LOG_IN_CONSOLE in dl: self.__log_in_console = bool(dl[LOG_IN_CONSOLE])
                    if LINES_LIMIT in dl: self.__lines_limit = int(dl[LINES_LIMIT])
                    if ONLY_LINE_ID in dl: self.__only_line_id = dl[ONLY_LINE_ID]
                    if ONLY_GAME_ID in dl: self.__only_game_id = dl[ONLY_GAME_ID]
                if 'scheduler' in data_local:
                    sl: dict[str, str] = data_local['scheduler']
                    if ASIA_START_TIME in sl: self.__asia_start_time = sl[ASIA_START_TIME]
                    if EUROPE_START_TIME in sl: self.__europe_start_time = sl[EUROPE_START_TIME]
                    if AMERICA_START_TIME in sl: self.__america_start_time = sl[AMERICA_START_TIME]
                    if RESULTS_START_TIME in sl: self.__results_start_time = sl[RESULTS_START_TIME]
                    if DAY_OFFSET in sl: self.__day_offset = int(sl[DAY_OFFSET])
                    if 'retry' in sl:
                        sl_r: dict[str, str] = sl['retry']
                        if SCHEDULER_RETRY_COUNT in sl_r:
                            self.__scheduler_retry_count = int(sl_r[SCHEDULER_RETRY_COUNT])
                        if SCHEDULER_RETRY_PERIOD in sl_r:
                            self.__scheduler_retry_period = int(sl_r[SCHEDULER_RETRY_PERIOD])
