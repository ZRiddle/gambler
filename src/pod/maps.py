from typing import Dict

from src import betonline, betus, bovada, everygame, betwhale, nitro
import src.betonline.txn_history
import src.betwhale.txn_history
import src.bovada.txn_history
import src.everygame.txn_history
import src.nitro.txn_history
import src.betonline.scrape
# import src.betus.scrape
import src.betwhale.scrape
import src.bovada.scrape
import src.everygame.scrape
import src.nitro.scrape
from src.bovada import bet as bovada_bet
from src.betonline import bet as betonline_bet
from src.betwhale import bet as betwhale_bet
from src.nitro import bet as nitro_bet
from src.everygame import bet as everygame_bet
from src.betus import bet as betus_bet


SITE_SYNC_FCN: Dict[str, callable] = {
    bovada.SITE_NAME.lower(): bovada.txn_history.update_bets_from_txns,
    everygame.SITE_NAME.lower(): everygame.txn_history.update_bets_from_txns,
    betonline.SITE_NAME.lower(): betonline.txn_history.update_bets_from_txns,
    betwhale.SITE_NAME.lower(): betwhale.txn_history.update_bets_from_txns,
    # nitro.SITE_NAME.lower(): nitro.txn_history.update_bets_from_txns,
}

SITE_SCRAPE_FCN: Dict[str, callable] = {
    betonline.SITE_NAME.lower(): betonline.scrape.scrape_lines,
    betwhale.SITE_NAME.lower(): betwhale.scrape.scrape_games,
    bovada.SITE_NAME.lower(): bovada.scrape.scrape_lines,
    everygame.SITE_NAME.lower(): everygame.scrape.scrape_lines,
    # betus.SITE_NAME.lower(): betus.scrape.scrape_lines,
    nitro.SITE_NAME.lower(): nitro.scrape.scrape_games,

}

BET_FCN_BY_BOOK = {
    bovada.SITE_NAME.lower(): bovada_bet.place_bet,
    betonline.SITE_NAME.lower(): betonline_bet.place_bet,
    betwhale.SITE_NAME.lower(): betwhale_bet.place_bet,
    everygame.SITE_NAME.lower(): everygame_bet.place_bet,
    betus.SITE_NAME.lower(): betus_bet.place_bet,
    # nitro.SITE_NAME.lower(): nitro_bet.place_bet,
}

FIND_LINES_FCN_BY_BOOK = {
    bovada.SITE_NAME.lower(): bovada.scrape.find_event_lines,
    betonline.SITE_NAME.lower(): betonline.scrape.find_event_lines,
    betwhale.SITE_NAME.lower(): betwhale.scrape.find_event_lines,
    everygame.SITE_NAME.lower(): everygame.scrape.find_event_lines,
    # betus.SITE_NAME.lower(): betus.scrape.find_event_lines,
    # nitro.SITE_NAME.lower(): nitro.scrape.find_event_lines,
}

MAX_BET_AMOUNT_FCN_BY_BOOK = {
    bovada.SITE_NAME.lower(): bovada_bet.get_max_bet_amount,
    betonline.SITE_NAME.lower(): betonline_bet.get_max_bet_amount,
    betwhale.SITE_NAME.lower(): betwhale_bet.get_max_bet_amount,
    everygame.SITE_NAME.lower(): everygame_bet.get_max_bet_amount,
    # nitro.SITE_NAME.lower(): nitro_bet.get_max_bet_amount,
}

SITE_AUTH_FCN = {
    bovada.SITE_NAME.lower(): bovada.refresh_auth_if_bad,
    betonline.SITE_NAME.lower(): betonline.refresh_auth_if_bad,
    betwhale.SITE_NAME.lower(): betwhale.refresh_auth_if_bad,
    everygame.SITE_NAME.lower(): everygame.refresh_auth_if_bad,
    # nitro.SITE_NAME.lower(): nitro.refresh_auth_if_bad,
}

BALANCE_FCN_BY_BOOK = {
    bovada.SITE_NAME.lower(): bovada.get_balance,
    betonline.SITE_NAME.lower(): betonline.get_balance,
    betwhale.SITE_NAME.lower(): betwhale.get_balance,
    everygame.SITE_NAME.lower(): everygame.get_balance,
    # nitro.SITE_NAME.lower(): nitro.get_balance,
}
