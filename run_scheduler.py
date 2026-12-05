"""Планировщик запуска регионов и результатов по расписанию"""
from datetime import datetime
import time
from typing import Callable

from schedule import run_pending, every

from main import Main
from main_results import Results
from src.dto.region_enum import RegionEnum
from src.ui import Progress
from src.utils import Config

conf = Config()

print(f"Старт планировщика в: {datetime.now()}")

def run_region(region: RegionEnum, progress: Progress | None = None) -> None:
    """Запуск региона с повтором при ошибке. После последней неудачной попытки ошибка пробрасывается"""
    if progress is None: progress = Progress()
    region_name = str(region.value).capitalize()
    retry_count = conf.scheduler_retry_count

    for attempt in range(retry_count + 1):
        # Повторный запуск на основе retry политики
        if attempt > 0:
            print('Ошибка парсинга в ' + region_name + '. Повтор № ' + str(attempt))
            progress.restart(f'Ошибка. Повтор № {attempt} из {retry_count} через {conf.scheduler_retry_period} с')
            if progress.wait(conf.scheduler_retry_period): return # Остановлено пользователем
        try:
            Main(region, progress).run()
            return
        except Exception: # pylint: disable=broad-except
            if progress.is_cancelled(): return
            if attempt == retry_count:
                print('Ошибка парсинга в ' + region_name + '. Конец')
                raise

def run_results(_progress: Progress | None = None) -> None:
    """Запуск сбора результатов"""
    results = Results()
    results.run()

def without_errors(work: Callable[[], None]) -> Callable[[], None]:
    """Ошибка задачи не должна останавливать планировщик (уже залогирована)"""
    def wrapper() -> None:
        try:
            work()
        except Exception: # pylint: disable=broad-except
            pass
    return wrapper

if conf.show_window:
    # Окно планировщика. Импорт здесь, чтобы tkinter не загружался при запуске без окна
    from src.ui.scheduler_window import SchedulerWindow, ScheduledJob # pylint: disable=import-outside-toplevel

    SchedulerWindow([
        ScheduledJob('Европа', conf.europe_start_time, lambda p: run_region(RegionEnum.EUROPE, p)),
        ScheduledJob('Америка', conf.america_start_time, lambda p: run_region(RegionEnum.AMERICA, p)),
        ScheduledJob('Азия', conf.asia_start_time, lambda p: run_region(RegionEnum.ASIA, p)),
        ScheduledJob('Результаты', conf.results_start_time, run_results, has_stages=False),
    ]).run()
else:
    print('Расписание стартов:')
    print(f'  {conf.europe_start_time} Европа')
    print(f'  {conf.america_start_time} Северная Америка')
    print(f'  {conf.asia_start_time} Азия')
    print(f'  {conf.results_start_time} Результаты')

    every().day.at(conf.europe_start_time).do(without_errors(lambda: run_region(RegionEnum.EUROPE)))
    every().day.at(conf.america_start_time).do(without_errors(lambda: run_region(RegionEnum.AMERICA)))
    every().day.at(conf.asia_start_time).do(without_errors(lambda: run_region(RegionEnum.ASIA)))
    every().day.at(conf.results_start_time).do(run_results)

    while True:
        run_pending()
        time.sleep(1)
