import logging
from src import leagues

# Setup Logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)


formatter = logging.Formatter(
    '%(asctime)s \x1b[34m[EveryGame]\x1b[0m %(message)s',
    datefmt='[%H:%M:%S]'
)

stream_handler = logging.StreamHandler()
stream_handler.setLevel(logging.DEBUG)
stream_handler.setFormatter(formatter)
logger.addHandler(stream_handler)\

SITE_NAME = "EveryGame"

BASE_URL = "https://sports.everygame.eu"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/75.0.3770.142 Safari/537.36",
    "Dnt": "1",
}

SPORT_LOOKUP = {
    "American-Football": leagues.Sport.FOOTBALL,
    "Baseball":  leagues.Sport.BASEBALL,
    "Basketball": leagues.Sport.BASKETBALL,
    "Boxing-UFC": leagues.Sport.MMA,
    "Cricket": leagues.Sport.CRICKET,
    "Esports":  leagues.Sport.ESPORTS,
    "Ice-Hockey":  leagues.Sport.HOCKEY,
    "Rugby":  leagues.Sport.RUGBY_UNION,
    "Soccer":  leagues.Sport.SOCCER,
    "Tennis":  leagues.Sport.TENNIS,
    "Table-Tennis": leagues.Sport.TABLE_TENNIS,
    "Volleyball":  leagues.Sport.VOLLEYBALL,
}

_BAD_LEAGUE_MATCHES = [
    "props", "divisions", "conferences", "specials", "outrights", "salami"
]


def _is_bad_league(league_name: str) -> bool:
    for match in _BAD_LEAGUE_MATCHES:
        if match.lower() in league_name.lower():
            return True
    return False

