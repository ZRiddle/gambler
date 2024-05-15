import typer
from logging import getLogger
from utils.logging import setup_logging

from .commands.auth import app as auth_app
from .commands.bet import app as bet_app
from .commands.clean import app as clean_app
from .commands.config import app as config_app
from .commands.database import app as db_app
from .commands.scrape import app as scrape_app
from .commands.stats import app as stats_app
from .commands.sync import app as sync_app


app = typer.Typer(name='gmbl', rich_markup_mode='rich')

setup_logging()
logger = getLogger(__name__)


app.add_typer(auth_app, name='auth')
app.add_typer(config_app, name='config')
app.add_typer(clean_app, name='clean')
app.add_typer(db_app, name='db')
app.add_typer(bet_app, name='run')
app.add_typer(scrape_app, name='scrape')
app.add_typer(stats_app, name='stats')
app.add_typer(sync_app, name='sync')
