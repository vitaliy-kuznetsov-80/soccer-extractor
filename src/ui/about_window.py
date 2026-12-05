"""Окно "О программе": название, версия и история изменений"""

import tkinter as tk
from tkinter import ttk

import markdown
from tkhtmlview import HTMLScrolledText
from tkhtmlview.html_parser import Defs as _HtmlDefs, DEFAULT_STACK as _HTML_DEFAULT_STACK, Fnt as _HtmlFnt

VERSION_PATH = 'config/version'
HISTORY_PATH = 'config/history.md'

VERSION_FALLBACK = 'версия неизвестна'
HISTORY_FALLBACK = '<p>история изменений недоступна</p>'

# tkhtmlview не даёт настроить размер шрифта через публичный API - правим размеры по умолчанию.
# DEFAULT_STACK - словарь, "запечённый" при импорте модуля со значением Defs.FONT_SIZE на тот
# момент, поэтому правки одного Defs.FONT_SIZE недостаточно - размер обычного текста (не заголовков)
# без этого не меняется
_HtmlDefs.FONT_SIZE = 10
_HtmlDefs.HEADINGS_FONT_SIZE = {tag: 12 for tag, size in _HtmlDefs.HEADINGS_FONT_SIZE.items()}
_HTML_DEFAULT_STACK[_HtmlFnt.KEY][_HtmlFnt.SIZE] = [('__DEFAULT__', _HtmlDefs.FONT_SIZE)]


def _read_text(path: str) -> str | None:
    """Читает файл, возвращает None если файла нет или он пуст"""
    try:
        with open(path, encoding='utf-8') as file:
            text = file.read().strip()
    except OSError:
        return None
    return text or None


class AboutWindow:
    """Окно "О программе": название "Soccer Extractor", версия из config/version
    и отрендеренная история изменений из config/history.md"""

    def __init__(self):
        self.__root = tk.Tk()
        self.__root.title('Soccer extractor — О программе')
        self.__root.resizable(True, True)
        self.__root.columnconfigure(0, weight=1)
        self.__root.rowconfigure(0, weight=1)

        frame = ttk.Frame(self.__root, padding=16)
        frame.grid(sticky='nsew')
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(2, weight=1)

        ttk.Label(frame, text='Soccer Extractor', font=('Segoe UI', 14, 'bold')).grid(row=0, column=0, sticky='w')

        version = _read_text(VERSION_PATH) or VERSION_FALLBACK
        ttk.Label(frame, text='Версия: ' + version, foreground='#808080').grid(
            row=1, column=0, sticky='w', pady=(0, 8))

        history_text = _read_text(HISTORY_PATH)
        history_html = markdown.markdown(history_text) if history_text is not None else HISTORY_FALLBACK

        history_view = HTMLScrolledText(frame, html=history_html, width=140, height=48)
        history_view.grid(row=2, column=0, sticky='nsew')
        history_view.config(state=tk.DISABLED)

    def run(self) -> None:
        """Показать окно. Работает до закрытия окна"""
        self.__root.mainloop()
