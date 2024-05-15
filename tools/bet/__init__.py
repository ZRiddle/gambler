"""
Betting Initialization
"""
from os.path import abspath, join, dirname
import logging
from rich.logging import RichHandler

import toml

FORMAT = '%(asctime)s %(message)s'


# Load Config
tools_dir = abspath(dirname(__file__))
config = toml.load(join(tools_dir, 'config.toml'))

# Setup Logging
logging.basicConfig(
    level=logging.DEBUG,
    format=FORMAT,
    datefmt='[%H:%M:%S]',
    handlers=[RichHandler(rich_tracebacks=True), logging.StreamHandler()]
)
logger = logging.getLogger(__name__)

