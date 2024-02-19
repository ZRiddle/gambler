from src.db import get_session, Bet
from src.report import logger


def print_bet_stats():
    """"""
    with get_session() as session:
        bets = Bet.get_scored_bets(session)
        n_bets = len(bets)
        n_wins = sum(1 for b in bets if b.is_winner)
        risked = sum(b.bet_amount for b in bets)
        won = sum(b.to_win + b.bet_amount for b in bets if b.is_winner)

        logger.info(f"Bets scored\t{n_bets:.0f}")
        logger.info(f"Bets won\t\t{n_wins:.0f}")
        logger.info(f"Risked\t\t${risked:.2f}")
        logger.info(f"Net profit\t${won - risked:.2f}")
        logger.info(f"Exp Value\t{(won - risked)/risked:.1%}")
