"""
Betting Initialization
"""
from os.path import abspath, join, dirname
import logging
from src.utils.gm_logging import setup_logging

import toml

FORMAT = '%(asctime)s %(message)s'


# Load Config
tools_dir = abspath(dirname(__file__))
config = toml.load(join(tools_dir, 'config.toml'))

# Setup Logging
logger = setup_logging(name=__name__, log_level=logging.INFO)

