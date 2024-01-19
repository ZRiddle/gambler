from enum import Enum


class Sport(Enum):
    BASKETBALL = "BASKETBALL"
    ESPORTS = "ESPORTS"
    FOOTBALL = "FOOTBALL"
    HOCKEY = "HOCKEY"
    MMA = "MMA"
    POLITICS = "POLITICS"
    TENNIS = "TENNIS"

    def __repr__(self):
        return self.value.capitalize()


POLITICS = "politics"
COLLEGE_BASKETBALL = "NCAA"
NHL = "NHL"
MMA = "MMA"
AUSTRALIAN_OPEN = "Australian Open"

# Esports
LEAGUE_OF_LEGENDS = "League of Legends"
CROSSFIRE = "CrossFire"
COUNTER_STRIKE = "Counter-Strike"
WARCRAFT3 = "Warcraft 3"
STARCRAFT2 = "Starcraft 2"
FIFA = "FIFA"
NBA2k = "NBA2k"
DOTA2 = "DOTA 2"
CALL_OF_DUTY = "Call of Duty"
RAINBOW_SIX = "Rainbow Six"
VALORANT = "Valorant"
KING_OF_GLORY = "King of Glory"
WILD_RIFT = "Wild Rift"
OTHER_ESPORTS = "Other esports"

ESPORTS_LEAGUES = [
    Sport.ESPORTS, LEAGUE_OF_LEGENDS, CROSSFIRE, COUNTER_STRIKE, WARCRAFT3, KING_OF_GLORY,
    STARCRAFT2, FIFA, NBA2k, DOTA2, CALL_OF_DUTY, RAINBOW_SIX, VALORANT, WILD_RIFT, OTHER_ESPORTS
]

ALL_LEAGUES = [
    AUSTRALIAN_OPEN,
    COLLEGE_BASKETBALL,
    NHL,
    Sport.ESPORTS,
    MMA,
]

_SPORT_MAP = {
    COLLEGE_BASKETBALL: Sport.BASKETBALL,
    POLITICS: Sport.POLITICS,
    NHL: Sport.HOCKEY,
    MMA: Sport.MMA,
    AUSTRALIAN_OPEN: Sport.TENNIS
}


def get_sport(league: str) -> Sport:
    if league in ESPORTS_LEAGUES:
        return Sport.ESPORTS
    return _SPORT_MAP.get(league)
