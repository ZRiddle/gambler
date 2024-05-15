import typer
from tools.report.stats import print_bet_stats, print_daily_bet_stats

app = typer.Typer()

@app.command()
def stats(daily: bool = typer.Option(False, "--daily", "-d", is_flag=True),
              n_pages: int = typer.Option(1, "--n-pages", "-n")):
    """Generate betting statistics."""
    if daily:
        return print_daily_bet_stats(n_pages)
    return print_bet_stats()
