"""Основная программа"""
from datetime import datetime
import sys
import traceback

from src import ExcelManager
from src.page.page import Page
from src.parcer.Results.results_parser import ResultParser
from src.utils import Config, get_url_date, get_yesterday
from src.utils import Logger

# Url результата
URL: str = 'results/soccer'

class Results:
    """Основной класс программы для сбора результатов матчей"""
    __conf: Config
    __log: Logger

    def __init__(self):
        # Конфиг
        self.__conf = Config()
        # Настройка логера
        self.__log = Logger(self.__conf, 'results')

    def run(self):
        """Сбор результатов матчей"""
        self.__log.print(f"Старт: Сбор результатов: {datetime.now()}", True)

        # Получение имени файла и проверка наличия вчерашнего дня
        excel_filename = ExcelManager.get_yesterday_filename()
        if not excel_filename:
            self.__log.print("Файл вчерашнего дня не найден", True)
            return

        start_time = datetime.now()

        def parse_results(_url: str) -> None:
            page = Page(_url, self.__conf, self.__log)
            page.init('results')

            rp = ResultParser(self.__log)
            rp.parse_results(page)
            rp.save()

            page.close()
            self.__log.print('Конц парсинга результатов за' + str(start_time) + '\n')

        try:
            url_yesterday = URL +'?date=' + get_url_date(get_yesterday()) # Url вчерашнего дня
            url_today = URL +'?date=' + get_url_date(datetime.now()) # Url сегодняшнего дня

            parse_results(url_yesterday) # Парсинг вчера
            #parse_results(url_today) # Парсинг сегодня

            end_time = datetime.now()
            self.__log.print('Конец: Сбор результатов', True)
            self.__log.print('Время работы: ' + str(end_time - start_time), True)
        except Exception: # pylint: disable=broad-except
            self.__print_error()
        finally:
            self.__log.close_file()

    def __print_error(self):
        self.__log.print('\nERROR')

        _, ex_value, ex_traceback = sys.exc_info()
        trace_back = traceback.extract_tb(ex_traceback)

        self.__log.print('Message: ' + str(ex_value))

        for trace in trace_back:
            self.__log.print(
                f'File: {trace.filename}, Line: {trace.lineno:d}, Func.Name: {trace.name}, Message: {trace.line}')
