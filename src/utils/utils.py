"""Утилитные функции"""

import re
from datetime import datetime, timedelta
import time

from selenium.webdriver.remote.webelement import WebElement

BASE_URL = 'https://betcity.ru/ru/'
BASE_API_URL = 'https://ad.betcity.ru/d/off/'
RESULT_FIRST_TIME_COLUMN_INDEX = 40
RESULT_TOTAL_COLUMN_INDEX = 41
RESULT_COMMENT = 42

def get_date_stamp(hours_offset: int = 0) -> str:
    """Возвращает текущую дату в формате dd.mm.yyyy"""
    time_delta = timedelta(hours=hours_offset)
    current_date_time = datetime.now() + time_delta
    return get_date_stamp_by_date(current_date_time)

def get_date_stamp_by_date(date_time: datetime) -> str:
    """Преобразует объект datetime в строку формата dd.mm.yyyy"""
    return date_time.strftime('%d.%m.%Y')

def get_filename(hours_offset: int = 0) -> str:
    """Генерирует имя файла на основе текущей даты и времени в формате dd.mm.yyyy_HH.MM.SS"""
    current_date_time = datetime.now()
    time_stamp = get_date_stamp(hours_offset) + '_' + current_date_time.strftime('%H.%M.%S')
    return time_stamp

def get_id(tag: WebElement, end_str: str = '') -> str:
    """Последний Id в тэге - a"""
    a_tag = tag.get_attribute('href')
    if a_tag:
        search = re.search('/soccer/(.*)', a_tag)
        group = search.group(1)
        # Обрезаем строку до начала end_str, если он передан и найден
        if end_str:
            end_index = group.find(end_str)
            if end_index != -1:
                group = group[:end_index]
        return group.strip()
    return ''

def get_yesterday() -> datetime:
    """Вчерашняя дата без времени"""
    return datetime.today() - timedelta(days=1)

def get_url_date(date: datetime) -> str:
    """Преобразует объект datetime в строку формата yyyy-mm-dd"""
    return str(date.year) + '-' + str(date.month).zfill(2) + '-' + str(date.day).zfill(2)

def get_text_list(filename: str) -> list[str]:
    """Читает файл и возвращает список строк (по одной строке на элемент списка)"""
    with open('assets/' + filename, encoding='utf-8') as file:
        result = file.read().splitlines()
        file.close()
        return result

def get_local_timezone_offset() -> float:
    """Возвращает смещение локальной временной зоны относительно UTC в часах"""
    # time.timezone is the offset in seconds west of UTC. For a positive offset (east of UTC), negate the value
    offset_seconds = -time.timezone
    # Convert to hours
    offset_hours = offset_seconds / 3600
    return offset_hours

def normalize_text(text: str) -> str:
    """Нормализация текста для сравнения названий"""
    return text.strip().upper().replace(' ', '').replace('.', '').replace('-', '')

def clean_text(value: str) -> str:
    """Очистка текста"""
    return value.strip().replace('\n', ' ').replace('  ', ' ').replace('  ', ' ')
