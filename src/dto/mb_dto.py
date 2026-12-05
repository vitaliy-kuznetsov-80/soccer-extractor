"""Коэффициенты Меньше / Больше"""

from dataclasses import dataclass

@dataclass
class MB:
    """Пара коэффициентов Меньше / Больше"""
    m: str | None = None
    b: str | None = None
