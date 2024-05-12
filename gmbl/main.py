import typer
from auth import app as auth_app
from bet import app as bet_app
from clean import app as clean_app
from config import app as config_app
from database import app as db_app
from scrape import app as scrape_app
from stats import app as stats_app
from sync import app as sync_app


app = typer.Typer()
app.add_typer(auth_app, name="auth")
app.add_typer(bet_app, name="run")
app.add_typer(clean_app, name="clean")
app.add_typer(sync_app, name="sync")
app.add_typer(stats_app, name="report")
app.add_typer(scrape_app, name="scrape")
app.add_typer(db_app, name="db")

if __name__ == "__main__":
    app()
