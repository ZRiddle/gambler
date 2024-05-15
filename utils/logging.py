import logging
from typing import Union

from rich.console import Console
from rich.logging import RichHandler


def setup_logging(terminal_width: Union[int, None] = None, name: str = __name__, log_level=logging.INFO) -> logging.Logger:
    logger = logging.getLogger(name)
    console = Console(width=terminal_width) if terminal_width else None
    rich_handler = RichHandler(
      datefmt="[%H:%M:%S]",
      rich_tracebacks=True,
      tracebacks_show_locals=True,
      markup=True,
      console=console,
    )
    rich_handler.setFormatter(logging.Formatter("%(asctime)s %(name)s %(message)s"))
    logger.addHandler(rich_handler)

    logger.setLevel(log_level)
  
    return logger
