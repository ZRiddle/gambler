from tools import leagues
import logging

# Setup Logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)


formatter = logging.Formatter(
    '%(asctime)s \x1b[34m[BetUS]\x1b[0m     %(message)s',
    datefmt='[%H:%M:%S]'
)

stream_handler = logging.StreamHandler()
stream_handler.setLevel(logging.DEBUG)
stream_handler.setFormatter(formatter)
logger.addHandler(stream_handler)


SITE_NAME = "BetUS"

BASE_URL = "https://www.betus.com.pa{}"
URL = "https://www.betus.com.pa/sportsbook/{}/"
ESPORTS_EVENTS_URL = "http://uplay.betus.com.pa/api/bettingfeed/prematch/events?LangCode=en-US"
ESPORTS_API = "http://uplay.betus.com.pa/api/bettingfeed/preview/markets/bysport?LangCode=en-US&SportSystemId=66"


HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Dnt": "1",
}

SPORT_NAME_LOOKUP = {
    leagues.Sport.ESPORTS: 'eSports',
    leagues.Sport.HOCKEY: 'Ice Hockey',
    leagues.Sport.MMA: 'Martial Arts',
    leagues.Sport.RUGBY_UNION: 'Rugby Union',
    leagues.Sport.TABLE_TENNIS: 'Table Tennis',
}

BAD_LEAGUE_MATCHES = [
    "awards",
    "conferences",
    "divisions",
    "draft",
    "props",
    "stanley cup",
    "futures",
    "series prices",
    "playoff series",
    "conferences",
    "championship",
    "heisman trophy",
    # "madness",
    "nba championship",
    "nba play in tournament",
    "ncaaf championship",
    "ncaam championship",
    "ncaaw championship",
    "outrights",
    "props",
    "season points",
    "specials",
    "stanley cup",
    "mlb odds",
    "world series",
    "super bowl",
    "regular season wins",
    "grey cup",
    "pennants",
    "alternatives",
    "series",
    "heisman trophy",
]


def is_bad_league(league_name: str) -> bool:
    for match in BAD_LEAGUE_MATCHES:
        if match.lower() in league_name.lower():
            return True
    return False

