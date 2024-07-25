import datetime as dt

from sqlalchemy.orm import Session

from src.book.betwhale import logger
from src import leagues, utils
from src import global_config as conf
from src.db import Sport, Event, Team

SCRAPE_SPORT_LIST = [
    "american_football",
    "volleyball",
    "football",  # This is soccer
    "basketball",
    "basketball_3x3",
    "baseball",
    "beach_volleyball",
    "mma",
    "boxing",
    "handball",
    "ice_hockey",
    "tennis",
    #"table_tennis",
    #"water_polo",
    #"futsal",
    #"netball",
    #"lacrosse",
    #"formula_1",
    #"chess",
    #"badminton",
    #"sumo",
]


def get_payload(offset: int = 0):
    return {
        "type": "start", "payload": {
            "variables": {
                "marketStatuses": ["ACTIVE", "SUSPENDED"],
                "matchStatuses": ["NOT_STARTED"],
                "sportEventTypes": ["MATCH"],
                "sportIds": SCRAPE_SPORT_LIST,
                "tournamentIds": [],
                "order": "RANK_RECOMMENDED",
                "offset": offset,
                "limit": 50,
                "marketLimit": 4,
                "isTopMarkets": True,
                "marketStatusesForSportEvent": ["ACTIVE", "SUSPENDED"],
            }, "extensions": {},
            "operationName": "GetSportEventListByFilters",
            "query": "query GetSportEventListByFilters($offset: Int!, $limit: Int!, $marketLimit: Int = 1, $searchString: String, $dateFrom: String, $dateTo: String, $dateSortAscending: Boolean, $matchStatuses: [SportEventStatus!], $marketStatuses: [MarketStatus!], $sportIds: [String!], $tournamentIds: [String!], $competitorIds: [String!], $marketStatusesForSportEvent: [MarketStatus!], $sportEventTypes: [SportEventType!], $marketTypes: [Int!], $marketIds: [String!], $favorite: Boolean = false, $hasStreams: Boolean, $order: SportEventOrder, $withMarketsCount: Boolean = true, $isTopMarkets: Boolean = false) {\n  sportEventListByFilters(\n    offset: $offset\n    limit: $limit\n    searchString: $searchString\n    dateFrom: $dateFrom\n    dateTo: $dateTo\n    dateSortAscending: $dateSortAscending\n    matchStatuses: $matchStatuses\n    marketStatuses: $marketStatusesForSportEvent\n    sportIds: $sportIds\n    tournamentIds: $tournamentIds\n    competitorIds: $competitorIds\n    sportEventTypes: $sportEventTypes\n    marketTypes: $marketTypes\n    favorite: $favorite\n    hasStreams: $hasStreams\n    order: $order\n  ) {\n    sportEvents {\n      ...Match\n      marketsCount(statuses: $marketStatuses) @include(if: $withMarketsCount)\n    }\n    count\n  }\n}\n\nfragment Match on SportEvent {\n  ...MatchBase\n  markets(\n    top: $isTopMarkets\n    limit: $marketLimit\n    statuses: $marketStatuses\n    marketIds: $marketIds\n  ) {\n    ...Market\n  }\n}\n\nfragment MatchBase on SportEvent {\n  id\n  disabled\n  providerId\n  hasMatchLog\n  slug\n  betStop\n  meta {\n    name\n    value\n  }\n  fixture {\n    ...MatchFixture\n  }\n  version\n}\n\nfragment MatchFixture on SportEventFixture {\n  score\n  title\n  status\n  type\n  startTime\n  sportId\n  liveCoverage\n  streams {\n    id\n    locale\n    url\n    platforms {\n      type\n      enabled\n    }\n  }\n  tournament {\n    ...MatchTournament\n  }\n  competitors {\n    id: masterId\n    name\n    type\n    homeAway\n    logo\n    templatePosition\n    score {\n      id\n      type\n      points\n      number\n    }\n  }\n  matchType\n}\n\nfragment MatchTournament on Tournament {\n  id\n  name\n  masterId\n  countryCode\n  logo\n  description\n  showTournamentInfo\n  prizePool\n  dateStart\n  dateEnd\n  isLocalizationOverridden\n  slug\n  sportId\n}\n\nfragment Market on Market {\n  ...MarketBase\n  odds {\n    ...Odd\n  }\n}\n\nfragment MarketBase on Market {\n  id\n  name\n  status\n  typeId\n  priority\n  tags\n  specifiers {\n    name\n    value\n  }\n}\n\nfragment Odd on Odd {\n  id\n  name\n  value\n  isActive\n  status\n  competitorIds\n  competitorId\n}",
        }
    }


async def handle_resp(resp: dict, session: Session, offset: int = 0, **kwargs) -> int:
    data = resp["payload"]["data"]["sportEventListByFilters"]
    total_games = data["count"]
    for game in data["sportEvents"]:
        _parse_game(session, game)
    logger.info(f"[WS][{resp.get('id')}] < Parsed {len(data['sportEvents']) + offset}/{total_games} games")

    return total_games


def _parse_game(session: Session, game: dict):
    """Parse game data."""
    sport_name_raw = game["fixture"]["sportId"]
    if sport_name_raw == "football":
        sport_name_raw = "soccer"
    sport = leagues.Sport.get_sport(sport_name_raw)
    sport_id = Sport.get_or_create(session, name=sport.capitalize(), commit=True, verbose=True).id
    league = utils.clean_league_name(game["fixture"]["tournament"]["name"])
    if "series prices" in league.lower():
        return
    game_datetime = dt.datetime.strptime(game["fixture"]["startTime"][:19], "%Y-%m-%dT%H:%M:%S")
    if dt.datetime.utcnow() + dt.timedelta(hours=conf.MAX_EVENT_START_OFFSET_HOURS) < game_datetime:
        if game["id"] != "22:a11ac774-c2cf-4ef2-8bce-4a420f3009d6":
            return

    game_id = game["id"]
    game_slug = game["slug"]

    team1_name = utils.clean_name(game["fixture"]["competitors"][0]["name"], sport)
    team2_name = utils.clean_name(game["fixture"]["competitors"][1]["name"], sport)
    team1 = Team.get_or_create(session, commit=True, verbose=True, name=team1_name, sport_id=sport_id)
    team2 = Team.get_or_create(session, commit=True, verbose=True, name=team2_name, sport_id=sport_id)

    new_event = Event.get_or_create(
        session,
        verbose=True,
        commit=True,
        start_date=game_datetime,
        sport_id=sport_id,
        team1_id=team1.id,
        team2_id=team2.id,
        bw_id=game_id,
    )
    event_name = f"{team2.name} vs {team1.name}"
    if sport in [
        leagues.Sport.SOCCER, leagues.Sport.VOLLEYBALL,
    ]:
        event_name = f"{team1.name} vs {team2.name}"

    # if (
    #     new_event.name is not None and
    #     new_event.name != event_name and
    #     new_event.bovada_link is None
    # ):
    #     # Update the teams and event name in case of updates to the mapping
    #     print(f"team_names: '{team1_name}' vs '{team2_name}'")
    #     new_event.team1 = team1
    #     new_event.team2 = team2
    #     logger.info(f"Updating event: '{new_event.name}' -> '{event_name}'")
    #     new_event.name = event_name

    if not new_event.name:
        new_event.name = event_name

    if not new_event.league:
        new_event.league = league
    new_event.betwhale_link = game_slug
    if conf.PRINT_ALL_EVENTS:
        logger.debug(f"  - {new_event}")
    session.commit()
