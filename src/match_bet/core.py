import dataclasses as dc
import logging
from typing import Optional, List

from tools import const
from tools.utils import odds
from tools.bet.utils import green, yellow
from tools.db import Line

# Setup Logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)


formatter = logging.Formatter(
    '%(asctime)s \x1b[96m[MatchBet]\x1b[0m %(message)s',
    datefmt='[%H:%M:%S]'
)

stream_handler = logging.StreamHandler()
stream_handler.setLevel(logging.DEBUG)
stream_handler.setFormatter(formatter)
logger.addHandler(stream_handler)


@dc.dataclass
class MatchPair:
    line1: Line
    line2: Line
    profit: Optional[float] = None
    perc1: float = None
    perc2: float = None

    def __post_init__(self):
        self.profit = odds.compute_match_bet(self.line1.last_odds, self.line2.last_odds)
        p1 = odds.american_to_perc(self.line1.last_odds)
        p2 = odds.american_to_perc(self.line2.last_odds)
        self.perc1 = p1 / (p1 + p2)
        self.perc2 = p2 / (p1 + p2)

    def log(self):
        lines = self.__repr__().split("\n")
        for line in lines[1:]:
            logger.info(f"\t{line}")

    def get_bet_amounts(self, mult: float = 100.0):
        if self.profit < 0.01:
            mult = 50
        if self.perc2 > self.perc1:
            perc_row1 = self.perc1/self.perc2
            perc_row2 = 1
        else:
            perc_row1 = 1
            perc_row2 = self.perc2/self.perc1
        return round(perc_row1*mult, 2), round(perc_row2*mult, 2)

    def __repr__(self):
        value_str1 = value_str2 = ""
        # if self.line1.value_float:
        value_str1 = f"{self.line1.value_float:5.2f}\t"
        # if self.line2.value_float:
        value_str2 = f"{self.line2.value_float:5.2f}\t"
        # Always bet $100 on the larger line
        if self.perc2 > self.perc1:
            perc_row1 = self.perc1/self.perc2
            perc_row2 = 1
        else:
            perc_row1 = 1
            perc_row2 = self.perc2/self.perc1
        if self.profit > 0:
            profit_str = green(f"+{self.profit * 100:.1f}% (+{self.profit * 100:.1f}%)")
        else:
            profit_str = yellow(f"{self.profit * 100:.1f}% ({self.profit * 100:.1f}%)")
        return (
            f"{self.line1.event.sport.name} - {self.line1.event.league}\n"
            f"{self.line1.event.start_date} | {self.line1.event.name} | {self.line1.market} - {self.line1.period}  | "
            f"{profit_str}\n"
            f"{self.line1.book.name:<10}{value_str1}{self.line1.last_odds:4.0f}\t"
            f"{self.line1.name:>10}\t${perc_row1*100.00:.2f}\t{self.line1.get_event_link()}\n"
            f"{self.line2.book.name:<10}{value_str2}{self.line2.last_odds:4.0f}\t"
            f"{self.line2.name:>10}\t${perc_row2*100:.2f}\t{self.line2.get_event_link()}"
        )


def get_matches(line_list1: List[Line], line_list2: List[Line]) -> (List[MatchPair], List[Line]):
    """Get matches between two lists of lines."""
    if not line_list1 or not line_list2:
        return [], line_list1 + line_list2
    # Make a copy of the lines, so we can pop them out
    lines1 = [x for x in line_list1]
    lines2 = [x for x in line_list2]
    matches = []
    no_matches = []
    while len(lines1) > 0:
        line1 = lines1.pop(0)
        match_found = False
        for i in range(len(lines2)):
            line2 = lines2[i]
            if is_match_pair(line1, line2):
                # If match then pop it out
                line2 = lines2.pop(i)
                new_match = MatchPair(line1, line2)
                match_found = True
                matches.append(new_match)
                break
        if not match_found:
            no_matches.append(line1)
    no_matches.extend(lines2)  # Add remaining unmatched lines from lines2
    return matches, no_matches


def is_match_pair(line1: Line, line2: Line) -> bool:
    """Check if two lines are a match pair."""
    # TODO - I think this is fixed now - verify
    # # Ignore Bovada-Hockey-Total-Under
    # # They always allow +1 from the shootout (even in euro games), which is not standard
    # if line1.event.sport_id == 4 and line1.market == const.Market.TOTAL and line1.event.league != "NHL":
    #     if line1.book_id == 1 and line1.name == "Under":
    #         return False
    #
    # if line2.event.sport_id == 4 and line2.market == const.Market.TOTAL and line1.event.league != "NHL":
    #     if line2.book_id == 1 and line2.name == "Under":
    #         return False

    # Non-arb markets
    if line1.market in [
        const.Market.TO_WIN_BOTH_HALVES,
        const.Market.CLEAN_SHEET,
        const.Market.HATTRICK,
    ]:
        return False
    # Handle Double Chance + MoneyLines
    if (
        line1.period == line2.period and
        (
            line1.market == const.Market.DOUBLE_CHANCE and line2.market == const.Market.MONEYLINE
            or line2.market == const.Market.DOUBLE_CHANCE and line1.market == const.Market.MONEYLINE
        )
    ):
        return _handle_double_chance(line1, line2)

    if line1.market != const.Market.TOTAL and (line1.has_draw_line or line2.has_draw_line):
        # Ignore Draw lines for non-TOTAL markets
        return False
    if (
        line1.market == line2.market
        and line1.period == line2.period
        and line1.name != line2.name
        and line1.name != "No Goal"
        and line2.name != "No Goal"
        and (
            (line1.market == const.Market.MONEYLINE) or
            (line1.market == const.Market.TOTAL and line2.value_float == line1.value_float) or
            (
                # If Spread
                "Spread" in line1.market
                and line2.value_float != line1.value_float
                and abs(line2.value_float) == abs(line1.value_float)
            ) or
            (
                "Spread" not in line1.market
                and line2.value_float == line1.value_float
            )
        )
    ):
        return True
    return False


def _handle_double_chance(line1: Line, line2: Line) -> bool:
    """Handle Double Chance + MoneyLines."""
    if line1.market == const.Market.DOUBLE_CHANCE:
        dc_line = line1
        ml_line = line2
    else:
        dc_line = line2
        ml_line = line1
    # if not ml_line.has_draw_line:
    #     logger.info(f"ML line doesn't have draw?? Skipping Double Chance + MoneyLine: {dc_line} | {ml_line}")
    #     return False
    dc_names = dc_line.name.split(" or ")
    return ml_line.name not in dc_names
