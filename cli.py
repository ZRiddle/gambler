"""Cli entry point for everything."""
from typing import Dict

import click

from src.bet import betus


_SITE_MAPPING: Dict[str, callable] = {
    "betus": betus.place_bet
}


@click.group("main")
def main():
    """Cli entry-point"""


@main.command()
@click.option("-s", "--site", required=True, help="The site where the bet will be placed.")
@click.option("-u", "--url", required=True, help="URL of the game.")
@click.option("-m", "--market", required=True, help="Name of the market.")
@click.option("-l", "--line-name", required=True, help="Name of the betting line.")
@click.option("-o", "--line-odds", required=True, help="Odds of the betting line.")
@click.option("-v", "--line-value", type=str, default="", help="Value of the betting line.")
@click.option("-a", "--bet-amount", type=float, default=5.0, help="Amount to bet (default is 5.0).")
@click.option("--no-prompt", is_flag=True, help="Disable prompts for confirmation.")
def bet(
    site: str,
    url: str,
    market: str,
    line_name: str,
    line_odds: str,
    line_value: str,
    bet_amount: float = 5.0,
    no_prompt: bool = False,
):
    bet_fcn = get_site_fcn(site)
    bet_fcn(url, market, line_name, line_odds, line_value, bet_amount, no_prompt)


def get_site_fcn(site: str) -> callable:
    fcn = _SITE_MAPPING.get(site.lower())
    if not fcn:
        raise NotImplemented(f"Site {site} not supported yet for automated betting.")
    return fcn


if __name__ == "__main__":
    main()
