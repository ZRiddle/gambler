import datetime as dt
import json
import os
import time

import pandas as pd
import sqlalchemy as sqla

from rich import box
from rich.table import Table
from rich.console import Console

from src import global_config as conf
from src.book.nitro.core import get_mbtc_price
from src.bet.utils import bold, green, red
from src.db import get_session, Bet
from src.pod import maps
from src.report import logger

from rich import logging
from rich.table import Table
from rich.console import Console


PROFIT_HISTORY_FILE = "../../data/profit_history.json"


DAILY_QUERY = """

select date(b.created_at) as 'date',
       count(1) num_bets,
    --sum(case when is_winner then 1 else 0 end) num_wins,
    sum(bet_amount) total_bet_amount,
    sum(win_amount - bet_amount) net_profit,
    sum(win_amount - b.bet_amount)/sum(b.bet_amount) roi
from bet b left join book bk on b.book_id = bk.id
where status = 'SUCCESS'
    and is_winner is not null
group by 1
order by 1
;

"""

HOURLY_QUERY = DAILY_QUERY.replace(
    "select date(b.created_at) as 'date',",
    "select bk.name, strftime('%Y-%m-%dT%H:00:00', b.created_at) as 'date',"
).replace(
    "group by 1", "group by 1, 2"
).replace(
    "order by 1", "order by 1, 2"
)

_BOOK_NAME_LOOKUP = {
    1: "Bovada",
    2: "BetUS",
    3: "BetOnline",
    4: "EveryGame",
    5: "Nitro",
    6: "BetWhale",
    7: "SBetting",
}


def load_profit_history():
    try:
        # Load file relative to this file
        with open(os.path.join(os.path.dirname(__file__), PROFIT_HISTORY_FILE), "r") as f:
            return json.load(f)
    except FileNotFoundError:
        logger.error(f"Profit history file not found: {PROFIT_HISTORY_FILE}")
        return {}


def save_profit_history(data: dict):
    with open(os.path.join(os.path.dirname(__file__), PROFIT_HISTORY_FILE), "w") as f:
        json.dump(data, f, indent=2)


def dollar_str(value: float, n: int = 4) -> str:
    """Format a number as a dollar amount."""
    if not isinstance(value, (int, float)):
        return str(value)
    if abs(value) > 10000:
        if abs(value) > 1000000:
            base = '${:' + str(n-1) + '.2f}'
            return base.format(value/1000000) + "M"
        if abs(value) < 100000:
            base = '${:' + str(n-1) + '.1f}'
            if value >= 0:
                return " " + base.format(value/1000) + "k"
            else:
                return "-" + base.format(abs(value)/1000) + "k"
        base = '${:' + str(n-1) + '.0f}'
        return " " + base.format(value/1000) + "k"
    base = '${:' + str(n) + '.0f}'
    if value >= 0:
        return " " + base.format(value)
    else:
        return "-" + base.format(abs(value))


def get_book_balance(
    book_name: str,
    return_rollover_amount: bool = False,
    account_id: int = 0,
) -> float:
    fcn = maps.BALANCE_FCN_BY_BOOK[book_name.lower()]
    return fcn(return_rollover_amount=return_rollover_amount, account_id=account_id)

def bet_table() -> Table:
    table = Table(
        title="Bet Stats",
        show_header=True,
        header_style="bold magenta"
    )
    table.add_column("Book", style="dim", width=12)
    table.add_column("Bets", style="dim", width=5)
    table.add_column("Risked", style="dim", width=10)
    table.add_column("Profit", style="dim", width=10)
    table.add_column("EV", style="dim", width=10)
    table.add_column("Open", style="dim", width=5)
    table.add_column("Risked", style="dim", width=10)
    table.add_column("RollOver", style="dim", width=10)
    table.add_column("NetDep", style="dim", width=10)
    table.add_column("Balance", style="dim", width=10)
    table.add_column("Free", style="dim", width=10)
    table.add_column("Profit", style="dim", width=10)

    table.add_row("BetNow", "12", "$1,000", "$100", "10%", "2", "$200", "$100", "$1,000", "$100", "$100")
    return table


def print_bet_stats():
    """ 
    Print the bet stats. 
    """
    profit_history = load_profit_history()
    with get_session() as session:
        table = Table(
            title=f"Bet Stats {dt.datetime.now().isoformat()}",
            show_header=True,
            header_style="bold magenta",
            box=box.DOUBLE_EDGE,
            title_justify="center",
        )
        table.add_column("Book", style="cyan", width=12)
        table.add_column("Bets", style="dim", width=6)
        table.add_column("Risked", style="dim", width=10)
        table.add_column("Profit", style="dim", width=10)
        table.add_column("EV", style="dim", width=10)
        table.add_column("Open", style="dim", width=5)
        table.add_column("Risked", style="cyan", width=10)
        table.add_column("RollOver", style="dim", width=10)
        table.add_column("NetDep", style="dim", width=10)
        table.add_column("Balance", style="cyan", width=10)
        table.add_column("Free", style="dim", width=10)
        table.add_column("Profit", style="bold green", width=10)
        # TODO - change back to total_deposits
        #  and add on withdraws for profit calc
        net_deposit = (
            sum([sum(x) for x in conf.BOOK_DEPOSITS.values()])
        )
        net_withdraw = (
            sum([sum(x) for x in conf.BOOK_WITHDRAWS.values()])
        )
        total_balance = 0
        total_rollover = 0
        total_free = 0

        bets = Bet.get_scored_bets(session)
        open_bets = Bet.get_open_bets(session)

        all_books = set(b.book_id for b in bets)
        if conf.Nitro.IS_ACTIVE:
            all_books.add(5)
        for book_id in all_books:
            book_name = _BOOK_NAME_LOOKUP[book_id]
            all_book_bets = [b for b in bets if b.book_id == book_id]
            all_book_open_bets = [b for b in open_bets if b.book_id == book_id]
            accounts = [0, conf.Bovada.ACCOUNT_ID]
            for account in accounts:
                book_acc_name = book_name
                book_bets = [b for b in all_book_bets if b.account_id == account]
                book_open_bets = [b for b in all_book_open_bets if b.account_id == account]
                free_balance = get_book_balance(book_name.lower(), account_id=account)
                rollover_amount = get_book_balance(
                    book_name.lower(), return_rollover_amount=True, account_id=account
                )

                deposits = sum(
                    conf.BOOK_DEPOSITS.get(book_acc_name.lower(), conf.BOOK_DEPOSITS.get(book_name.lower(), [0]))
                )
                withdraws = sum(
                    conf.BOOK_WITHDRAWS.get(book_acc_name.lower(), conf.BOOK_WITHDRAWS.get(book_name.lower(), [0]))
                )

                # Handle Bovada multi-account
                if book_id == 1:
                    if account == conf.Bovada.ACCOUNT_ID:
                        book_acc_name = book_name + '-' + str(account)
                        # initial_deposit = conf.BOOK_BASE_DEPOSITS.get(book_acc_name.lower())
                        deposits = sum(
                            conf.BOOK_DEPOSITS.get(book_acc_name.lower())
                        )
                        withdraws = sum(
                            conf.BOOK_WITHDRAWS.get(book_acc_name.lower())
                        )
                    else:
                        book_bets = [b for b in all_book_bets if b.account_id < conf.Bovada.ACCOUNT_ID]
                        book_open_bets = [b for b in all_book_open_bets if b.account_id < conf.Bovada.ACCOUNT_ID]
                        free_balance = 0
                        rollover_amount = 0
                        # initial_deposit = 0
                        deposits = withdraws = 0
                        for ii in range(conf.Bovada.ACCOUNT_ID):
                            # initial_deposit += (
                            #     conf.BOOK_BASE_DEPOSITS.get(
                            #         book_acc_name.lower(), conf.BOOK_BASE_DEPOSITS.get(book_name.lower() + f"-{ii}", 1)
                            #     )
                            # )
                            deposits += sum(
                                conf.BOOK_DEPOSITS.get(
                                    book_acc_name.lower(), conf.BOOK_DEPOSITS.get(book_name.lower() + f"-{ii}", [0])
                                )
                            )
                            withdraws += sum(
                                conf.BOOK_WITHDRAWS.get(
                                    book_acc_name.lower(), conf.BOOK_WITHDRAWS.get(book_name.lower() + f"-{ii}", [0])
                                )
                            )

                if not book_bets and not book_open_bets:
                    continue

                n_bets = len(book_bets)
                risked = sum(b.bet_amount for b in book_bets) + 0.001
                won = sum(b.win_amount for b in book_bets) + 0.001
                n_open_bets = len(book_open_bets)
                open_risked = sum(b.bet_amount for b in book_open_bets)
                if open_risked == 0 and free_balance == 0:
                    continue
                if book_id == 5:
                    # Multiply by BTC price
                    risked = risked * get_mbtc_price()
                    won = won * get_mbtc_price()
                    open_risked = open_risked * get_mbtc_price()

                profit = free_balance + open_risked
                total_balance += profit
                total_rollover += rollover_amount
                total_free += free_balance

                table.add_row(
                    f"{book_acc_name:<12}",
                    f"{n_bets:5,.0f}", dollar_str(risked, 5),
                    dollar_str(won - risked,5),
                    f"{(won - risked) / (risked+1):6.1%}",
                    f"{n_open_bets:3,.0f}",
                    dollar_str(open_risked, 5),
                    dollar_str(rollover_amount, 5),
                    dollar_str(deposits - withdraws),
                    dollar_str(free_balance + open_risked, 5),
                    dollar_str(free_balance, 5),
                    f"[bold]{dollar_str(profit - deposits + withdraws, 5)}[/bold]",
                )
        n_bets = len(bets)
        risked = sum(b.bet_amount for b in bets)
        won = sum(b.win_amount for b in bets)
        n_open_bets = len(open_bets)
        open_risked = sum(b.bet_amount for b in open_bets)
        table.add_section()
        table.add_row(
            "Overall",
            f"{n_bets:5,.0f}",
            dollar_str(risked, 5),
            dollar_str(won - risked, 5),
            f"{(won - risked) / (risked+1):6.1%}",
            f"{n_open_bets:3,.0f}", dollar_str(open_risked, 5),
            dollar_str(total_rollover, 5),
            dollar_str(net_deposit - net_withdraw),
            dollar_str(total_balance, 5),
            dollar_str(total_free, 5),
            dollar_str(total_balance - net_deposit + net_withdraw, 5),
            style="bold",
            end_section=True,
        )

        console = Console()
        console.print(table, markup=True)
        profit_history[dt.datetime.utcnow().isoformat()[:10]] = round(total_balance - net_deposit + net_withdraw, 2)
        save_profit_history(profit_history)


def _print_bet_stats():
    """"""
    profit_history = load_profit_history()
    with get_session() as session:
        table.add_column("Book", style="dim", width=12)
        table.add_column("Bets", style="dim", width=5)
        table.add_column("Risked", style="dim", width=10)
        table.add_column("Profit", style="dim", width=10)
        table.add_column("EV", style="dim", width=10)
        table.add_column("Open", style="dim", width=5)
        table.add_column("Risked", style="dim", width=10)
        table.add_column("RollOver", style="dim", width=10)
        table.add_column("NetDep", style="dim", width=10)
        table.add_column("Balance", style="dim", width=10)
        table.add_column("Free", style="dim", width=10)
        table.add_column("Profit", style="dim", width=10)
        # TODO - change back to total_deposits
        #  and add on withdraws for profit calc
        net_deposit = (
            sum([sum(x) for x in conf.BOOK_DEPOSITS.values()])
        )
        net_withdraw = (
            sum([sum(x) for x in conf.BOOK_WITHDRAWS.values()])
        )
        total_balance = 0
        total_rollover = 0
        total_free = 0

        bets = Bet.get_scored_bets(session)
        open_bets = Bet.get_open_bets(session)

        all_books = set(b.book_id for b in bets)
        if conf.Nitro.IS_ACTIVE:
            all_books.add(5)
        for book_id in all_books:
            book_name = _BOOK_NAME_LOOKUP[book_id]
            all_book_bets = [b for b in bets if b.book_id == book_id]
            all_book_open_bets = [b for b in open_bets if b.book_id == book_id]
            accounts = [0, conf.Bovada.ACCOUNT_ID]
            for account in accounts:
                book_acc_name = book_name
                book_bets = [b for b in all_book_bets if b.account_id == account]
                book_open_bets = [b for b in all_book_open_bets if b.account_id == account]
                free_balance = get_book_balance(book_name.lower(), account_id=account)
                rollover_amount = get_book_balance(
                    book_name.lower(), return_rollover_amount=True, account_id=account
                )

                deposits = sum(
                    conf.BOOK_DEPOSITS.get(book_acc_name.lower(), conf.BOOK_DEPOSITS.get(book_name.lower(), [0]))
                )
                withdraws = sum(
                    conf.BOOK_WITHDRAWS.get(book_acc_name.lower(), conf.BOOK_WITHDRAWS.get(book_name.lower(), [0]))
                )

                # Handle Bovada multi-account
                if book_id == 1:
                    if account == conf.Bovada.ACCOUNT_ID:
                        book_acc_name = book_name + '-' + str(account)
                        # initial_deposit = conf.BOOK_BASE_DEPOSITS.get(book_acc_name.lower())
                        deposits = sum(
                            conf.BOOK_DEPOSITS.get(book_acc_name.lower())
                        )
                        withdraws = sum(
                            conf.BOOK_WITHDRAWS.get(book_acc_name.lower())
                        )
                    else:
                        book_bets = [b for b in all_book_bets if b.account_id < conf.Bovada.ACCOUNT_ID]
                        book_open_bets = [b for b in all_book_open_bets if b.account_id < conf.Bovada.ACCOUNT_ID]
                        free_balance = 0
                        rollover_amount = 0
                        # initial_deposit = 0
                        deposits = withdraws = 0
                        for ii in range(conf.Bovada.ACCOUNT_ID):
                            # initial_deposit += (
                            #     conf.BOOK_BASE_DEPOSITS.get(
                            #         book_acc_name.lower(), conf.BOOK_BASE_DEPOSITS.get(book_name.lower() + f"-{ii}", 1)
                            #     )
                            # )
                            deposits += sum(
                                conf.BOOK_DEPOSITS.get(
                                    book_acc_name.lower(), conf.BOOK_DEPOSITS.get(book_name.lower() + f"-{ii}", [0])
                                )
                            )
                            withdraws += sum(
                                conf.BOOK_WITHDRAWS.get(
                                    book_acc_name.lower(), conf.BOOK_WITHDRAWS.get(book_name.lower() + f"-{ii}", [0])
                                )
                            )

                if not book_bets and not book_open_bets:
                    continue
                n_bets = len(book_bets)
                risked = sum(b.bet_amount for b in book_bets) + 0.001
                won = sum(b.win_amount for b in book_bets) + 0.001
                n_open_bets = len(book_open_bets)
                open_risked = sum(b.bet_amount for b in book_open_bets)
                if book_id == 5:
                    # Multiply by BTC price
                    risked = risked * get_mbtc_price()
                    won = won * get_mbtc_price()
                    open_risked = open_risked * get_mbtc_price()

                profit = free_balance + open_risked
                total_balance += profit
                total_rollover += rollover_amount
                total_free += free_balance

                table.add_row(f"{book_acc_name:<12}", f"{n_bets:5,.0f}", dollar_str(risked, 5), dollar_str(won - risked,5), 
                                f"{(won - risked) / (risked+1):6.1%}", f"{n_open_bets:3,.0f}", dollar_str(open_risked, 5),
                                dollar_str(rollover_amount, 5), dollar_str(deposits - withdraws), dollar_str(free_balance + open_risked, 5),
                                dollar_str(free_balance, 5), dollar_str(profit - deposits + withdraws, 5))

        n_bets = len(bets)
        risked = sum(b.bet_amount for b in bets)
        won = sum(b.win_amount for b in bets)
        n_open_bets = len(open_bets)
        open_risked = sum(b.bet_amount for b in open_bets)

        table.add_row("Overall", f"{n_bets:5,.0f}", dollar_str(risked, 5), dollar_str(won - risked, 5),
                        f"{(won - risked) / (risked+1):6.1%}", f"{n_open_bets:3,.0f}", dollar_str(open_risked, 5),
                        dollar_str(total_rollover, 5), dollar_str(net_deposit - net_withdraw),
                        dollar_str(total_balance, 5), dollar_str(total_free, 5), dollar_str(total_balance - net_deposit + net_withdraw, 5))
        
        console = Console()
        console.print(table, markup=True)
        profit_history[dt.datetime.utcnow().isoformat()[:10]] = round(total_balance - net_deposit + net_withdraw, 2)
        save_profit_history(profit_history)
        

def print_daily_bet_stats(last_n_days: int = 10):
    sep = "≡"*78
    header = "Date\t    ‖  Bets\t Risked\t  Profit    EV\t ‖ Cumulative  ROI    Profit"
    profit_history = load_profit_history()

    with get_session() as session:
        data = session.execute(sqla.text(DAILY_QUERY)).all()
        profit_cml = risked_cml = 0

        logger.info(sep)
        logger.info(header)
        logger.info(sep)
        for row in data:
            profit_cml += row[3]
            risked_cml += row[2]
            color_fn = green if row[4] > 0 else red
            color_fn_cml = green if profit_cml > 0 else red
            if row[0] > (dt.datetime.utcnow().date() - dt.timedelta(days=last_n_days)).strftime("%Y-%m-%d"):
                profit_hist = profit_history.get(row[0], "")
                logger.info(
                    f"{row[0]}   ‖ " +
                    color_fn(
                        f"{row[1]:5,.0f}\t"
                        f"{dollar_str(row[2], 5)}\t"
                        f" {dollar_str(row[3])}\t"
                        f" {row[4]:6.1%}\t"
                    ) + " ‖ " +
                    color_fn_cml(
                        f" {dollar_str(profit_cml, 5)}"
                        f"  {profit_cml/risked_cml:6.1%} "
                        f" {dollar_str(profit_hist, 5)}"
                    )
                )
        logger.info(sep)


def plot_bet_stats(last_n_days: int = 3):
    from uniplot import plot
    with get_session() as session:
        data = session.execute(sqla.text(HOURLY_QUERY)).all()
    profit_history = load_profit_history()
    df = pd.DataFrame(data)
    df["profit_cml"] = df.net_profit.cumsum()

    # There's a diff because of bonuses. Add this to the cml column
    profit_diff = profit_history[max(profit_history.keys())] - df.profit_cml.iloc[-1]
    df["profit_cml"] += profit_diff

    date_timestamps = [
        time.mktime(dt.datetime.strptime(x, "%Y-%m-%d").timetuple()) for x in df.date
    ]
    plot(
        xs=df.tail(last_n_days).date,
        ys=df.tail(last_n_days).profit_cml,
        lines=True,
        title="P/L Over Time",
        y_unit="$",
        y_max=df.tail(last_n_days).profit_cml.max()+2500,
        y_gridlines=[x*5000 for x in range(20)],
        color=True,
        width=100,
        height=8,
        x_gridlines=date_timestamps[-last_n_days:]
    )


if __name__ == "__main__":
    print_daily_bet_stats()
