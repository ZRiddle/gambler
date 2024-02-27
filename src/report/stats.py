
from src import global_config as conf
from src.bet.utils import bold, green
from src.db import get_session, Bet
from src.pod import maps
from src.report import logger


def dollar_str(value: float, n: int = 4) -> str:
    """Format a number as a dollar amount."""
    base = '${:' + str(n) + '.0f}'
    if value >= 0:
        return " " + base.format(value)
    else:
        return "-" + base.format(abs(value))


def get_book_balance(book_name: str) -> float:
    fcn = maps.BALANCE_FCN_BY_BOOK[book_name.lower()]
    return fcn()


def print_bet_stats():
    """"""
    with get_session() as session:
        sep = "≡"*95
        header = (
            "Book\t\t‖ Bets\t Risked\t  Profit    EV\t"
            "‖ Open\t Risked\t‖ Deps\t   Bal\t Profit\t  ROI"
        )
        # TODO - change back to total_deposits
        #  and add on withdraws for profit calc
        net_deposit = (
            sum([sum(x) for x in conf.BOOK_DEPOSITS.values()])
            - sum([sum(x) for x in conf.BOOK_WITHDRAWS.values()])
        )
        total_balance = 0

        bets = Bet.get_scored_bets(session)
        open_bets = Bet.get_open_bets(session)
        logger.info(sep)
        logger.info(header)
        logger.info(sep)
        for book_id in set(b.book_id for b in bets):
            book_bets = [b for b in bets if b.book_id == book_id]
            book_open_bets = [b for b in open_bets if b.book_id == book_id]
            n_bets = len(book_bets)
            risked = sum(b.bet_amount for b in book_bets)
            won = sum(b.win_amount for b in book_bets)
            n_open_bets = len(book_open_bets)
            open_risked = sum(b.bet_amount for b in book_open_bets)

            deposits = sum(conf.BOOK_DEPOSITS.get(book_bets[0].book.name.lower(), [0]))
            free_balance = get_book_balance(book_bets[0].book.name)
            total_balance += free_balance + open_risked

            logger.info(
                f"{book_bets[0].book.name}   \t‖ "
                f"{n_bets:5,.0f}\t"
                f"{dollar_str(risked, 5)}\t"
                f" {dollar_str(won - risked)}\t"
                f" {(won - risked) / risked:6.1%}\t‖ "
                f"{n_open_bets:4,.0f}\t"
                f"{dollar_str(open_risked)}\t‖"
                f"{dollar_str(deposits)}\t"
                f"{dollar_str(free_balance, 5)}\t"
                f"{dollar_str(free_balance + open_risked - deposits, 4)}\t"
                f"{((free_balance + open_risked) / deposits) - 1:6.1%}"
            )
        n_bets = len(bets)
        risked = sum(b.bet_amount for b in bets)
        won = sum(b.win_amount for b in bets)
        n_open_bets = len(open_bets)
        open_risked = sum(b.bet_amount for b in open_bets)
        logger.info(sep)
        logger.info(bold(green(
            f"Overall  \t‖ "
            f"{n_bets:4,.0f}\t"
            f"{dollar_str(risked, 5)}\t"
            f" {dollar_str(won - risked)}\t"
            f" {(won - risked)/risked:6.1%}\t‖ "
            f"{n_open_bets:4,.0f}\t"
            f"{dollar_str(open_risked)}\t‖"
            f"{dollar_str(net_deposit)}\t"
            f"{dollar_str(total_balance, 5)}\t"
            f"{dollar_str(total_balance - net_deposit, 4)}\t"
            f"{(total_balance / net_deposit) - 1:6.1%}"
        )))
        logger.info(sep)
