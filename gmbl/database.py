import typer
from src import db

app = typer.Typer()

@app.command()
def init():
    """Initialize the database."""
    db.init_db()
    typer.echo("Database initialized successfully.")
