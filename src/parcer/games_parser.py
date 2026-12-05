"""Методы парсинга"""

import re
from datetime import date, timedelta

from selenium.common import NoSuchElementException, TimeoutException, WebDriverException, StaleElementReferenceException
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webelement import WebElement

from src.dto.game_dto import GameDto
from src.page.page import Page
from src.ui import Progress
from .Header import HeaderLine
from .params_parser import SaveResultDto, ParamsParser
from ..dto import ParceResultsDto
from ..utils import Logger, get_id
from ..utils import ExcelManager

months = ['янв', 'фев', 'мар', 'апр', 'мая', 'июн', 'июл', 'авг', 'сен', 'окт', 'ноя', 'дек']
dws = ['ПН', 'ВТ', 'СР', 'ЧТ', 'ПТ', 'СБ', 'ВС']

# Явная дата на странице игры, например: "31 октября"
explicit_date_pattern = re.compile(r'(\d{1,2})\s+(' + '|'.join(months) + r')\w*')
# Допуск переноса на следующий год, если дата с текущим годом в прошлом (например, игра начала января в декабре)
NEXT_YEAR_TOLERANCE_DAYS = 30
# Глубина подъёма по родителям при поиске явной даты рядом с игрой
EXPLICIT_DATE_SEARCH_LEVELS = 6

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
    __progress: Progress

    def __init__(self, parce_result: ParceResultsDto, progress: Progress | None = None):
        self.__parce_result = parce_result
        self.__progress = progress if progress is not None else Progress()
        self.__page = parce_result.page
        self.__container = parce_result.page.container
        self.__region_name = parce_result.region_name
        self.__log = parce_result.log
        self.__em = ExcelManager()
        self.__first_row = 0
        self.__saved_game_ids = set()

    @property
    def parce_result(self) -> ParceResultsDto:
        """Результаты парсинга"""
        return self.__parce_result

    def parce(self,  only_id: str) -> int:
        """Парсинг игр. Возвращает кол-во обработанных игр"""

        self.init_excel_file(self.__page.conf.day_offset)

        game_total = 1 if only_id else self._get_game_count()
        self.__progress.start_games(game_total)
        game_index = 0 # Номер текущей игры для прогресса

        self.__page.open_second_tab()

        # Группы по линиям
        lines = self.__container.find_elements(By.CLASS_NAME, 'line__champ')
        for line in lines:
            if self.__progress.is_cancelled(): break

            # Строки игр в линии
            rows = line.find_elements(By.CLASS_NAME, 'line-event')

            # Цикл по играм
            for row in rows:
                # Остановка пользователем (текущая игра уже сохранена)
                if self.__progress.is_cancelled():
                    self.__log.print('Остановлено пользователем', True)
                    break

                # Получение полного Id игры (для лога и отладки)
                game_full_id = get_id(row.find_element(By.TAG_NAME, 'a'), '?')
                # Поиск конкретной игры, если есть
                if only_id and game_full_id != only_id:
                    continue

                game_index += 1
                self.__progress.game(game_index, self._get_teams_title(row, game_full_id))

                # Пропуск игр, уже сохранённых в Excel (повторный запуск после ошибки)
                if game_full_id in self.__saved_game_ids:
                    self.__log.print(game_full_id + ' уже сохранена. Пропуск')
                    continue

                # Скролл к игре
                self.__page.drv.execute_script("arguments[0].scrollIntoView();", row)

                # Кнопка раскрытия игры — признак наличия коэффициентов у игры (без клика по ней)
                button_play = row.find_element(By.CLASS_NAME, 'line-event__dops-toggle')
                if button_play.tag_name != 'button':
                    self.__log.print("Игра пустая. Пропуск")
                    continue

                # Игра (из заголовка линии)
                game_name = (line.find_element(By.CLASS_NAME, 'line-champ__header-link').text
                             .replace('Футбол.', '').strip())

                # Ссылка на страницу игры и левая шапка (время/команды) — читаются, пока активна основная вкладка,
                # т.к. элементы основной вкладки недоступны после переключения на вторую
                game_href = row.find_element(By.TAG_NAME, 'a').get_attribute('href')
                time_game, team1, team2 = self._get_left_header_fields(row)

                # Переход на страницу игры во второй (переиспользуемой) вкладке вместо раскрытия строки
                self.__page.navigate_second_tab(game_href)

                is_game_exist_path_name = "//span[starts-with(., 'Тотал')]"
                is_exist = True
                try:
                    self.__page.wait(By.XPATH, is_game_exist_path_name)
                except (NoSuchElementException, StaleElementReferenceException, TimeoutException, WebDriverException):
                    is_exist = False
                    self.__log.print("Игра отсутствует. Таймаут")

                if is_exist:
                    try:
                        game_root = self.__page.drv.find_element(By.CLASS_NAME, 'line-event')
                        game_date = self._parse_explicit_game_date(game_root)
                    except (NoSuchElementException, StaleElementReferenceException, ValueError) as exc:
                        self.__log.print('Не удалось определить дату игры. Пропуск: ' + str(exc))
                    else:
                        # Парсим и записываем левый заголовок
                        self._write_left_header(
                            game_full_id, game_name, game_date, self.__first_row, time_game, team1, team2)

                        line_full_id_list = game_full_id.split('/')
                        line_id = line_full_id_list[0]
                        game_id = line_full_id_list[1]
                        pp = ParamsParser(self.__parce_result, line_id, game_id)
                        save_result_dto = self._parse_game(game_root)
                        pp.save_to_excel(save_result_dto, self.__em)

                        # Сохраняем Excel после каждой игры, чтобы при ошибке собранные игры не терялись
                        self.__em.save()

                        self.__first_row = self.__first_row + 1

                self.__page.switch_to_main_tab()

        self.__em.save()
        return game_index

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

    @staticmethod
    def _get_teams_title(row: WebElement, default: str) -> str:
        """Команды игры для прогресса: Команда 1 / Команда 2"""
        try:
            teams = row.find_element(By.CLASS_NAME, 'line-event__name-teams').text.strip()
        except NoSuchElementException:
            return default
        return teams.replace('\n', ' / ') if teams else default

    def _get_game_count(self) -> int:
        """Кол-во игр всего"""
        all_games = self.__container.find_elements(By.CLASS_NAME, 'line-event')
        row_count = len(all_games)
        self.__log.print('\nИгр в обработке: ' + str(row_count))
        return row_count

    @staticmethod
    def _parse_explicit_game_date(game_root: WebElement) -> date:
        """Определяет дату игры по элементу `line-champ__date` (тот же класс, что раньше показывал
        "Сегодня"/"Завтра" в общем списке; на странице отдельной игры в нём — явная дата, например "31 октября").
        Элемент — потомок одного из родителей игры (не самой игры), поэтому поднимаемся по родителям в поиске"""
        node = game_root
        date_element = None
        for _ in range(EXPLICIT_DATE_SEARCH_LEVELS):
            try:
                node = node.find_element(By.XPATH, '..')
            except NoSuchElementException:
                break
            try:
                date_element = node.find_element(By.CLASS_NAME, 'line-champ__date')
                break
            except NoSuchElementException:
                continue

        if date_element is None:
            raise ValueError('Не найден элемент с датой игры (line-champ__date)')

        match = explicit_date_pattern.search(date_element.text.lower())
        if not match:
            raise ValueError('Не удалось разобрать текст даты игры: ' + date_element.text)

        day = int(match.group(1))
        month = months.index(match.group(2)) + 1

        today = date.today()
        candidate = date(today.year, month, day)
        if candidate < today - timedelta(days=NEXT_YEAR_TOLERANCE_DAYS):
            candidate = date(today.year + 1, month, day)
        return candidate

    def _parse_game(self, row: WebElement) -> SaveResultDto:
        """Парсинг игры"""
        header_line = HeaderLine.parse(row)
        # Получение и запись коэффициентов
        row_area = row.find_element(By.XPATH, '..')
        save_result_dto = SaveResultDto(row_area, header_line, self.__first_row)
        return save_result_dto

    @staticmethod
    def _get_left_header_fields(row: WebElement) -> tuple[str, str, str]:
        """Время и команды игры из строки списка линии: (время, команда1, команда2)"""
        time_game = row.find_element(By.CLASS_NAME, 'line-event__time-static').text.strip()

        teams_block = row.find_element(By.CLASS_NAME, 'line-event__name-teams')
        teams = teams_block.find_elements(By.XPATH, './/*')
        team1 = teams[0].text.strip()
        team2 = teams[1].text.strip()

        return time_game, team1, team2

    def _write_left_header(  # pylint: disable=too-many-arguments, too-many-positional-arguments
            self, line_full_id: str, game_name: str, date_game: date, excel_row_index: int,
            time_game: str, team1: str, team2: str) -> None:
        """Левая шапка. Запись в Excel"""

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
