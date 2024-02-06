from __future__ import annotations
import dataclasses as dc
import datetime as dt
import time
from typing import List, Optional, Union

import grequests

from src.bet import browsers
from src.bet.utils import green
from src.betting_data import BettingData
from src import odds
from src import leagues
from src.websites.bovada import Bovada
from src.websites.betonline import BetOnline
from src.websites.betus import BetUS
from src.websites.everygame import EveryGame
from src.websites.core import SiteBaseClass


@dc.dataclass
class MatchPair:
    row: BettingData
    row_match: BettingData
    site1: Optional[str] = None
    site2: Optional[str] = None
    profit: Optional[float] = None
    profit_norm: Optional[float] = None
    perc1: float = None
    perc2: float = None

    def __post_init__(self):
        profit_mult = 1  # abs(self.row.odds/100)/2.2 + abs(self.row_match.odds/100)/2.2
        self.profit = odds.compute_match_bet(self.row.odds, self.row_match.odds) * profit_mult
        p1 = odds.american_to_perc(self.row.odds)
        p2 = odds.american_to_perc(self.row_match.odds)
        self.perc1 = p1 / (p1 + p2)
        self.perc2 = p2 / (p1 + p2)
        # Profit normed is total amount / min amount*2 because they
        if self.profit < 0:
            self.profit_norm = self.profit * (1 / (min(self.perc1, self.perc2) * 2))
        else:
            self.profit_norm = self.profit

    def __repr__(self):
        value_str1 = value_str2 = ""
        if self.row.value:
            value_str1 = f"{self.row.value:4.1f}\t"
        if self.row_match.value:
            value_str2 = f"{self.row_match.value:4.1f}\t"
        # Always bet $100 on the larger line
        if self.perc2 > self.perc1:
            perc_row1 = self.perc1/self.perc2
            perc_row2 = 1
        else:
            perc_row1 = 1
            perc_row2 = self.perc2/self.perc1
        if self.profit > 0:
            profit_str = green(f"+{self.profit_norm * 100:.1f}% (+{self.profit * 100:.1f}%)")
        else:
            profit_str = f"{self.profit_norm * 100:.1f}% ({self.profit * 100:.1f}%)"
        return (
            f"{self.row.sport} - {self.row.league}\n"
            f"{self.row.start_time} | {self.row.event} | {self.row.market} | "
            f"{profit_str}\n"
            f"{self.site1}   \t{value_str1}{self.row.odds:4.0f}\t"
            f"{self.row.line:>20}\t${perc_row1*100.00:.2f}\t{self.row.link}\n"
            f"{self.site2}   \t{value_str2}{self.row_match.odds:4.0f}\t"
            f"{self.row_match.line:>20}\t${perc_row2*100:.2f}\t{self.row_match.link}"
        )


class MatchSet:
    def __init__(
            self,
            matches: List[MatchPair],
            missing1: List[BettingData] = None,
            missing2: List[BettingData] = None,
    ):
        self.matches = sorted(matches, key=lambda x: x.profit_norm, reverse=True)
        self.missing1 = missing1
        self.missing2 = missing2

    def add(self, more_matches: Union[List[MatchPair], MatchSet]):
        """Add another MatchSet"""
        if isinstance(more_matches, MatchSet):
            more_matches = more_matches.matches
        if len(more_matches) > 0:
            self.matches.extend(more_matches)
            self.matches = sorted(self.matches, key=lambda x: x.profit_norm, reverse=True)

    def print_top_n(
        self,
        n: int = 5,
        limit: float = -0.03,
        filter_days: float = 2.0,
        limit_odds: int = 150,
    ):
        """Print top n matches within x days."""
        date_filter = (dt.datetime.now() + dt.timedelta(days=filter_days)).strftime("%Y-%m-%dT%H:%M:%S")
        print(f"{date_filter=}")
        print_count = 0
        for m in self.matches:
            if m.row.market == "MoneyLine" and (m.row_match.has_draw_line or m.row.has_draw_line):
                # Usually means there is also a TIE bet.
                continue
            if m.profit > 0:
                # Always print arbitrage opportunities.
                print()
                print(m)
                print_count += 1
                continue
            if m.row.start_time > date_filter or abs(m.row.odds) > limit_odds:
                continue
            if print_count < n:
                print()
                print(m)
            else:
                if m.profit < limit or print_count > n:
                    return
                print()
                print(m)
            print_count += 1


def find_matches(data1: SiteBaseClass, data2: SiteBaseClass) -> MatchSet:
    """Search comparisons to match event and market but the opposite line."""
    matches = []
    no_matches = []

    d1_copy = [x for x in data1.data]
    d2_copy = [x for x in data2.data]

    while len(d1_copy) > 0:
        row = d1_copy.pop(0)
        match_found = False

        for i in range(len(d2_copy)):
            if (
                d2_copy[i].has_teams(row.teams)
                and d2_copy[i].market.lower() == row.market.lower()
                and d2_copy[i].line.lower() != row.line.lower()
                and (
                    (row.market == "MoneyLine") or
                    (row.market == "Total" and d2_copy[i].value == row.value) or
                    (row.market == "Point Spread"
                     and d2_copy[i].value != row.value
                     and abs(d2_copy[i].value) == abs(row.value)
                    )
                )
            ):
                row2 = d2_copy.pop(i)
                new_match = MatchPair(row, row2, site1=data1.name, site2=data2.name)
                match_found = True
                matches.append(new_match)
                break
        if not match_found:
            no_matches.append(row)

    return MatchSet(matches, no_matches, d2_copy)


if __name__ == "__main__":
    start = time.time()
    all_matches = MatchSet([])

    bovada = Bovada()
    betonline = BetOnline()
    betus = BetUS()
    everygame = EveryGame()

    for league in leagues.ALL_LEAGUES:
        print(f"\nSearching sport: {league.capitalize()}")
        # _ = bovada.fetch_data(league)
        # _ = betonline.fetch_data(league)
        _ = betus.fetch_data(league)
        _ = everygame.fetch_data(league)

        print(f"# rows Found:")
        # print(f" {len(bovada.data)}\tBovada")
        # print(f" {len(betonline.data)}\tBetOnline")
        print(f" {len(betus.data)}\tBetUS")
        print(f" {len(everygame.data)}\tEveryGame")

        for site1, site2 in [
            # (betus, bovada),
            # (betus, betonline),
            (betus, everygame),

            # (bovada, everygame),
            # (bovada, betonline),

            # (everygame, betonline),
        ]:
            new_matches = find_matches(site1, site2)
            print(
                f"  Found {len(new_matches.matches):3.0f} matches for "
                f"{site1.name}<>{site2.name}"
            )
            all_matches.add(new_matches)
    all_matches.print_top_n(
        n=13,
        limit=-0.05,
        filter_days=5,
        limit_odds=10000,
    )
    print(f"\nRuntime = {(time.time()-start)/60:.2f}m")
    print(dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    browsers.shutdown()
