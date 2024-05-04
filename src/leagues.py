from typing import Union
from enum import Enum


class Sport(Enum):
    AUSSIE_RULES = "AUSSIE RULES"
    BADMINTON = "BADMINTON"
    BASEBALL = "BASEBALL"
    BASKETBALL = "BASKETBALL"
    BOXING = "BOXING"
    BOWLING = "BOWLING"
    CRICKET = "CRICKET"
    DARTS = "DARTS"
    ESPORTS = "ESPORTS"
    FLOORBALL = "FLOORBALL"
    FOOTBALL = "FOOTBALL"
    FUTSAL = "FUTSAL"
    GOLF = "GOLF"
    HANDBALL = "HANDBALL"
    HOCKEY = "HOCKEY"
    HORSE_RACING = "HORSE RACING"
    MMA = "MMA"
    NASCAR = "NASCAR"
    POLITICS = "POLITICS"
    RUGBY_UNION = "RUGBY UNION"
    SOCCER = "SOCCER"
    SNOOKER = "SNOOKER"
    SUMO = "SUMO"
    TENNIS = "TENNIS"
    TABLE_TENNIS = "TABLE TENNIS"
    VOLLEYBALL = "VOLLEYBALL"
    OTHER = "OTHER"

    def __repr__(self):
        return self.value.capitalize()

    def capitalize(self):
        if self.value == self.MMA.value:
            return self.value
        return self.value.title()

    @classmethod
    def get_sport(cls, sport: str) -> "Sport":
        if sport.upper() == "FORMULA 1":
            return cls.NASCAR
        if sport.upper() == "AMERICAN FOOTBALL":
            return cls.FOOTBALL
        if sport.upper() == "FIGHTING":
            return cls.MMA
        if sport.upper() == "ICE HOCKEY":
            return cls.HOCKEY
        if sport.upper() == "RUGBY":
            return cls.RUGBY_UNION
        for s in cls:
            if s.value == sport.upper():
                return s
        print(f"Sport not found: {sport}")
        return cls.OTHER


# Sports not being monitored by POD alerts
ADDITIONAL_SPORTS = [
    Sport.AUSSIE_RULES,
    Sport.BADMINTON,
    Sport.BOXING,
    Sport.CRICKET,
    Sport.DARTS,
    Sport.FLOORBALL,
    Sport.FUTSAL,
    Sport.GOLF,
    Sport.RUGBY_UNION,
    Sport.TABLE_TENNIS,
    Sport.SNOOKER,
]


POLITICS = "politics"
COLLEGE_BASKETBALL = "NCAA"
NHL = "NHL"
NFL = "NFL"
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
    Sport.BOXING,
    Sport.BASKETBALL,
    # Sport.CRICKET,
    # Sport.ESPORTS,
    # Sport.FOOTBALL,
    # Sport.HANDBALL,
    # Sport.HOCKEY,
    Sport.MMA,
    # Sport.RUGBY_UNION,
    # Sport.SOCCER,
    Sport.TABLE_TENNIS,
    Sport.TENNIS,
    # Sport.VOLLEYBALL,
]

_SPORT_MAP = {
    AUSTRALIAN_OPEN: Sport.TENNIS,
    COLLEGE_BASKETBALL: Sport.BASKETBALL,
    NFL: Sport.FOOTBALL,
    NHL: Sport.HOCKEY,
    MMA: Sport.MMA,
    POLITICS: Sport.POLITICS,
}


def get_sport(league: Union[str, Sport]) -> Sport:
    if isinstance(league, Sport):
        return league
    if league in ESPORTS_LEAGUES:
        return Sport.ESPORTS
    return _SPORT_MAP.get(league)
