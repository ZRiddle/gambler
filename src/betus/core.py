from src import leagues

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


