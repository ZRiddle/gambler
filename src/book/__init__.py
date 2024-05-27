
from tools.book.betonline.core import logger as betonline_logger
from tools.book.betus.core import logger as betus_logger
from tools.book.betwhale.core import logger as betwhale_logger
from tools.book.bovada.core import logger as bovada_logger
from tools.book.everygame.core import logger as everygame_logger
from tools.book.nitro.core import logger as nitro_logger
from tools.book.sbetting.core import logger as sbetting_logger

BOOK_ID_LOGGER_MAP = {
    1: bovada_logger,
    2: betus_logger,
    3: betonline_logger,
    4: everygame_logger,
    5: nitro_logger,
    6: betwhale_logger,
    7: sbetting_logger,
}
