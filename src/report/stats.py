from src.bet.utils import bold, green
from src.db import get_session, Bet
from src.report import logger


def dollar_str(value: float) -> str:
    """Format a number as a dollar amount."""
    if value >= 0:
        return ' ${:4,.0f}'.format(value)
    else:
        return '-${:4,.0f}'.format(abs(value))


def print_bet_stats():
    """"""
    with get_session() as session:
        bets = Bet.get_scored_bets(session)

        open_bets = Bet.get_open_bets(session)
        n_open_bets = len(open_bets)
        open_risked = sum(b.bet_amount for b in open_bets)
        sep = "-"*49
        header = "Book\t\t#Bets\tRisked\t Profit\t  EV"
        logger.info(sep)
        logger.info(header)
        logger.info(sep)
        logger.info(
            f"Open Bets\t"
            f"{n_open_bets:4.0f}\t"
            f"{dollar_str(open_risked)}\t"
        )
        for book_id in set(b.book_id for b in bets):
            book_bets = [b for b in bets if b.book_id == book_id]
            n_bets = len(book_bets)
            risked = sum(b.bet_amount for b in book_bets)
            won = sum(b.to_win + b.bet_amount for b in book_bets if b.is_winner)
            logger.info(
                f"{book_bets[0].book.name}   \t"
                f"{n_bets:4,.0f}\t"
                f"{dollar_str(risked)}\t"
                f" {dollar_str(won - risked)}\t"
                f" {(won - risked) / risked:6.1%}"
            )
        n_bets = len(bets)
        risked = sum(b.bet_amount for b in bets)
        won = sum(b.to_win + b.bet_amount for b in bets if b.is_winner)
        logger.info(bold(green(
            f"Overall  \t"
            f"{n_bets:4,.0f}\t"
            f"{dollar_str(risked)}\t"
            f" {dollar_str(won - risked)}\t"
            f"{(won - risked)/risked:6.1%}"
        )))
        logger.info(sep)
