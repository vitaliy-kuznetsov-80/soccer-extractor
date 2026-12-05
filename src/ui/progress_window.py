"""Окно с этапами работы и прогрессом считывания игр"""

import queue
import threading
import time
import tkinter as tk
from tkinter import ttk, messagebox
from typing import Callable

from .progress import Progress, STAGES, STAGE_GAMES

POLL_MS: int = 100 # Период опроса событий из потока парсинга, мс
AUTO_CLOSE_SEC: int = 10 # Через сколько секунд закрыть окно после успешного завершения

ICON_WAIT = '○'
ICON_RUN = '▶'
ICON_DONE = '✔'
ICON_ERROR = '✖'

COLOR_GRAY = '#808080'
COLOR_ERROR = '#c00000'
COLOR_OK = '#007000'

type Work = Callable[[Progress], None]


def format_seconds(seconds: float) -> str:
    """Секунды в мм:сс (или чч:мм:сс, если больше часа)"""
    seconds = int(seconds)
    if seconds >= 3600: return f'{seconds // 3600:02d}:{seconds % 3600 // 60:02d}:{seconds % 60:02d}'
    return f'{seconds // 60:02d}:{seconds % 60:02d}'


class QueueProgress(Progress):
    """Прогресс из потока парсинга. События передаются окну через очередь"""

    def __init__(self):
        self.events: queue.Queue = queue.Queue()
        self.cancel_event = threading.Event()

    def start_stage(self, stage: int) -> None:
        self.events.put(('start_stage', stage))

    def finish_stage(self, stage: int, detail: str = '') -> None:
        self.events.put(('finish_stage', stage, detail))

    def start_games(self, total: int) -> None:
        self.events.put(('start_games', total))

    def game(self, index: int, title: str) -> None:
        self.events.put(('game', index, title))

    def restart(self, text: str) -> None:
        self.events.put(('restart', text))

    def is_cancelled(self) -> bool:
        return self.cancel_event.is_set()

    def wait(self, seconds: float) -> bool:
        return self.cancel_event.wait(seconds)


def start_work(work: Work, progress: QueueProgress, on_error: Callable[[Exception], None]) -> None:
    """Запуск `work` в отдельном потоке. По завершении в очередь кладётся событие 'finished'"""
    def target() -> None:
        try:
            work(progress)
        except Exception as e: # pylint: disable=broad-except
            on_error(e)
        finally:
            progress.events.put(('finished',))

    threading.Thread(target=target, daemon=True).start()


class _StageRow:
    """Строка этапа: иконка, название, время"""

    def __init__(self, parent: tk.Widget, row: int, name: str):
        self.__name_text = name
        self.icon = ttk.Label(parent, text=ICON_WAIT, width=2, foreground=COLOR_GRAY)
        self.name = ttk.Label(parent, text=name, foreground=COLOR_GRAY)
        self.time = ttk.Label(parent, text='', foreground=COLOR_GRAY)
        self.icon.grid(row=row, column=0, sticky='w')
        self.name.grid(row=row, column=1, sticky='w')
        self.time.grid(row=row, column=2, sticky='e')
        self.start: float | None = None

    def reset(self) -> None:
        """Этап ещё не начат"""
        self.start = None
        self.icon.config(text=ICON_WAIT, foreground=COLOR_GRAY)
        self.name.config(text=self.__name_text, foreground=COLOR_GRAY)
        self.time.config(text='')

    def set_visible(self, visible: bool) -> None:
        """Показать / скрыть строку"""
        for widget in (self.icon, self.name, self.time):
            if visible:
                widget.grid()
            else:
                widget.grid_remove()

    def set_running(self) -> None:
        """Этап выполняется"""
        self.start = time.monotonic()
        self.icon.config(text=ICON_RUN, foreground='')
        self.name.config(foreground='')

    def set_done(self, detail: str) -> None:
        """Этап завершён"""
        self.icon.config(text=ICON_DONE, foreground=COLOR_OK)
        if detail: self.name.config(text=self.__name_text + f' ({detail})')
        if self.start is not None: self.time.config(text=format_seconds(time.monotonic() - self.start))

    def set_error(self) -> None:
        """Этап упал"""
        self.icon.config(text=ICON_ERROR, foreground=COLOR_ERROR)


class ProgressPanel:
    """Панель прогресса: заголовок, этапы, прогресс-бар игр. Занимает строки `first_row`.. в `parent`"""
    rows: int = len(STAGES) + 4 # Кол-во занимаемых строк grid

    def __init__(self, parent: tk.Widget, first_row: int = 0):
        self.__title = ttk.Label(parent, text='', font=('Segoe UI', 12, 'bold'))
        self.__title.grid(row=first_row, column=0, columnspan=3, sticky='w', pady=(0, 8))

        self.__stages = [_StageRow(parent, first_row + i + 1, name) for i, name in enumerate(STAGES)]

        games_row = first_row + len(STAGES) + 1
        self.__bar = ttk.Progressbar(parent, mode='determinate', length=380, maximum=1)
        self.__bar.grid(row=games_row, column=0, columnspan=3, sticky='ew', pady=(8, 2))
        self.__games_label = ttk.Label(parent, text='', foreground=COLOR_GRAY)
        self.__games_label.grid(row=games_row + 1, column=0, columnspan=3, sticky='w')
        self.__game_title = ttk.Label(parent, text='', width=55)
        self.__game_title.grid(row=games_row + 2, column=0, columnspan=3, sticky='w')

        self.__current_stage: int | None = None
        self.__games_total = 0
        self.__games_start = 0.0
        self.__has_stages = True

    def reset(self, title: str, has_stages: bool = True) -> None:
        """Новый прогон. Без этапов - только бегущий прогресс-бар (например, сбор результатов)"""
        self.__title.config(text=title)
        self.__current_stage = None
        self.__games_total = 0
        self.__has_stages = has_stages
        for stage in self.__stages:
            stage.reset()
            stage.set_visible(has_stages)
        self.__stop_running_bar()
        self.__bar.config(mode='determinate', value=0, maximum=1)
        self.__games_label.config(text='')
        self.__game_title.config(text='')
        if not has_stages:
            self.__bar.config(mode='indeterminate')
            self.__bar.start(15)
            self.__games_label.config(text='Выполняется...')

    def handle(self, event: tuple) -> None:
        """Обработка события из потока парсинга"""
        kind = event[0]
        if kind == 'start_stage':
            self.__current_stage = event[1]
            self.__stages[event[1]].set_running()
        elif kind == 'finish_stage':
            self.__stages[event[1]].set_done(event[2])
            if event[1] == STAGE_GAMES: self.__bar.config(value=self.__bar.cget('maximum'))
        elif kind == 'start_games':
            self.__games_total = event[1]
            self.__games_start = time.monotonic()
            self.__bar.config(maximum=max(event[1], 1), value=0)
        elif kind == 'game':
            self.__bar.config(value=event[1] - 1)
            self.__games_label.config(text=f'Игра {event[1]} из {self.__games_total}')
            self.__game_title.config(text=event[2])
        elif kind == 'restart':
            self.reset(self.__title.cget('text'), self.__has_stages)
            self.__games_label.config(text=event[1])

    def update_eta(self) -> None:
        """Оставшееся время считывания игр"""
        if self.__current_stage != STAGE_GAMES: return
        done = int(self.__bar.cget('value'))
        if self.__games_total == 0 or done == 0: return
        elapsed = time.monotonic() - self.__games_start
        left = elapsed / done * (self.__games_total - done)
        self.__games_label.config(text=f'Игра {done + 1} из {self.__games_total}, осталось ~{format_seconds(left)}')

    def show_done(self) -> None:
        """Прогон завершён успешно"""
        self.__stop_running_bar()
        self.__game_title.config(text='')
        if self.__has_stages:
            self.__games_label.config(text=f'Считано игр: {self.__games_total}')
        else:
            self.__bar.config(mode='determinate', maximum=1, value=1)
            self.__games_label.config(text='Готово')

    def show_error(self) -> None:
        """Прогон упал"""
        self.__stop_running_bar()
        self.__game_title.config(text='')
        if self.__current_stage is not None: self.__stages[self.__current_stage].set_error()
        if self.__current_stage == STAGE_GAMES:
            done = int(self.__bar.cget('value'))
            self.__games_label.config(text=f'Ошибка на игре {done + 1} из {self.__games_total}')
        elif not self.__has_stages:
            self.__bar.config(mode='determinate', value=0)
            self.__games_label.config(text='')

    def __stop_running_bar(self) -> None:
        """Остановка бегущего прогресс-бара. stop() сбрасывает значение в 0, поэтому только для бегущего"""
        if str(self.__bar.cget('mode')) == 'indeterminate': self.__bar.stop()


class ProgressWindow:
    """Окно прогресса одного запуска. Парсинг выполняется в отдельном потоке, окно - в основном"""
    __progress: QueueProgress
    __root: tk.Tk
    __panel: ProgressPanel
    __error: Exception | None
    __is_finished: bool
    __close_left: int

    def __init__(self, title: str):
        self.__progress = QueueProgress()
        self.__error = None
        self.__is_finished = False
        self.__close_left = AUTO_CLOSE_SEC

        self.__root = tk.Tk()
        self.__root.title('Soccer extractor — ' + title)
        self.__root.resizable(False, False)
        self.__root.protocol('WM_DELETE_WINDOW', self.__on_close)

        frame = ttk.Frame(self.__root, padding=16)
        frame.grid(sticky='nsew')
        frame.columnconfigure(1, weight=1, minsize=300)

        self.__panel = ProgressPanel(frame)
        self.__panel.reset(title)

        # Статус и кнопка
        row = ProgressPanel.rows
        self.__status = ttk.Label(frame, text='', wraplength=380)
        self.__status.grid(row=row, column=0, columnspan=3, sticky='w', pady=(8, 0))
        self.__button = ttk.Button(frame, text='Остановить', command=self.__on_close)
        self.__button.grid(row=row + 1, column=2, sticky='e', pady=(8, 0))

    def run(self, work: Work) -> Exception | None:
        """Запуск `work` в отдельном потоке с отображением окна. Возвращает ошибку `work`, если была"""
        start_work(work, self.__progress, self.__set_error)
        self.__root.after(POLL_MS, self.__poll)
        self.__root.mainloop()
        return self.__error

    # --- Private

    def __set_error(self, error: Exception) -> None:
        self.__error = error

    def __poll(self) -> None:
        """Обработка событий из потока парсинга"""
        try:
            while True:
                event = self.__progress.events.get_nowait()
                if event[0] == 'finished':
                    self.__finish()
                else:
                    self.__panel.handle(event)
        except queue.Empty:
            pass

        if not self.__is_finished:
            if not self.__progress.is_cancelled(): self.__panel.update_eta()
            self.__root.after(POLL_MS, self.__poll)

    def __finish(self) -> None:
        """Парсинг завершён"""
        self.__is_finished = True
        self.__button.config(text='Закрыть', command=self.__root.destroy, state='normal')

        if self.__progress.is_cancelled() and self.__error is None:
            self.__root.destroy()
            return

        if self.__error is not None:
            self.__panel.show_error()
            self.__status.config(text='Ошибка: ' + str(self.__error).strip(), foreground=COLOR_ERROR)
            return

        self.__panel.show_done()
        self.__tick_close()

    def __tick_close(self) -> None:
        """Обратный отсчёт до автозакрытия"""
        if self.__close_left <= 0:
            self.__root.destroy()
            return
        self.__status.config(text=f'Готово. Окно закроется через {self.__close_left} с', foreground=COLOR_OK)
        self.__close_left -= 1
        self.__root.after(1000, self.__tick_close)

    def __on_close(self) -> None:
        """Закрытие окна или кнопка «Остановить»"""
        if self.__is_finished:
            self.__root.destroy()
            return
        if self.__progress.is_cancelled(): return # Уже останавливается
        if not messagebox.askyesno('Остановка', 'Остановить считывание?\nСчитанные игры уже сохранены в Excel.',
                                   parent=self.__root):
            return
        self.__progress.cancel_event.set()
        self.__button.config(state='disabled')
        self.__status.config(text='Остановка после текущей игры...', foreground='')
