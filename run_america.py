"""Запуск парсинга Америки"""

from main import run_region
from src.dto.region_enum import RegionEnum

run_region(RegionEnum.AMERICA, 'Америка')
