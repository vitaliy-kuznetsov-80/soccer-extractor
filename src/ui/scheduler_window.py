"""Окно планировщика: расписание, текущий запуск с прогрессом, ближайший запуск"""

import queue
from dataclasses import dataclass
from datetime import datetime
import tkinter as tk
from tkinter import ttk, messagebox

import schedule

from .progress_window import (QueueProgress, ProgressPanel, Work, start_work, format_seconds, POLL_MS,
                              ICON_RUN, ICON_DONE, ICON_ERROR, COLOR_GRAY, COLOR_OK, COLOR_ERROR)

TICK_MS: int = 1000 # Период проверки расписания, мс


@dataclass
class ScheduledJob:
    """Задача по расписанию"""
    name: str # Название (Европа, Америка, ...)
    at: str # Время запуска, ЧЧ:ММ
    work: Work # Выполняемая работа
    has_stages: bool = True # Есть этапы и прогресс игр (у сбора результатов нет)


class SchedulerWindow:
    """Окно планировщика. Задачи выполняются по одной в отдельном потоке, окно - в основном.
    Если задача выполняется во время старта следующей, следующая запускается после неё"""
    __root: tk.Tk
    __scheduler: schedule.Scheduler
    __jobs: list[tuple[ScheduledJob, schedule.Job, ttk.Label]]
    __panel: ProgressPanel
    __current: ScheduledJob | None
    __progress: QueueProgress | None
    __error: Exception | None
    __close_requested: bool

    def __init__(self, jobs: list[ScheduledJob]):
        self.__scheduler = schedule.Scheduler()
        self.__current = None
        self.__progress = None
        self.__error = None
        self.__close_requested = False

        self.__root = tk.Tk()
        self.__root.title('Soccer extractor — Планировщик')
        self.__root.resizable(False, False)
        self.__root.protocol('WM_DELETE_WINDOW', self.__on_close)

        frame = ttk.Frame(self.__root, padding=16)
        frame.grid(sticky='nsew')
        frame.columnconfigure(0, weight=1)

        # Расписание
        ttk.Label(frame, text='Расписание', font=('Segoe UI', 12, 'bold')).grid(row=0, column=0, sticky='w',
                                                                            pady=(0, 8))
        table = ttk.Frame(frame)
        table.grid(row=1, column=0, sticky='ew')
        table.columnconfigure(2, weight=1)
        self.__jobs = []
        for i, job in enumerate(jobs):
            ttk.Label(table, text=job.name, width=14).grid(row=i, column=0, sticky='w')
            ttk.Label(table, text=job.at, width=8).grid(row=i, column=1, sticky='w')
            status = ttk.Label(table, text='', foreground=COLOR_GRAY)
            status.grid(row=i, column=2, sticky='e')
            schedule_job = self.__scheduler.every().day.at(job.at).do(self.__start, job)
            self.__jobs.append((job, schedule_job, status))

        ttk.Separator(frame).grid(row=2, column=0, sticky='ew', pady=12)

        # Текущий запуск
        panel_frame = ttk.Frame(frame)
        panel_frame.grid(row=3, column=0, sticky='ew')
        panel_frame.columnconfigure(1, weight=1, minsize=300)
        self.__panel = ProgressPanel(panel_frame)
        self.__panel.reset('Ожидание запуска')

        # Ошибка, статус и кнопка
        self.__message = ttk.Label(frame, text='', wraplength=380, foreground=COLOR_ERROR)
        self.__message.grid(row=4, column=0, sticky='w', pady=(8, 0))
        bottom = ttk.Frame(frame)
        bottom.grid(row=5, column=0, sticky='ew', pady=(8, 0))
        bottom.columnconfigure(0, weight=1)
        self.__status = ttk.Label(bottom, text='')
        self.__status.grid(row=0, column=0, sticky='w')
        self.__button = ttk.Button(bottom, text='Закрыть', command=self.__on_close)
        self.__button.grid(row=0, column=1, sticky='e')

    def run(self) -> None:
        """Запуск планировщика с окном. Работает до закрытия окна"""
        self.__tick()
        self.__root.mainloop()

    # --- Private

    def __tick(self) -> None:
        """Проверка расписания и обновление статуса"""
        if self.__current is None:
            # Запускаем только одну задачу (самую раннюю). Остальные просроченные - после неё.
            # run_pending() запустил бы все просроченные сразу
            pending = [schedule_job for _, schedule_job, _ in self.__jobs if schedule_job.should_run]
            if pending: min(pending, key=lambda j: j.next_run).run()
        self.__update_status()
        self.__root.after(TICK_MS, self.__tick)

    def __update_status(self) -> None:
        """Строка статуса: текущий или ближайший запуск"""
        if self.__progress is not None and self.__progress.is_cancelled():
            return # Показывается «Остановка...»
        if self.__current is not None:
            self.__status.config(text='Выполняется: ' + self.__current.name)
            return
        job, schedule_job, _ = min(self.__jobs, key=lambda j: j[1].next_run)
        left = (schedule_job.next_run - datetime.now()).total_seconds()
        self.__status.config(text=f'Следующий запуск: {job.name} в {job.at} (через {format_seconds(max(left, 0))})')

    def __start(self, job: ScheduledJob) -> None:
        """Старт задачи по расписанию"""
        self.__current = job
        self.__error = None
        self.__progress = QueueProgress()
        self.__job_status(job).config(text=f'{ICON_RUN} выполняется', foreground='')
        self.__message.config(text='')
        self.__panel.reset(job.name, job.has_stages)
        self.__update_status()
        start_work(job.work, self.__progress, self.__set_error)
        self.__root.after(POLL_MS, self.__poll)

    def __set_error(self, error: Exception) -> None:
        self.__error = error

    def __poll(self) -> None:
        """Обработка событий из потока задачи"""
        if self.__progress is None: return
        try:
            while True:
                event = self.__progress.events.get_nowait()
                if event[0] == 'finished':
                    self.__finish()
                    return
                self.__panel.handle(event)
        except queue.Empty:
            pass

        if not self.__progress.is_cancelled(): self.__panel.update_eta()
        self.__root.after(POLL_MS, self.__poll)

    def __finish(self) -> None:
        """Задача завершена"""
        job = self.__current
        progress = self.__progress
        self.__current = None
        self.__progress = None
        if job is None or progress is None: return

        if self.__close_requested:
            self.__root.destroy()
            return

        finish_time = datetime.now().strftime('%H:%M')
        status = self.__job_status(job)
        if progress.is_cancelled():
            status.config(text=f'остановлено {finish_time}', foreground=COLOR_GRAY)
            self.__panel.show_error()
        elif self.__error is not None:
            status.config(text=f'{ICON_ERROR} ошибка {finish_time}', foreground=COLOR_ERROR)
            self.__panel.show_error()
            self.__message.config(text=f'{job.name}: ' + str(self.__error).strip())
        else:
            status.config(text=f'{ICON_DONE} {finish_time}', foreground=COLOR_OK)
            self.__panel.show_done()
        self.__update_status()

    def __job_status(self, job: ScheduledJob) -> ttk.Label:
        """Метка статуса задачи в расписании"""
        return next(status for j, _, status in self.__jobs if j is job)

    def __on_close(self) -> None:
        """Закрытие окна"""
        if self.__progress is not None:
            if self.__progress.is_cancelled(): return # Уже останавливается
            if not messagebox.askyesno('Закрыть планировщик',
                                       f'Идёт запуск: {self.__current.name}.\n'
                                       'Остановить его и закрыть планировщик?\n'
                                       'Считанные игры уже сохранены в Excel.', parent=self.__root):
                return
            self.__close_requested = True
            self.__progress.cancel_event.set()
            self.__button.config(state='disabled')
            self.__status.config(text='Остановка после текущей игры...')
            return

        if messagebox.askyesno('Закрыть планировщик', 'Запуски по расписанию прекратятся. Закрыть?',
                               parent=self.__root):
            self.__root.destroy()
