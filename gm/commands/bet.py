import typer
from logging import getLogger

from tools.pod import fetch as pod

app = typer.Typer()

@app.command()
def run(no_bet: bool = typer.Option(False, "--no-bet", "-b", is_flag=True)):
    """Run the main loop with or without betting."""
    pod.run(place_bets=not no_bet)
