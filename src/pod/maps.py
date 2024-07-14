from typing import Dict

from src import global_config as conf
from src.book import bovada, everygame, betonline, betwhale, betus, sbetting, nitro
import src.book.betonline.txn_history
import src.book.betwhale.txn_history
import src.book.nitro.txn_history
import src.book.bovada.txn_history
import src.book.sbetting.txn_history
import src.book.betonline.scrape
import src.book.betus.scrape
import src.book.bovada.scrape
import src.book.everygame.scrape
import src.book.nitro.scrape
import src.book.sbetting.scrape
from src.book.bovada import bet as bovada_bet
from src.book.betonline import bet as betonline_bet
from src.book.betwhale import bet as betwhale_bet
from src.book.everygame import bet as everygame_bet
from src.book.betus import bet as betus_bet
from src.book.sbetting import bet as sbetting_bet
from src.book.nitro import bet as nitro_bet

# This determines which sites will get run in the main loop
SITE_SCRAPE_FCN: Dict[str, callable] = {}
for is_active, site_name, fcn in [
    (conf.Bovada.IS_ACTIVE, bovada.SITE_NAME.lower(), src.book.bovada.scrape.scrape_lines),
    (conf.BetOnline.IS_ACTIVE, betonline.SITE_NAME.lower(), src.book.betonline.scrape.scrape_lines),
    (conf.BetWhale.IS_ACTIVE, betwhale.SITE_NAME.lower(), src.book.betwhale.scrape.scrape_games),
    (conf.EveryGame.IS_ACTIVE, everygame.SITE_NAME.lower(), src.book.everygame.scrape.scrape_lines),
    (conf.BetUS.IS_ACTIVE, betus.SITE_NAME.lower(), src.book.betus.scrape.scrape_lines),
    (conf.SBetting.IS_ACTIVE, sbetting.SITE_NAME.lower(), src.book.sbetting.scrape.scrape_lines),
    (conf.Nitro.IS_ACTIVE, nitro.SITE_NAME.lower(), src.book.nitro.scrape.scrape_games),
]:
    if is_active:
        SITE_SCRAPE_FCN[site_name] = fcn

SITE_SYNC_FCN: Dict[str, callable] = {
    everygame.SITE_NAME.lower(): src.book.everygame.txn_history.update_bets_from_txns,
    betonline.SITE_NAME.lower(): src.book.betonline.txn_history.update_bets_from_txns,
    betwhale.SITE_NAME.lower(): src.book.betwhale.txn_history.update_bets_from_txns,
    nitro.SITE_NAME.lower(): nitro.txn_history.update_bets_from_txns,
    sbetting.SITE_NAME.lower(): src.book.sbetting.txn_history.update_bets_from_txns,
    bovada.SITE_NAME.lower(): src.book.bovada.txn_history.update_bets_from_txns,
}

BET_FCN_BY_BOOK = {
    sbetting.SITE_NAME.lower(): sbetting_bet.place_bet,
    betonline.SITE_NAME.lower(): betonline_bet.place_bet,
    bovada.SITE_NAME.lower(): bovada_bet.place_bet,
    betwhale.SITE_NAME.lower(): betwhale_bet.place_bet,
    everygame.SITE_NAME.lower(): everygame_bet.place_bet,
    betus.SITE_NAME.lower(): betus_bet.place_bet,
    nitro.SITE_NAME.lower(): nitro_bet.place_bet,
}

BET_FCN_BY_BOOK_ID = {
    1: BET_FCN_BY_BOOK[bovada.SITE_NAME.lower()],
    2: BET_FCN_BY_BOOK[betus.SITE_NAME.lower()],
    3: BET_FCN_BY_BOOK[betonline.SITE_NAME.lower()],
    4: BET_FCN_BY_BOOK[everygame.SITE_NAME.lower()],
    5: BET_FCN_BY_BOOK[nitro.SITE_NAME.lower()],
    6: BET_FCN_BY_BOOK[betwhale.SITE_NAME.lower()],
    7: BET_FCN_BY_BOOK[sbetting.SITE_NAME.lower()],
}

FIND_LINES_FCN_BY_BOOK = {
    betonline.SITE_NAME.lower(): src.book.betonline.scrape.find_event_lines,
    sbetting.SITE_NAME.lower(): src.book.sbetting.scrape.find_event_lines,
    bovada.SITE_NAME.lower(): src.book.bovada.scrape.find_event_lines,
    everygame.SITE_NAME.lower(): src.book.everygame.scrape.find_event_lines,
    betwhale.SITE_NAME.lower(): src.book.betwhale.scrape.find_event_lines,
    # betus.SITE_NAME.lower(): betus.scrape.find_event_lines,
    nitro.SITE_NAME.lower(): nitro.scrape.find_event_lines,
}

MAX_BET_AMOUNT_FCN_BY_BOOK = {
    bovada.SITE_NAME.lower(): bovada_bet.get_max_bet_amount,
    sbetting.SITE_NAME.lower(): sbetting_bet.get_max_bet_amount,
    betonline.SITE_NAME.lower(): betonline_bet.get_max_bet_amount,
    betwhale.SITE_NAME.lower(): betwhale_bet.get_max_bet_amount,
    everygame.SITE_NAME.lower(): everygame_bet.get_max_bet_amount,
    nitro.SITE_NAME.lower(): nitro_bet.get_max_bet_amount,
}

SITE_AUTH_FCN = {
    bovada.SITE_NAME.lower(): bovada.refresh_auth_if_bad,
    betonline.SITE_NAME.lower(): betonline.refresh_auth_if_bad,
    betwhale.SITE_NAME.lower(): betwhale.refresh_auth_if_bad,
    everygame.SITE_NAME.lower(): everygame.refresh_auth_if_bad,
    nitro.SITE_NAME.lower(): nitro.refresh_auth_if_bad,
    sbetting.SITE_NAME.lower(): sbetting.refresh_auth_if_bad,
}

BALANCE_FCN_BY_BOOK = {
    bovada.SITE_NAME.lower(): bovada.get_balance,
    betonline.SITE_NAME.lower(): betonline.get_balance,
    betwhale.SITE_NAME.lower(): betwhale.get_balance,
    everygame.SITE_NAME.lower(): everygame.get_balance,
    nitro.SITE_NAME.lower(): nitro.get_balance,
    sbetting.SITE_NAME.lower(): sbetting.get_balance,
}
