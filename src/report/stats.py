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

DAILY_QUERY_BY_BOOK = """
select 
    bk.name,
    date(b.created_at) as 'date',
    count(1) num_bets,
    --sum(case when is_winner then 1 else 0 end) num_wins,
    sum(bet_amount) total_bet_amount,
    sum(win_amount - bet_amount) net_profit,
    sum(win_amount - b.bet_amount)/sum(b.bet_amount) roi
from bet b left join book bk on b.book_id = bk.id
where status = 'SUCCESS'
    and is_winner is not null
group by 1, 2
order by 1, 2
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

_MAX_ACCOUNT_ID_LOOKUP = {
    1: conf.Bovada.ACCOUNT_ID,
    3: conf.BetOnline.ACCOUNT_ID,
    4: conf.EveryGame.ACCOUNT_ID,
    5: conf.Nitro.ACCOUNT_ID,
    6: conf.BetWhale.ACCOUNT_ID,
    7: conf.SBetting.ACCOUNT_ID,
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
        json.dump(data, f, indent=4)


def dollar_str(value: float, n: int = 4, has_negatives: bool = True) -> str:
    """Format a number as a dollar amount."""
    leading = ""
    if has_negatives:
        leading = "-" if value < 0 else " "
    value = abs(value)
    if not isinstance(value, (int, float)):
        return str(value)
    if value > 9500:
        if value > 950000:
            base = leading + '${:' + str(n-1) + '.2f}'
            return base.format(value/1000000) + "M"
        if value < 200000:
            base = '${:' + str(n-1) + '.1f}'
            return leading + base.format(value/1000) + "k"
        base = '${:' + str(n-1) + '.0f}'
        return leading + base.format(value/1000) + "k"
    base = '${:' + str(n) + ',.0f}'
    return leading + base.format(value)


def add_color(value_str: str, value: float) -> str:
    """Print a number with color."""
    if value < 0:
        return red(value_str)
    if value > 0:
        return green(value_str)
    return value_str


async def get_book_balance(
    book_name: str,
    return_rollover_amount: bool = False,
    account_id: int = 0,
) -> float:
    fcn = maps.BALANCE_FCN_BY_BOOK[book_name.lower()]
    return await fcn(return_rollover_amount=return_rollover_amount, account_id=account_id)


async def print_bet_stats():
    """Print the bet stats."""
    profit_history = load_profit_history()
    with get_session() as session:
        big_table = Table(
            title=f"Bet Stats {dt.datetime.now().isoformat()[:-7]}",
            title_style="bold underline magenta",
            show_header=False,
            header_style="bold center magenta",
            box=box.SIMPLE,
            title_justify="center",
        )
        big_table.add_column("Overall")
        big_table.add_column("Open")
        big_table.add_column("$$$")

        overall_table = Table(
            title=":fire: Overall :fire:",
            title_style="bold underline",
            show_header=True,
            header_style="bold magenta",
            box=box.DOUBLE_EDGE,
            title_justify="center",
        )
        overall_table.add_column("Book", style="cyan", width=10)
        overall_table.add_column("Bets", style="dim", width=6)
        overall_table.add_column("Risked", style="dim", width=7)
        overall_table.add_column("Profit", style="dim", width=7)
        overall_table.add_column("EV", style="dim", width=5)

        # Make the title large
        open_table = Table(
            title=":game_die: Open Bets :game_die:",
            title_style="bold underline",
            show_header=True,
            header_style="bold magenta",
            box=box.DOUBLE_EDGE,
            title_justify="center",
        )
        open_table.add_column("Bets", style="dim", width=4)
        open_table.add_column("Risked", style="cyan", width=6)
        open_table.add_column("RollOv", style="dim", width=6)

        money_table = Table(
            title=":money_bag: $$$ :money_bag:",
            title_style="bold underline",
            show_header=True,
            header_style="bold magenta",
            box=box.DOUBLE_EDGE,
            title_justify="center",
        )
        money_table.add_column("NetWith", style="dim", width=7)
        money_table.add_column("Balance", style="cyan", width=7)
        money_table.add_column("Free", style="dim", width=6)
        money_table.add_column("Profit", style="bold green", width=8)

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
        for book_id in all_books:
            if book_id == 5:
                continue
            book_name = _BOOK_NAME_LOOKUP[book_id]
            all_book_bets = [b for b in bets if b.book_id == book_id]
            all_book_open_bets = [b for b in open_bets if b.book_id == book_id]
            accounts = [0, conf.BetWhale.ACCOUNT_ID, conf.Bovada.ACCOUNT_ID]
            for account in accounts:
                if account not in (0, _MAX_ACCOUNT_ID_LOOKUP[book_id]):
                    continue
                book_acc_name = book_name
                book_bets = [b for b in all_book_bets if b.account_id == account]
                book_open_bets = [b for b in all_book_open_bets if b.account_id == account]
                free_balance = rollover_amount = 0
                if account == _MAX_ACCOUNT_ID_LOOKUP[book_id]:
                    free_balance = await get_book_balance(book_name.lower(), account_id=account)
                    rollover_amount = await get_book_balance(
                        book_name.lower(), return_rollover_amount=True, account_id=account
                    )
                    if book_id == 1:
                        free_balance += 9304.53

                deposits = sum(
                    conf.BOOK_DEPOSITS.get(book_acc_name.lower(), conf.BOOK_DEPOSITS.get(book_name.lower(), [0]))
                )
                withdraws = sum(
                    conf.BOOK_WITHDRAWS.get(book_acc_name.lower(), conf.BOOK_WITHDRAWS.get(book_name.lower(), [0]))
                )

                # Handle multi-accounts
                if book_id in (1, 6):
                    if account == _MAX_ACCOUNT_ID_LOOKUP[book_id]:
                        book_acc_name = book_name + '-' + str(account)
                        deposits = sum(
                            conf.BOOK_DEPOSITS.get(book_acc_name.lower())
                        )
                        withdraws = sum(
                            conf.BOOK_WITHDRAWS.get(book_acc_name.lower())
                        )
                    else:
                        book_bets = [b for b in all_book_bets if b.account_id < _MAX_ACCOUNT_ID_LOOKUP[book_id]]
                        book_open_bets = [b for b in all_book_open_bets if b.account_id < _MAX_ACCOUNT_ID_LOOKUP[book_id]]
                        free_balance = 0.01
                        rollover_amount = 0
                        deposits = withdraws = 0
                        for ii in range(_MAX_ACCOUNT_ID_LOOKUP[book_id]):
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

                overall_table.add_row(
                    f"{book_acc_name:<12}",
                    f"{n_bets:6,.0f}",
                    dollar_str(risked, 5, has_negatives=False),
                    dollar_str(won - risked, 5),
                    f"{(won - risked) / (risked+1):5.1%}",
                )
                open_table.add_row(
                    f"{n_open_bets:3,.0f}",
                    dollar_str(open_risked, 5, has_negatives=False),
                    dollar_str(rollover_amount, 5, has_negatives=False),
                )
                money_table.add_row(
                    dollar_str(withdraws - deposits),
                    dollar_str(free_balance + open_risked, 5, has_negatives=False),
                    dollar_str(free_balance, 5, has_negatives=False),
                    f"[bold]{dollar_str(profit - deposits + withdraws, 6)}[/bold]",
                )
        n_bets = len(bets)
        risked = sum(b.bet_amount for b in bets)
        won = sum(b.win_amount for b in bets)
        n_open_bets = len(open_bets)
        open_risked = sum(b.bet_amount for b in open_bets)
        overall_table.add_section()
        open_table.add_section()
        money_table.add_section()
        overall_table.add_row(
            "Overall",
            f"{n_bets:6,.0f}",
            dollar_str(risked, 5, has_negatives=False),
            dollar_str(won - risked, 5),
            f"{(won - risked) / (risked+1):5.1%}",
        )
        open_table.add_row(
            f"{n_open_bets:3,.0f}",
            dollar_str(open_risked, 5, has_negatives=False),
            dollar_str(total_rollover, 5, has_negatives=False),
        )
        money_table.add_row(
            dollar_str(net_withdraw - net_deposit),
            dollar_str(total_balance, 5, has_negatives=False),
            dollar_str(total_free, 5, has_negatives=False),
            dollar_str(total_balance - net_deposit + net_withdraw, 6),
            style="bold",
            end_section=True,
        )
        print()
        big_table.add_row(overall_table, open_table, money_table)
        console = Console()
        console.print(big_table, markup=True)
        profit_history[dt.datetime.utcnow().isoformat()[:10]] = round(total_balance - net_deposit + net_withdraw, 2)
        save_profit_history(profit_history)


async def print_daily_bet_stats(last_n_days: int = 10):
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


def print_daily_bet_stats_by_book(last_n_days: int = 10):
    sep = "≡"*81
    header = "Date\t    ‖  Bovada\tBetOnline\tEveryGame\tBetWhale\tSBetting"

    with get_session() as session:
        data = session.execute(sqla.text(DAILY_QUERY_BY_BOOK)).all()
        df = pd.DataFrame(data)
        grp = df.groupby(["date", "name"])["net_profit"].sum().unstack(level=1)
        grp.fillna(0, inplace=True)
        grp = grp[["Bovada", "BetOnline", "EveryGame", "BetWhale", "SBetting"]]

        logger.info(sep)
        logger.info(header)
        logger.info(sep)
        for idx, row in grp[-last_n_days:].iterrows():
            print_str = f"{row.name}   ‖ "
            for col in row:
                print_str += f"{add_color(dollar_str(col, 5), col)}  \t"
            logger.info(print_str)
        logger.info(sep)
        row = grp[-last_n_days:].sum(axis=0)
        print_str = f"Last {last_n_days:2.0f} Days ‖ "
        for col in row:
            print_str += f"{add_color(dollar_str(col, 5), col)}  \t"
        logger.info(print_str)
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
