"""Пакет парсера коэффициентов"""

from . import page

from .utils import utils
from .utils import Config
from .utils import Logger
from .utils import ExcelManager

from .parcer import GamesParser
from .parcer import LinesParser
from .parcer import ParamsParser, SaveResultDto
