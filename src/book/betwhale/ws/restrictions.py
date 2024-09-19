import datetime as dt

from src.bet.utils import red, yellow
from src.book.betwhale import logger

# Create a betslip id from the time to use for this session.
BETSLIP_ID = str(int(dt.datetime.now().timestamp()*1000))


def get_payload(
    match_id: str,
    market_id: str,
    odds_id: str,
    odds_decimal: str,
):
    bet_slip_id = BETSLIP_ID
    bet_slip_odds_id = f"{match_id}~{market_id}~{odds_id}~{bet_slip_id}"
    return {
        "type": "start",
        "payload": {
            "variables": {
                "selections": [
                    {
                        "matchId": match_id,
                        "marketId": market_id,
                        "oddId": odds_id,
                        "ratio": odds_decimal,
                        "providerId": "22"
                    }
                ],
                "betType": "SINGLE",
                "systemSizes": [1],
                "betslipBetId": bet_slip_id,
                "betslipOddIds": [bet_slip_odds_id]
            },
            "extensions": {},
            "operationName": "GetRestrictions",
            "query": "query GetRestrictions($betType: BetType!, $selections: [Selection!]!, $systemSizes: [Int!]!) {\n  restrictions(\n    betType: $betType\n    selections: $selections\n    systemSizes: $systemSizes\n  ) {\n    ...Restriction\n  }\n}\n\nfragment Restriction on Restriction {\n  ...BetIntervalRestriction\n  ...BetTypeRestriction\n  ...MarketDefectiveRestriction\n  ...MarketExistenceRestriction\n  ...MarketStatusRestriction\n  ...MaxBetRestriction\n  ...OddExistenceRestriction\n  ...OddStatusRestriction\n  ...SelectionValueRestriction\n  ...SportEventExistenceRestriction\n  ...SportEventStatusRestriction\n  ...SportEventBetStopRestriction\n  ...NotEnoughBalanceRestriction\n  ...WLDefinedRestriction\n  ...InternalErrorRestriction\n  ...PlayerLimitRestriction\n}\n\nfragment BetIntervalRestriction on BetIntervalRestriction {\n  type\n  sportEventId\n  timeToWait\n}\n\nfragment BetTypeRestriction on BetTypeRestriction {\n  type\n  sportEventId\n  betType\n}\n\nfragment MarketDefectiveRestriction on MarketDefectiveRestriction {\n  type\n  sportEventId\n  marketId\n}\n\nfragment MarketExistenceRestriction on MarketExistenceRestriction {\n  type\n  sportEventId\n  marketId\n}\n\nfragment MarketStatusRestriction on MarketStatusRestriction {\n  type\n  sportEventId\n  marketId\n  marketStatus: status\n}\n\nfragment MaxBetRestriction on MaxBetRestriction {\n  type\n  maxBet\n}\n\nfragment OddExistenceRestriction on OddExistenceRestriction {\n  type\n  sportEventId\n  marketId\n  oddId\n}\n\nfragment OddStatusRestriction on OddStatusRestriction {\n  type\n  sportEventId\n  marketId\n  oddId\n  status\n}\n\nfragment SelectionValueRestriction on SelectionValueRestriction {\n  type\n  sportEventId\n  marketId\n  oddId\n  value\n}\n\nfragment SportEventExistenceRestriction on SportEventExistenceRestriction {\n  type\n  sportEventId\n}\n\nfragment SportEventStatusRestriction on SportEventStatusRestriction {\n  type\n  sportEventId\n  sportEventStatus: status\n}\n\nfragment SportEventBetStopRestriction on SportEventBetStopRestriction {\n  type\n  sportEventId\n}\n\nfragment NotEnoughBalanceRestriction on NotEnoughBalanceRestriction {\n  type\n  actualBalance\n}\n\nfragment WLDefinedRestriction on WLDefinedRestriction {\n  type\n  code\n}\n\nfragment InternalErrorRestriction on InternalErrorRestriction {\n  type\n  code\n}\n\nfragment PlayerLimitRestriction on PlayerLimitRestriction {\n  type\n  reason\n}"
        }
    }


async def handle_resp(resp: dict, account_id: int, **kwargs) -> float:
    """Parse max bet

    {"payload":{"data":{"restrictions":[{"type":"max_bet","maxBet":1396.88}]}},"id":"33","type":"data"}
    """
    try:
        msg_num = int(resp.get("id", 0))
        for restriction in resp["payload"]["data"]["restrictions"]:
            if restriction["type"] == "max_bet":
                max_bet = float(restriction["maxBet"])
                logger.info(f"[WS-{account_id}][{msg_num}] < Got max bet: {max_bet}")
                return max_bet
        logger.error(yellow(f"Failed to parse max bet amount: {resp}"))
        return 200.0
    except:
        logger.error(yellow(f"Failed to parse max bet amount: {resp}"))
        return 200.0

