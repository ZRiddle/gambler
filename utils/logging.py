import logging
from typing import Union

from rich.console import Console
from rich.logging import RichHandler

LOG_LEVELS = Union[logging.INFO, logging.DEBUG, logging.WARNING, logging.ERROR, logging.CRITICAL, logging.NOTSET, logging.FATAL]

def setup_logging(name: str=__name__, log_level: LOG_LEVELS=logging.INFO) -> logging.Logger:
    logger = logging.getLogger(name)
    console = Console()
    rich_handler = RichHandler(
      log_time_format="[%H:%M:%S]",
      rich_tracebacks=True,
      tracebacks_show_locals=True,
      markup=True,
      console=console,
    )
    rich_handler.setFormatter(logging.Formatter("%(asctime)s %(name)s %(message)s"))
    logger.addHandler(rich_handler)

    logger.setLevel(log_level)
  
    return logger
