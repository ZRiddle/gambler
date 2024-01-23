
from dataclasses import dataclass
from datetime import datetime
from typing import List

from src import const, leagues, odds


@dataclass
class BettingData:
    date: str = None
    sport: leagues.Sport = None
    league: str = None
    event: str = None
    teams: List[str] = None
    market: str = None
    line: str = None
    value: any = None
    odds: int = None
    last_modified: str = None
    start_time: str = None
    group_id: str = None
    event_id: str = None
    line_id: str = None

    def __post_init__(self):
        self.date = datetime.now().strftime("%Y-%m-%d")
        self.teams = self._parse_teams()
        # Set Sport
        if self.sport is None:
            self.sport = leagues.get_sport(self.league)
        if isinstance(self.league, leagues.Sport):
            self.league = self.league.value

        # Fix Odds
        if self.odds in const.EVEN_MATCHES:
            self.odds = 100
        if abs(float(self.odds)) < 100:
            self.odds = odds.decimal_to_american(float(self.odds))
        else:
            self.odds = int(self.odds)

        # Fix value
        if self.value in ["pk"]:
            self.value = 0
        if self.value:
            try:
                self.value = float(self.value)
            except:
                pass

    def _parse_teams(self):
        if " vs " in self.event:
            sep = " vs "
        elif " @ " in self.event:
            sep = " @ "
        else:
            raise ValueError(f"Couldn't find team separator in {self.event}")
        return [team.strip() for team in self.event.split(sep)]

    def has_teams(self, teams: List[str]) -> bool:
        """Check if the teams are the same."""
        return all([team in self.teams for team in teams])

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
