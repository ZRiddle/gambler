import typer
from tools.db.cleanup import find_similar_teams

app = typer.Typer()

@app.command()
def clean(sport_id: int = typer.Option(1, "--sport-id", "-s", help="Sport ID to look for similar names.")):
    """Clean up similar team names."""
    find_similar_teams(sport_id=sport_id)
