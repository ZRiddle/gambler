import datetime as dt
from typing import List

from sqlalchemy.orm import Session

from src import global_config as conf, leagues, utils, const
from src.bet.utils import red, yellow
from src.book.betwhale import core as bw
from src.book.betwhale import logger
from src.db import Book, Event, Line
from src.utils import odds


def get_payload(event_id: str) -> dict:
    """Create the payload for the websocket message."""
    return {
        "type": "start",
        "payload": {
            "variables": {
                "sportEventId": event_id,
                "marketStatuses": ["ACTIVE", "SUSPENDED"],
                "marketIds": [],
                "version": str(int(dt.datetime.now().timestamp()*1000))
            },"extensions": {},
            "operationName": "OnUpdateSportEvent",
            "query": "subscription OnUpdateSportEvent($sportEventId: String!, $isTopMarkets: Boolean = false, $marketLimit: Int, $marketIds: [String!], $marketStatuses: [MarketStatus!], $marketsCountStatuses: [MarketStatus!] = [ACTIVE, SUSPENDED], $withMarketsCount: Boolean = true, $version: String, $withMarkets: Boolean = true) {\n  onUpdateSportEvent(\n    sportEventId: $sportEventId\n    marketIds: $marketIds\n    marketStatuses: $marketStatuses\n    version: $version\n  ) {\n    id\n    slug\n    disabled\n    version\n    betStop\n    marketsCount(statuses: $marketsCountStatuses) @include(if: $withMarketsCount)\n    markets(top: $isTopMarkets, limit: $marketLimit, statuses: $marketStatuses) @include(if: $withMarkets) {\n      ...Market\n    }\n    meta {\n      name\n      value\n    }\n    fixture {\n      score\n      status\n      competitors {\n        id: masterId\n        score {\n          id\n          type\n          points\n          number\n        }\n      }\n      streams {\n        id\n        locale\n        url\n        priority\n        platforms {\n          type\n          allowedCountries\n          enabled\n        }\n      }\n    }\n  }\n}\n\nfragment Market on Market {\n  ...MarketBase\n  odds {\n    ...Odd\n  }\n}\n\nfragment MarketBase on Market {\n  id\n  name\n  status\n  typeId\n  priority\n  tags\n  specifiers {\n    name\n    value\n  }\n}\n\nfragment Odd on Odd {\n  id\n  name\n  value\n  isActive\n  status\n  competitorIds\n  competitorId\n}",
        }
    }


async def handle_resp(
    resp: dict,
    session: Session,
    event: Event,
    commit: bool = False,
    **kwargs
) -> List[Line]:
    """Get lines for an event.

    We get lines by tournament id AND by game id.
    So we need to cache the tournament id responses.

    Args:
        resp: Response from the websocket.
        session: DB session.
        event: Event to get lines for.
        commit: Commit to DB.
    """
    if event.betwhale_link is None:
        return []

    book = Book.get_by_name(session, bw.SITE_NAME)

    return parse_lines(
        session, resp, event, book, commit=commit, verbose=False,
    )


def parse_lines(
    session: Session,
    event_data: dict,
    match_event: Event,
    book: Book,
    commit: bool = False,
    verbose: bool = True,
    **kwargs,
) -> List[Line]:
    """Parse the lines and add to DB.

    {
      "id": "302",
      "name": "Winner (incl. extra innings)",
      "status": "ACTIVE",
      "typeId": 302,
      "priority": 2,
      "tags": [],
      "specifiers": [],
      "odds": [
        {
          "id": "1",
          "name": "Pittsburgh Pirates",
          "value": "1.80",
          "isActive": true,
          "status": "NOT_RESULTED",
          "competitorIds": [
            "betting:1:sr:competitor:3637"
          ],
          "competitorId": "betting:1:sr:competitor:3637"
        },
        {
          "id": "2",
          "name": "St. Louis Cardinals",
          "value": "2.05",
          "isActive": true,
          "status": "NOT_RESULTED",
          "competitorIds": [
            "betting:1:sr:competitor:3632"
          ],
          "competitorId": "betting:1:sr:competitor:3632"
        }
      ]
    }
    """
    output = []
    sport = leagues.Sport.from_id(match_event.sport_id)
    market_list = event_data["payload"]["data"]["onUpdateSportEvent"]["markets"]

    if not market_list:
        logger.error(red(f"Failed to get markets for event: {match_event}"))
        return []

    # Try to get team names from 1st thing in list
    market_idx_for_names = 0
    try:
        while True:
            if "total" not in market_list[market_idx_for_names]["name"].lower():
                break
            market_idx_for_names += 1
    except:
        market_idx_for_names = 0
    team_names = [
        row["name"]
        .replace(" (-0.5)", "")
        .replace(" (+0.5)", "")
        .replace(" (-2.5)", "")
        .replace(" (+2.5)", "")
        .replace(" (-4.5)", "")
        .replace(" (+4.5)", "")
        .replace(" (-5.5)", "")
        .replace(" (+5.5)", "")
        .replace(" (-6.5)", "")
        .replace(" (+6.5)", "")
        .replace(" (-12.5)", "")
        .replace(" (+12.5)", "")
        .replace(" (-51.5)", "")
        .replace(" (+51.5)", "")
        for row in market_list[market_idx_for_names]["odds"] if row["name"] not in ["draw"]
    ]
    if len(team_names) != 2:
        logger.error(red(f"Failed to get team names for event: {match_event} - {team_names}"))

    for market_data in market_list:
        if market_data["status"] != "ACTIVE":
            continue
        market_id = market_data["id"]
        market_name = _get_market(market_data["name"], team_names, sport)
        if not market_name:
            # logger.debug(f"Skipping market: '{market_data['name']}'")
            continue

        # Get value from specifiers
        value = _get_value(market_data["specifiers"])

        has_draw_line = len(market_data["odds"]) > 2  # TODO - validate this
        period = utils.clean_period_name(market_data["name"], verbose=False)
        if (
            sport in [leagues.Sport.SOCCER]
            and period == "Game"
        ):
            period = "Reg"

        for i, line in enumerate(market_data["odds"]):
            odds_decimal_str = line["value"]
            odds_decimal = float(odds_decimal_str)
            odds_id = line["id"]
            if odds_decimal <= 1.01 or line.get("isActive", False) is False:
                # Skip lines with no value
                continue
            odds_american = odds.decimal_to_american(odds_decimal)

            try:
                if market_name == const.Market.DOUBLE_CHANCE:
                    # DoubleChance has 2 moneyline outcomes split by " or "
                    if " or draw" in line["name"]:
                        line_name = utils.clean_name(line["name"].replace(" or draw", ""), sport) + " or Draw"
                    elif "draw or " in line["name"]:
                        line_name = "Draw or " + utils.clean_name(line["name"].replace("draw or ", ""), sport)
                    else:
                        teams = line["name"].split(" or ")
                        line_name = f"{utils.clean_name(teams[0], sport)} or {utils.clean_name(teams[1], sport)}"
                else:
                    if "total" in market_name.lower():
                        if "over" in line["name"].lower():
                            line_name = "Over"
                        elif "under" in line["name"].lower():
                            line_name = "Under"
                        elif line["name"].lower() in ["yes", "no", "odd", "even"]:
                            line_name = line["name"].title()
                        else:
                            logger.error(yellow(f"Bad total line: {line}"))
                    else:
                        if team_names[0] in line["name"] and team_names[1] not in line["name"]:
                            line_name = utils.clean_name(team_names[0], sport)
                        elif team_names[1] in line["name"] and team_names[0] not in line["name"]:
                            line_name = utils.clean_name(team_names[1], sport)
                        elif "draw" in line["name"].lower():
                            line_name = "Draw"
                        elif line["name"].lower() in ["yes", "no", "odd", "even"]:
                            line_name = line["name"].title()
                        else:
                            logger.error(yellow(f"Possible line name: {line} - {team_names}"))
                            line_name = utils.clean_name(line["name"].strip(), sport)

            except Exception as e:
                logger.error(f"Bad line data: {line} - {e}")
                continue
            new_line = Line(
                book_id=book.id,
                event_id=match_event.id,
                period=period,
                market=market_name,
                name=line_name,
                has_draw_line=has_draw_line,
            )
            new_line.last_odds = odds_american
            new_line.game_id = market_id  # Needs to be market id
            new_line.outcome_id = odds_id  # OddId (usually "1", "2", or "3")
            new_line.price_id = odds_decimal_str  # Needs to be a string of decimal odds

            # Fix value for away team
            value_fixed = value
            if "spread" in market_name.lower() and i != 0:
                value_fixed = -value
            new_line.value = value_fixed
            if commit:
                session.commit()
            else:
                new_line.book = book
                new_line.event = match_event
            output.append(new_line)
            if conf.PRINT_ALL_LINES:
                logger.debug(f"  - {new_line}")
    return output


def _get_market(market_name: str, teams: List[str], sport: leagues.Sport) -> str:
    """Get the market name.

    Some markets we have to specifically parse:
    - "[Optional Period]{TEAM_NAME} To Keep A Clean Sheet": "{CLEANED_TEAM_NAME} clean sheet"
    - "[Optional Period]{TEAM_NAME} total": "Total - {CLEANED_TEAM_NAME}"
    - "[Optional Period]{TEAM_NAME} Total Goals": "Total - {CLEANED_TEAM_NAME}"
    - "[Optional Period]{TEAM_NAME} total points": "Total - {CLEANED_TEAM_NAME}"
    """
    # Clean the market name
    for team_name in teams:
        if "To Keep A Clean Sheet" in market_name and team_name in market_name:
            return f"{utils.clean_name(team_name, sport)} clean sheet"
        if (
            f"{team_name} score" in market_name or
            # "Total Bases - " in market_name or
            # "Total Pitcher Outs -" in market_name or
            # "Total Pitcher Walks -" in market_name or
            # "Total Hits Allowed -" in market_name or
            # "Total Earned Runs -" in market_name or
            # "Total Strikeouts -" in market_name or
            f"Yellow Cards - {team_name}" in market_name or
            f"{team_name} To Win Set" in market_name or
            "Will Be Behind On Sets But Will Win The Match" in market_name or
            f"1st half - {team_name} score" in market_name or
            f"2nd half - {team_name} score" in market_name or
            "Win In Straight Sets" in market_name or
            f"{team_name} score" == market_name or
            "Both team score +" in market_name or
            "Each half under" in market_name or
            "Odd/Even goals" in market_name or
            "total goals (3 way)" in market_name.lower() or
            "total goals (4 way)" in market_name.lower() or
            "total goals (5 way)" in market_name.lower() or
            "total goals (6 way)" in market_name.lower() or
            "half with most goals" in market_name or
            "Both team score +" in market_name or
            "total sixes " in market_name or
            "1-15 Minutes" in market_name or
            "16-30 Minutes" in market_name or
            "31-45 Minutes" in market_name or
            "46-60 Minutes" in market_name or
            "61-75 Minutes" in market_name or
            "76-90 Minutes" in market_name or
            " + total" in market_name or
            "Fouls - " in market_name or
            "Offsides - " in market_name or
            "Shots on goal - " in market_name or
            "Goal kicks - " in market_name or
            "Throw-ins - " in market_name or
            f"{team_name} win by goals" in market_name or
            ("Player " in market_name and " - total goals" in market_name) or
            "total (3 way)" in market_name.lower()
        ):
            return ""
        if (
            f"{team_name} - Total" in market_name or
            f"{team_name} total" in market_name or
            f"{team_name} total goals" in market_name or
            f"{team_name} total points" in market_name or
            f"{team_name} total games" in market_name or
            f"{team_name} total runs" in market_name or
            f"{team_name} total runs" in market_name or
            f"quarter - {team_name} total" in market_name or
            f"half - {team_name} total" in market_name
        ):
            return f"Total - {utils.clean_name(team_name, sport)}"
        if f"Corners - {team_name}" in market_name:
            return f"{utils.clean_name(team_name, sport)} Total Corners"
        if f"{team_name} No Bet" in market_name:
            return f"{utils.clean_name(team_name, sport)} No Bet"
        if f"{team_name} To Win Either Half" in market_name:
            return f"{utils.clean_name(team_name, sport)} To Win Either Half"
        if f"{team_name} score in both halves" in market_name:
            return f"{utils.clean_name(team_name, sport)} To Score In Both Halves"
    return utils.clean_market(market_name, sport, verbose=2)


def _get_value(specifiers: List[dict]) -> float:
    """Get the value from the specifiers."""
    for spec in specifiers:
        if spec["name"] == "total":
            return float(spec["value"])
        elif spec["name"] == "hcp":
            return float(spec["value"])
    return 0
