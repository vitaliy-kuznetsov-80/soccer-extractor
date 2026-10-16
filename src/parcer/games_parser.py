"""Методы парсинга"""

from datetime import date, timedelta

from selenium.common import NoSuchElementException, TimeoutException, WebDriverException, StaleElementReferenceException
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webelement import WebElement

from .Header import HeaderLine
from .params_parser import SaveResultDto, ParamsParser
from src.dto.game_dto import GameDto
from ..dto import ParceResultsDto
from ..utils import Logger, get_id
from ..utils import ExcelManager
from src.page.page import Page

months = ['янв', 'фев', 'мар', 'апр', 'мая', 'июн', 'июл', 'авг', 'сен', 'окт', 'ноя', 'дек']
dws = ['ПН', 'ВТ', 'СР', 'ЧТ', 'ПТ', 'СБ', 'ВС']

class GamesParser:
    """Парсинг игр"""
    __parce_result: ParceResultsDto
    __page: Page
    __container: WebElement
    __log: Logger
    __region_name: str
    __first_row: int
    __em: ExcelManager
    __saved_game_ids: set[str]

    def __init__(self, parce_result: ParceResultsDto):
        self.__parce_result = parce_result
        self.__page = parce_result.page
        self.__container = parce_result.page.container
        self.__region_name = parce_result.region_name
        self.__log = parce_result.log
        self.__em = ExcelManager()
        self.__first_row = 0
        self.__saved_game_ids = set()

    @property
    def parce_result(self) -> ParceResultsDto:
        return self.__parce_result

    def parce(self,  only_id: str) -> None:
        """Парсинг игр"""

        self.init_excel_file(self.__page.conf.day_offset)

        self._get_game_count()

        # Группы по линиям
        lines = self.__container.find_elements(By.CLASS_NAME, 'line__champ')
        for line in lines:
            date1, date2, game_id_date2 = self._get_game_date(line)

            # Строки игр в линии
            rows = line.find_elements(By.CLASS_NAME, 'line-event')

            game_count = len(rows)

            # Цикл по играм
            game_date = date1
            for row in rows:
                # Получение полного Id игры (для лога и отладки)
                game_full_id = get_id(row.find_element(By.TAG_NAME, 'a'), '?')
                # Поиск конкретной игры, если есть
                if only_id and game_full_id != only_id:
                    continue

                # Пропуск игр, уже сохранённых в Excel (повторный запуск после ошибки)
                if game_full_id in self.__saved_game_ids:
                    self.__log.print(game_full_id + ' уже сохранена. Пропуск')
                    continue

                # Скролл к игре
                self.__page.drv.execute_script("arguments[0].scrollIntoView();", row)

                # Смена даты
                if game_id_date2 == game_full_id:
                    game_date = date2

                # Игра (из заголовка линии)
                game_name = (line.find_element(By.CLASS_NAME, 'line-champ__header-link').text
                             .replace('Футбол.', '').strip())

                # Парсим и записываем левый заголовок
                self._write_left_header(game_full_id, game_name, game_date, self.__first_row, row)

                # Кнопка раскрытия игры
                button_play = row.find_element(By.CLASS_NAME, 'line-event__dops-toggle')
                # Игнор не кнопок
                if button_play.tag_name != 'button':
                    self.__log.print("Игра пустая. Пропуск")
                    continue

                is_game_exist_path_name = "//span[starts-with(., 'Тотал')]"

                # Если 1 игра, то проверяем не раскрыта ли она
                is_one_not_expand = True
                if game_count == 1:
                    try:
                        self.__page.wait(By.XPATH, is_game_exist_path_name)
                        is_one_not_expand = False
                    except (NoSuchElementException, StaleElementReferenceException, TimeoutException,
                            WebDriverException):
                        is_one_not_expand = True

                # Клик по раскрывашке (правая колонка), если игра не раскрыта
                if is_one_not_expand:
                    self.__page.click(button_play)

                # Ожидаем прогрузки по названию таблицы нижней части коэффициентов (должна быть всегда)
                is_exist = True
                try:
                    self.__page.wait(By.XPATH, is_game_exist_path_name)
                except (NoSuchElementException, StaleElementReferenceException, TimeoutException, WebDriverException):
                    is_exist = False
                    self.__log.print("Игра отсутствует. Таймаут")

                # Парсим и сохраняем игру
                if is_exist:
                    line_full_id_list = game_full_id.split('/')
                    line_id = line_full_id_list[0]
                    game_id = line_full_id_list[1]
                    pp = ParamsParser(self.__parce_result, line_id, game_id)
                    save_result_dto = self._parse_game(row)
                    pp.save_to_excel(save_result_dto, self.__em)

                # Сохраняем Excel после каждой игры, чтобы при ошибке собранные игры не терялись
                self.__em.save()

                # Закрываем игру
                self.__page.click(button_play)
                # Ожидаем закрытия (отсутствие класса dops)
                try:
                  self.__page.wait_disappear(By.CLASS_NAME, "dops")
                  self.__log.print(str(self.__first_row - 1) + ' игра закрыта')
                except (NoSuchElementException, StaleElementReferenceException, TimeoutException, WebDriverException):
                  self.__log.print(str(self.__first_row - 1) + ' НЕ закрыта')
                  raise

                self.__first_row = self.__first_row + 1

        self.__em.save()

    def init_excel_file(self, day_offset: int = 0):
        """Если есть файл Excel С датой сегодняшнего дня, то дописываем в него, иначе создаём новый"""
        excel_filename = self.__em.get_today_filename(day_offset)
        if excel_filename:
            self.__em.load_excel(excel_filename)
            self.__first_row = self.__em.get_row_count()
            self.__saved_game_ids = self.__em.get_game_ids(self.__region_name)
        else:
            self.__em.init_excel('template.xls', day_offset)
            self.__first_row = 2

    # Private

    def _get_game_count(self) -> int:
        """Кол-во игр всего"""
        all_games = self.__container.find_elements(By.CLASS_NAME, 'line-event')
        row_count = len(all_games)
        self.__log.print('\nИгр в обработке: ' + str(row_count))
        return row_count

    @staticmethod
    def _get_game_date(line:  WebElement) -> tuple[date, date | None, str | None]:
        """Дата в формате: {Дата} {Название месяца}. Например: 9 февраля"""
        date_list = line.find_elements(By.CLASS_NAME, 'line-champ__date')
        date1 = date_list[0].text.lower().strip()  # Дата 1 есть всегда

        today_date = date.today()
        tomorrow_date = today_date + timedelta(days=1)

        # Ловим Завтра
        if 'завтра' in date1:
            return tomorrow_date, None, None

        # Если не завтра, то сегодня
        game_id_date2: str | None = None
        # Тк завтра идёт всегда за сегодня, то при длине = 2, берем завтрашнюю дату и id игры начиная с этой даты
        if len(date_list) == 2:
            # смотрим следующий тэг
            first_row_date2 = date_list[1].find_element(By.XPATH, 'following-sibling::*[1]')
            # Id игры после смены даты
            a_tag = first_row_date2.find_element(By.CLASS_NAME, 'line-event__name')
            game_id_date2 = get_id(a_tag)

        return today_date, tomorrow_date, game_id_date2

    def _parse_game(self, row: WebElement) -> SaveResultDto:
        """Парсинг игры"""
        header_line = HeaderLine.parse(row)
        # Получение и запись коэффициентов
        row_area = row.find_element(By.XPATH, '..')
        save_result_dto = SaveResultDto(row_area, header_line, self.__first_row)
        return save_result_dto

    def _write_left_header(self, line_full_id: str, game_name: str, date_game: date, excel_row_index: int, row: WebElement) -> None:
        """Левая шапка. Получение и запись в Excel"""

        # Время игры
        time_game = row.find_element(By.CLASS_NAME, 'line-event__time-static').text.strip()

        # Команды
        teams_block = row.find_element(By.CLASS_NAME, 'line-event__name-teams')
        teams = teams_block.find_elements(By.XPATH, './/*')
        team1 = teams[0].text.strip()
        team2 = teams[1].text.strip()

        date_game_report: str = date_game.strftime('%d.%m.%Y')  # Дата для отчёта
        index_weekday: int = date_game.weekday()
        weekday: str = dws[index_weekday]  # День недели

        self.__log.print('\n' + str(excel_row_index - 1) + ': ' +
                         date_game.strftime('%d.%m.%y') + ' ' + time_game + ': ' +
                         game_name + ': ' + team1 + ' / ' + team2 + ': ' + line_full_id)

        # Сохранение левой шапки в Excel
        self.__em.write(excel_row_index, 0, line_full_id)
        self.__em.write(excel_row_index, 1, self.__region_name)
        self.__em.write(excel_row_index, 2, date_game_report)
        self.__em.write(excel_row_index, 3, weekday)
        self.__em.write(excel_row_index, 4, time_game)
        self.__em.write(excel_row_index, 5, game_name)
        self.__em.write(excel_row_index, 6, team1)
        self.__em.write(excel_row_index, 7, team2)

        line_full_id_list = line_full_id.split('/')
        line_id = line_full_id_list[0]
        game_id = line_full_id_list[1]

        line_dto = self.__parce_result.lines[line_id]
        game_dto = GameDto(line_full_id, game_id, game_name, date_game_report, time_game, weekday, team1, team2)
        line_dto.games[game_id] = game_dto
