import datetime as dt
from typing import List

from src.utils import odds
from src.bet.utils import green, yellow, magenta
from src.db.core import *

from src.db.bet import Bet
from src.db.book import Book
from src.db.event import Event
from src.db.line import Line
from src.db.sport import Sport
from src.db.team import Team
from src.db.pod_alert import PodAlert
from src import global_config as conf, bet_amount

_LINE_NAME_LEN = 15

_ALL_BOOKS = [
    "Bovada",
    "BetUS",
    "BetOnline",
    "EveryGame",
    "Nitro",
    "BetWhale",
    "SBetting",
    "BetNow",
]

ALL_SPORTS = [
    "Soccer",
    "Tennis",
    "Basketball",
    "Hockey",
    "Volleyball",
    "Handball",
    "Football",
    "MMA",
    "Baseball",
    "Table Tennis",
    "Rugby Union",
    "Boxing",
    "Bowling",
    "Cricket",
    "Darts",
    "Esports",
    "Golf",
    "Snooker",
    "Politics",
    "Aussie Rules",
    "Badminton",
    "Other",
    "Futsal",
    "Floorball",
    "Nascar",
]


def is_value_match(line: Line, alert: PodAlert) -> bool:
    """Check if the line value matches the alert."""
    if line.market == "MoneyLine":
        return True
    # Make sure the sign is the same
    if float(line.value) * float(alert.points) < 0:
        return False
    if conf.ALLOW_PARTIAL_VALUE_MATCH:
        if abs(float(alert.points)) <= 5:
            # Tighter diff for lower totals and spreads (like soccer)
            return abs(abs(float(line.value)) - abs(float(alert.points))) < 0.5
        if abs(float(alert.points)) <= 10:
            # Tighter diff for lower totals and spreads (like soccer)
            return abs(abs(float(line.value)) - abs(float(alert.points))) <= 0.5
        return abs(abs(float(line.value)) - abs(float(alert.points))) < 1
    return abs(abs(float(line.value)) - abs(float(alert.points))) == 0


def is_name_match(name1: str, name2: str) -> bool:
    name1 = name1.lower()
    name2 = name2.lower()
    return (
        name1 == name2
        or name1 in name2
        or name2 in name1
        or all([word in name2 for word in name1.split(" ")])
        or all([word in name1 for word in name2.split(" ")])
    )


def get_matching_lines(
    lines: List[Line],
    alert: PodAlert,
    logger: logging.Logger,
    only_return_profitable: bool = False,
    only_show_good_matches: bool = True,
    print_alert: bool = True,
) -> List[Line]:
    if not lines:
        return []
    mins_until_game = (
        (alert.game_start_timestamp/1000 - dt.datetime.utcnow().replace(tzinfo=dt.timezone.utc).timestamp()) / 60
    )
    price = alert.no_vig_price
    value_txt = "   0"
    if alert.points is not None:
        value_txt = f"{alert.points}"
        if float(alert.points) >= 0:
            value_txt = f"+{alert.points}"
    if price > 0:
        price = f"+{price}"
    alert_log = magenta(
        f"[{alert.market}]  \t{value_txt}\t"
        f"{price} "
        f"| {alert.period.rjust(4)} "
        f"| {alert.outcome.rjust(_LINE_NAME_LEN)} | Starts in {mins_until_game:.1f}m | ${alert.bet_limit:,.0f}"
    )
    alert_logged = False
    if print_alert:
        alert_logged = True
        logger.info(alert_log)
    matching_lines = []
    for line in lines:
        is_match = (
            line.market == alert.market
            and line.period == alert.period
            and is_name_match(line.name, alert.outcome)
            and is_value_match(line, alert)
        )
        value_txt = ""
        if line.value not in [None, ""]:
            plus = ""
            if float(line.value) >= 0:
                plus = "+"
            value_txt = f"\t{plus}{line.value}"
        odds_text = line.last_odds
        if odds_text > 0:
            odds_text = f"+{odds_text}"
        if is_match:
            ev = odds.compute_ev_profit(int(line.last_odds), int(alert.no_vig_price))
            if not alert_logged:
                if print_alert or ev > 0:
                    alert_logged = True
                    logger.info(alert_log)
            if print_alert or ev > 0:
                logger.info(
                    green(
                        f"[{line.market}]  {value_txt}\t{odds_text} "
                        f"| {line.period.rjust(4)} | {line.name.rjust(_LINE_NAME_LEN)} | {ev*100:.1f}%"
                    )
                )
            if only_return_profitable and ev < conf.MIN_PROFIT_PERCENT:
                continue
            if only_return_profitable:
                if bet_amount.MIN_BET_LIMIT_BY_BOOK.get(line.book_id, 0) > alert.bet_limit:
                    continue
                # Filter out low lift/limits
                if alert.bet_limit <= 750 and ev < 0.05:
                    continue
                elif alert.bet_limit <= 1000 and ev < 0.033:
                    continue
                elif alert.bet_limit <= 1250 and ev < 0.025:
                    continue
                elif alert.bet_limit < 2000 and ev < 0.015:
                    continue
                elif alert.bet_limit <= 3500 and ev < 0.01:
                    continue
            matching_lines.append(line)
        elif (
            not only_show_good_matches
            and line.market == alert.market
            and line.period == alert.period
            and is_name_match(line.name, alert.outcome)
        ):
            logger.info(yellow(f"[{line.market}]  {value_txt}\t{odds_text} | {line.period.rjust(4)} | {line.name}"))
    return matching_lines


def init_db():
    Base.metadata.create_all(bind=get_engine())
    with get_session() as session:
        all_sports = [s.name for s in session.query(Sport).all()]
        all_books = [s.name for s in session.query(Book).all()]
        for sp in ALL_SPORTS:
            if sp not in all_sports:
                session.add(Sport(name=sp))
        for bk in _ALL_BOOKS:
            if bk not in all_books:
                session.add(Book(name=bk))

        session.commit()
    logger.info("Initialized db")
