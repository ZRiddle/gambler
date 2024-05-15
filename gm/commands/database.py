import typer
from tools import db

app = typer.Typer()

@app.command()
def init():
    """Initialize the database."""
    db.init_db()
    typer.echo("Database initialized successfully.")
