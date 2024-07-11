import logging
from typing import Union

from rich.console import Console
from rich.logging import RichHandler

Level = Union[logging.INFO, logging.DEBUG, logging.WARNING, logging.ERROR, logging.CRITICAL, logging.NOTSET, logging.FATAL]


def setup_logging(name: str = __name__, log_level: Level = logging.INFO) -> logging.Logger:
    logger = logging.getLogger(name)
    # console = Console()
    # formatter = logging.Formatter("%(asctime)s %(name)s %(message)s")
    # rich_handler = RichHandler(
    #   level=log_level,
    #   log_time_format="[%H:%M:%S]",
    #   rich_tracebacks=True,
    #   tracebacks_show_locals=True,
    #   markup=True,
    #   console=console,
    # )
    # rich_handler.setFormatter(formatter)
    # logger.addHandler(rich_handler)
    #
    # logger.setLevel(log_level)
    formatter = logging.Formatter(
        '%(asctime)s %(message)s',
        datefmt='[%H:%M:%S]'
    )

    stream_handler = logging.StreamHandler()
    stream_handler.setLevel(logging.DEBUG)
    stream_handler.setFormatter(formatter)
    logger.addHandler(stream_handler)
  
    return logger
