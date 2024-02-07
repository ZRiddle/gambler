
from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional

from src import const, leagues, odds


@dataclass
class BettingData:
    date: str = None
    sport: leagues.Sport = None
    league: str = None
    event: str = None
    teams: List[str] = None
    period: str = "Game"
    market: str = None
    line: str = None
    value: any = None
    odds: int = None
    has_draw_line: bool = False
    last_modified: str = None
    start_time: str = None
    group_id: any = None
    event_id: any = None
    line_id: any = None
    link: str = None
    payload: Optional[dict] = None

    def __post_init__(self):
        self.date = datetime.now().strftime("%Y-%m-%d")
        self.line = self._clean_line()
        self.market = self._clean_market()
        self.event = self._clean_event()
        self.teams = self._parse_teams()
        self.period = self._clean_period()
        # Set Sport
        if self.sport is None:
            self.sport = leagues.get_sport(self.league)
        if isinstance(self.league, leagues.Sport):
            self.league = self.league.value

        # Fix Odds
        if self.odds in const.EVEN_MATCHES:
            self.odds = 100
        self.odds = odds.guess_odds_type_to_american(self.odds)

        # Fix value
        if self.value in ["pk"]:
            self.value = 0
        if self.value:
            try:
                self.value = float(self.value)
            except:
                pass

    def _clean_period(self):
        if self.period.lower() in ["game", "match"]:
            return "Game"
        if self.period.lower() in ["1st half", "1st period", "1st set"]:
            return "1st Half"
        if self.period.lower() in ["2nd half", "2nd period", "2nd set"]:
            return "2nd Half"
        return self.period

    def _clean_event(self):
        return (
            self.event.lower()
            .replace("å", "a")
            .replace("å", "a")
            .replace("ö", "o")
            .replace("farjestad", "farjestads")
            .replace(" @ ", " vs ")
        ).title()

    def _clean_line(self):
        if self.line.lower() == "o":
            return "Over"
        if self.line.lower() == "u":
            return "Under"
        return (
            self.line.lower()
            .replace("å", "a")
            .replace("å", "a")
            .replace("ö", "o")
            .replace("æ", "ae")

            .replace("farjestad", "farjestads")
        ).title()

    def _clean_market(self):
        if (
            self.market == "Match Winner" or
            self.market.lower() == "moneyline" or
            self.market == "To Win the Bout"
        ):
            return "MoneyLine"
        if self.market.lower() in ["over", "under"]:
            return "Total"
        return self.market

    def _parse_teams(self):
        if " vs " in self.event.lower():
            sep = " vs "
        elif " @ " in self.event:
            sep = " @ "
        else:
            raise ValueError(f"Couldn't find team separator in {self.event}")
        return [team.strip().lower() for team in self.event.lower().split(sep)]

    def has_teams(self, teams: List[str]) -> bool:
        """Check if the teams are the same."""
        return all(
            [team.lower() in self.teams for team in teams] +
            [team.lower() in teams for team in self.teams]
        )

    @classmethod
    def from_dict(cls, input_dict: dict) -> "BettingData":
        temp = {
            k: input_dict[k] for k in input_dict if k in cls.__match_args__
        }
        return cls(**temp)

    def prettify(self):
        return (
            f"{self.odds:5.0f} ({odds.american_to_perc(self.odds) * 100:.1f}%)\t"
            f"{self.line}"
        )


def pprint_data(data: List[BettingData]):
    """Pretty print the rows."""
    current_event = data[0].event
    print(f"\n{data[0].league} - {current_event} ({data[0].last_modified})")

    for row in data:
        if row.event != current_event:
            current_event = row.event
            print(f"\n{row.league} - {current_event} ({row.last_modified})")
        print(f"  {row.prettify()}")
