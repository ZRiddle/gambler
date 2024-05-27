"""
Betting Initialization
"""
from os.path import abspath, join, dirname
import logging
from utils.logging import setup_logging
from rich.logging import RichHandler

import toml

FORMAT = '%(asctime)s %(message)s'


# Load Config
tools_dir = abspath(dirname(__file__))
config = toml.load(join(tools_dir, 'config.toml'))

# Setup Logging
logger = setup_logging(name=__name__, log_level=logging.INFO)

