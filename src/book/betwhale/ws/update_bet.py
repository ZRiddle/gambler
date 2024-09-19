from src.bet.utils import yellow, red
from src.book.betwhale import logger
from src.db import get_session, Bet

_STATUS_MAP = {
    "INIT": "PENDING",
    "UNSETTLED": "PENDING",
    "SETTLED": "SUCCESS",
    "ACCEPTED": "SUCCESS",
    "DECLINED": "FAIL",
    "PLACE_ERROR": "FAIL",
    "ROLLED_BACK": "FAIL",
    "FORCED_DECLINED": "FAIL",
}


def get_payload() -> dict:
    return {
        "type": "start",
        "payload": {
            "variables": {},
            "extensions": {},
            "operationName": "OnUpdateBet",
            "query": "subscription OnUpdateBet {\n  onUpdateBet {\n    ...Bet\n  }\n}\n\nfragment Bet on Bet {\n  id\n  type\n  status\n  stake\n  stakeInUsd\n  refundSum\n  refundSumInUsd\n  systemSizes\n  playerId\n  createdAt\n  updatedAt\n  currencyCode\n  freebetId\n  betInsurance: insurance {\n    ...BetInsurance\n  }\n  cashOutOrders {\n    ...CashOutOrders\n  }\n  declineReason\n  odds {\n    ...BetOdd\n  }\n  declineContext {\n    ... on BetDeclineContextRestrictions {\n      type\n      restrictions {\n        ...Restriction\n      }\n    }\n  }\n}\n\nfragment BetOdd on BetOdd {\n  sportEventState\n  odd {\n    ...Odd\n  }\n  market {\n    ...MarketBase\n  }\n  match: sportEvent {\n    ...MatchBase\n  }\n}\n\nfragment MatchBase on SportEvent {\n  id\n  disabled\n  providerId\n  hasMatchLog\n  slug\n  betStop\n  meta {\n    name\n    value\n  }\n  fixture {\n    ...MatchFixture\n  }\n  version\n}\n\nfragment MatchFixture on SportEventFixture {\n  score\n  title\n  status\n  type\n  startTime\n  sportId\n  liveCoverage\n  streams {\n    id\n    locale\n    url\n    platforms {\n      type\n      enabled\n    }\n  }\n  tournament {\n    ...MatchTournament\n  }\n  competitors {\n    id: masterId\n    name\n    type\n    homeAway\n    logo\n    templatePosition\n    score {\n      id\n      type\n      points\n      number\n    }\n  }\n  matchType\n}\n\nfragment MatchTournament on Tournament {\n  id\n  name\n  masterId\n  countryCode\n  logo\n  description\n  showTournamentInfo\n  prizePool\n  dateStart\n  dateEnd\n  isLocalizationOverridden\n  slug\n  sportId\n}\n\nfragment MarketBase on Market {\n  id\n  name\n  status\n  typeId\n  priority\n  tags\n  specifiers {\n    name\n    value\n  }\n}\n\nfragment Odd on Odd {\n  id\n  name\n  value\n  isActive\n  status\n  competitorIds\n  competitorId\n}\n\nfragment BetInsurance on BetInsurance {\n  id\n  status\n  refundAmount\n}\n\nfragment Restriction on Restriction {\n  ...BetIntervalRestriction\n  ...BetTypeRestriction\n  ...MarketDefectiveRestriction\n  ...MarketExistenceRestriction\n  ...MarketStatusRestriction\n  ...MaxBetRestriction\n  ...OddExistenceRestriction\n  ...OddStatusRestriction\n  ...SelectionValueRestriction\n  ...SportEventExistenceRestriction\n  ...SportEventStatusRestriction\n  ...SportEventBetStopRestriction\n  ...NotEnoughBalanceRestriction\n  ...WLDefinedRestriction\n  ...InternalErrorRestriction\n  ...PlayerLimitRestriction\n}\n\nfragment BetIntervalRestriction on BetIntervalRestriction {\n  type\n  sportEventId\n  timeToWait\n}\n\nfragment BetTypeRestriction on BetTypeRestriction {\n  type\n  sportEventId\n  betType\n}\n\nfragment MarketDefectiveRestriction on MarketDefectiveRestriction {\n  type\n  sportEventId\n  marketId\n}\n\nfragment MarketExistenceRestriction on MarketExistenceRestriction {\n  type\n  sportEventId\n  marketId\n}\n\nfragment MarketStatusRestriction on MarketStatusRestriction {\n  type\n  sportEventId\n  marketId\n  marketStatus: status\n}\n\nfragment MaxBetRestriction on MaxBetRestriction {\n  type\n  maxBet\n}\n\nfragment OddExistenceRestriction on OddExistenceRestriction {\n  type\n  sportEventId\n  marketId\n  oddId\n}\n\nfragment OddStatusRestriction on OddStatusRestriction {\n  type\n  sportEventId\n  marketId\n  oddId\n  status\n}\n\nfragment SelectionValueRestriction on SelectionValueRestriction {\n  type\n  sportEventId\n  marketId\n  oddId\n  value\n}\n\nfragment SportEventExistenceRestriction on SportEventExistenceRestriction {\n  type\n  sportEventId\n}\n\nfragment SportEventStatusRestriction on SportEventStatusRestriction {\n  type\n  sportEventId\n  sportEventStatus: status\n}\n\nfragment SportEventBetStopRestriction on SportEventBetStopRestriction {\n  type\n  sportEventId\n}\n\nfragment NotEnoughBalanceRestriction on NotEnoughBalanceRestriction {\n  type\n  actualBalance\n}\n\nfragment WLDefinedRestriction on WLDefinedRestriction {\n  type\n  code\n}\n\nfragment InternalErrorRestriction on InternalErrorRestriction {\n  type\n  code\n}\n\nfragment PlayerLimitRestriction on PlayerLimitRestriction {\n  type\n  reason\n}\n\nfragment CashOutOrders on CashOutOrder {\n  id\n  amount\n  refundAmount\n  betId\n  status {\n    code\n    reason\n  }\n  selections {\n    oddId\n    marketId\n    sportEventId\n    value\n  }\n  context {\n    restrictions {\n      ...CashOutRestriction\n    }\n  }\n}\n\nfragment CashOutRestriction on CashOutRestriction {\n  ...CashOutBetSelectionsMismatchRestriction\n  ...CashOutOrderStatusRestriction\n  ...CashOutAmountLimitRestriction\n  ...BetStatusRestriction\n  ...SportEventExistenceRestriction\n  ...OddExistenceRestriction\n  ...MarketExistenceRestriction\n  ...MarketStatusRestriction\n  ...MarketDefectiveRestriction\n  ...OddStatusRestriction\n  ...SelectionValueRestriction\n  ...BaselineSelectionExistenceRestriction\n  ...BetProviderRestriction\n  ...BetSelectionExistenceRestriction\n  ...CashOutUnavailableRestriction\n  ...CashOutBetTypeRestriction\n  ...CashOutRefundAmountRestriction\n  ...SportEventStatusRestriction\n}\n\nfragment CashOutBetSelectionsMismatchRestriction on CashOutBetSelectionsMismatchRestriction {\n  type\n  cashOutSelections\n  betSelections\n}\n\nfragment CashOutOrderStatusRestriction on CashOutOrderStatusRestriction {\n  type\n  cashOutOrderId\n  cashOutOrderStatus\n}\n\nfragment CashOutAmountLimitRestriction on CashOutAmountLimitRestriction {\n  type\n  cashOutAmount\n  cashOutMaxAmount\n  cashOutMinAmount\n}\n\nfragment BetStatusRestriction on BetStatusRestriction {\n  type\n  betStatus\n}\n\nfragment BaselineSelectionExistenceRestriction on BaselineSelectionExistenceRestriction {\n  type\n  marketId\n  oddId\n  sportEventId\n}\n\nfragment BetProviderRestriction on BetProviderRestriction {\n  type\n  betProvider\n}\n\nfragment CashOutUnavailableRestriction on CashOutUnavailableRestriction {\n  type\n  reason\n}\n\nfragment CashOutBetTypeRestriction on CashOutBetTypeRestriction {\n  type\n  cashOutBetType\n}\n\nfragment CashOutRefundAmountRestriction on CashOutRefundAmountRestriction {\n  type\n  cashOutCalculatedRefundAmount\n  cashOutRefundAmount\n}\n\nfragment BetSelectionExistenceRestriction on BetSelectionExistenceRestriction {\n  type\n  marketId\n  oddId\n  sportEventId\n}",
        }
    }


async def handle_resp(resp: dict, account_id: int, **kwargs):
    """Handle update bet response."""
    bet_id = resp["payload"]["data"]["onUpdateBet"]["id"]
    status_raw = resp["payload"]["data"]["onUpdateBet"]["status"]
    status = _STATUS_MAP.get(status_raw, status_raw)
    if status not in _STATUS_MAP.values():
        logger.error(yellow(f"Unknown status: {status_raw}"))
    decline_reason = resp["payload"]["data"]["onUpdateBet"]["declineContext"]
    logger.info(
        f"[WS-{account_id}][{resp.get('id')}] < Update for bet {bet_id} with status {status} ({status_raw}) - {decline_reason}"
    )

    # Update the bet status in the database
    with get_session() as session:
        bet = session.query(Bet).filter_by(bet_id=bet_id).first()
        if bet:
            if bet.status == "SUCCESS" and status != "FAIL":
                logger.info(f"Bet {bet_id} already marked as SUCCESS")
                return
            bet.status = status
            if decline_reason:
                bet.decline_reason = decline_reason
            session.commit()
        else:
            logger.error(red(f"Bet {bet_id} not found in the database"))

