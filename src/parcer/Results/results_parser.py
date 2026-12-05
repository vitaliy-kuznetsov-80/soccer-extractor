"""Парсинг результатов игр"""

from dataclasses import dataclass

from selenium.common import NoSuchElementException
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webelement import WebElement

from src.page.page import Page
from src.utils import (Logger,
                       RESULT_COMMENT,
                       RESULT_FIRST_TIME_COLUMN_INDEX,
                       RESULT_TOTAL_COLUMN_INDEX,
                       ExcelManager,
                       get_id
                       )

@dataclass
class _ResultDto:
    """Объект передачи данных для хранения информации о результатах матча
    Атрибуты:
        id (str): Уникальный идентификатор матча
        time (str): Время матча
        team_1 (str): Название первой команды
        team_2 (str): Название второй команды
        first_time (str): Счёт первого тайма
        total (str): Итоговый счёт матча
    """
    id:  str = ''
    time: str = ''
    team_1: str = ''
    team_2: str = ''
    first_time: str = ''
    total: str = ''

class ResultParser:
    """Парсинг результатов игр"""
    __log: Logger
    __em: ExcelManager
    __rows: list[tuple[int, str]]

    def __init__(self, log: Logger) -> None:
        """Инициализирует парсер результатов.
        Args:
            log: Логгер для записи сообщений
        """
        self.__log = log
        self.__em = ExcelManager()
        self.set_exist_data()

    def parse_results(self, page: Page):
        """Парсит результаты игр
        Args:
            page: Объект страницы для парсинга
        """
        a_tags = page.container.find_elements(By.CLASS_NAME, "re__link")
        a_count = len(a_tags)
        self.__log.print('Кол-во результатов: ' + str(a_count))
        for row in self.__rows:
            row_index, row_id = row
            target_a: WebElement  # type: ignore
            try:
                target_a = page.container.find_element(By.XPATH, "//a[contains(@href, '" + row_id + "')]")
            except NoSuchElementException:
                self.__em.write_empty_cell(row_index, RESULT_FIRST_TIME_COLUMN_INDEX)
                self.__em.write_empty_cell(row_index, RESULT_TOTAL_COLUMN_INDEX)
                self.__em.write(row_index, RESULT_COMMENT, 'Не найден')
                self.__log.print(row_id + ' - не найден: ')
                continue

            row_container = target_a.find_element(By.XPATH, '..//..') # Контейнер строки (назад на 2 родителя)
            result = _ResultDto()
            result.id = get_id(target_a).strip()
            result.time = row_container.find_element(By.CLASS_NAME, 're__time').text.strip()
            teams = target_a.text.split(' — ')
            result.team_1 = teams[0].strip()
            result.team_2 = teams[1].strip()
            score = row_container.find_element(By.CLASS_NAME, 're__score').text.strip()

            # Есть результаты
            if ':' in score:
                sp = score.split('(')
                # Оба счёта
                if len(sp) > 1:
                    result.total = sp[0].strip()
                    result.first_time = sp[1].strip()[:-1]
                else:
                    # Только финальный
                    result.total = score.strip()

            # если нет результата, то отмена
            if not result.total and not result.first_time:
                self.__em.write(row_index, RESULT_COMMENT, 'Отмена')

            self.__em.write(row_index, RESULT_FIRST_TIME_COLUMN_INDEX, result.first_time)
            self.__em.write(row_index, RESULT_TOTAL_COLUMN_INDEX, result.total)
            self.__em.write(row_index, RESULT_COMMENT, '-')

            self.__log.print(row_id + ' | ' + result.time + ' | ' +
                             result.team_1 + ' | ' + result.team_2 + ' | ' +
                             result.first_time + ' | ' + result.total)

        self.__log.print('Конец парсинга')

    def save(self) -> None:
        """Сохраняет результаты в Excel."""
        self.__em.save()
        self.__log.print('Сохранили в Excel\n')

    # --- Private

    def set_exist_data(self) -> None:
        """Устанавливает список ID для проверки из файла вчерашнего дня"""
        # Чтение Excel
        excel_filename = ExcelManager.get_yesterday_filename()
        self.__em.load_excel(excel_filename)

        self.__rows = self.__em.get_rows()
