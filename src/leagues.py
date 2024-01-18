
POLITICS = "politics"
COLLEGE_BASKETBALL = "NCAA"
NHL = "NHL"
MMA = "MMA"
ESPORTS = "ESports"
LEAGUE_OF_LEGENDS = "league_of_legends"

ALL_LEAGUES = [
    COLLEGE_BASKETBALL,
    NHL,
    MMA,
    LEAGUE_OF_LEGENDS,
]

# For BetOnline API
_SPORT = {
    COLLEGE_BASKETBALL: "basketball",
    POLITICS: "politics",
    NHL: "hockey",
    MMA: "mma",
    ESPORTS: "esports",
    LEAGUE_OF_LEGENDS: "esports",
}


def get_sport(league: str) -> str:
    return _SPORT.get(league)
