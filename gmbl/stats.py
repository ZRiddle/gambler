import typer
from src.report import stats

app = typer.Typer()

@app.command()
def stats(daily: bool = typer.Option(False, "--daily", "-d", is_flag=True),
              n_pages: int = typer.Option(1, "--n-pages", "-n")):
    """Generate betting statistics."""
    if daily:
        return stats.print_daily_bet_stats(n_pages)
    return stats.print_bet_stats()
