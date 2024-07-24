
import datetime as dt
from typing import Dict

from sqlalchemy import and_
from sqlalchemy.orm import Session

from src import global_config as conf
from src.bet.utils import red
from src.book.betwhale import logger
from src.book.betwhale import core as bw
from src.db import Book, Bet


def get_payload(offset: int = 0, limit: int = 50):
    return {
        "type": "start",
        "payload": {
            "variables": {
                "input": {
                    "limit": limit,
                    "offset": offset,
                    "statuses": ["SETTLED", "ROLLED_BACK"]
                }
            },
            "extensions": {},
            "operationName": "GetBets",
            "query": "query GetBets($input: BetsInput!) {\n  bets(input: $input) {\n    ...Bet\n  }\n}\n\nfragment Bet on Bet {\n  id\n  type\n  status\n  stake\n  stakeInUsd\n  refundSum\n  refundSumInUsd\n  systemSizes\n  playerId\n  createdAt\n  updatedAt\n  currencyCode\n  freebetId\n  betInsurance: insurance {\n    ...BetInsurance\n  }\n  cashOutOrders {\n    ...CashOutOrders\n  }\n  declineReason\n  odds {\n    ...BetOdd\n  }\n  declineContext {\n    ... on BetDeclineContextRestrictions {\n      type\n      restrictions {\n        ...Restriction\n      }\n    }\n  }\n}\n\nfragment BetOdd on BetOdd {\n  sportEventState\n  odd {\n    ...Odd\n  }\n  market {\n    ...MarketBase\n  }\n  match: sportEvent {\n    ...MatchBase\n  }\n}\n\nfragment MatchBase on SportEvent {\n  id\n  disabled\n  providerId\n  hasMatchLog\n  slug\n  betStop\n  meta {\n    name\n    value\n  }\n  fixture {\n    ...MatchFixture\n  }\n  version\n}\n\nfragment MatchFixture on SportEventFixture {\n  score\n  title\n  status\n  type\n  startTime\n  sportId\n  liveCoverage\n  streams {\n    id\n    locale\n    url\n    platforms {\n      type\n      enabled\n    }\n  }\n  tournament {\n    ...MatchTournament\n  }\n  competitors {\n    id: masterId\n    name\n    type\n    homeAway\n    logo\n    templatePosition\n    score {\n      id\n      type\n      points\n      number\n    }\n  }\n  matchType\n}\n\nfragment MatchTournament on Tournament {\n  id\n  name\n  masterId\n  countryCode\n  logo\n  description\n  showTournamentInfo\n  prizePool\n  dateStart\n  dateEnd\n  isLocalizationOverridden\n  slug\n  sportId\n}\n\nfragment MarketBase on Market {\n  id\n  name\n  status\n  typeId\n  priority\n  tags\n  specifiers {\n    name\n    value\n  }\n}\n\nfragment Odd on Odd {\n  id\n  name\n  value\n  isActive\n  status\n  competitorIds\n  competitorId\n}\n\nfragment BetInsurance on BetInsurance {\n  id\n  status\n  refundAmount\n}\n\nfragment Restriction on Restriction {\n  ...BetIntervalRestriction\n  ...BetTypeRestriction\n  ...MarketDefectiveRestriction\n  ...MarketExistenceRestriction\n  ...MarketStatusRestriction\n  ...MaxBetRestriction\n  ...OddExistenceRestriction\n  ...OddStatusRestriction\n  ...SelectionValueRestriction\n  ...SportEventExistenceRestriction\n  ...SportEventStatusRestriction\n  ...SportEventBetStopRestriction\n  ...NotEnoughBalanceRestriction\n  ...WLDefinedRestriction\n  ...InternalErrorRestriction\n  ...PlayerLimitRestriction\n}\n\nfragment BetIntervalRestriction on BetIntervalRestriction {\n  type\n  sportEventId\n  timeToWait\n}\n\nfragment BetTypeRestriction on BetTypeRestriction {\n  type\n  sportEventId\n  betType\n}\n\nfragment MarketDefectiveRestriction on MarketDefectiveRestriction {\n  type\n  sportEventId\n  marketId\n}\n\nfragment MarketExistenceRestriction on MarketExistenceRestriction {\n  type\n  sportEventId\n  marketId\n}\n\nfragment MarketStatusRestriction on MarketStatusRestriction {\n  type\n  sportEventId\n  marketId\n  marketStatus: status\n}\n\nfragment MaxBetRestriction on MaxBetRestriction {\n  type\n  maxBet\n}\n\nfragment OddExistenceRestriction on OddExistenceRestriction {\n  type\n  sportEventId\n  marketId\n  oddId\n}\n\nfragment OddStatusRestriction on OddStatusRestriction {\n  type\n  sportEventId\n  marketId\n  oddId\n  status\n}\n\nfragment SelectionValueRestriction on SelectionValueRestriction {\n  type\n  sportEventId\n  marketId\n  oddId\n  value\n}\n\nfragment SportEventExistenceRestriction on SportEventExistenceRestriction {\n  type\n  sportEventId\n}\n\nfragment SportEventStatusRestriction on SportEventStatusRestriction {\n  type\n  sportEventId\n  sportEventStatus: status\n}\n\nfragment SportEventBetStopRestriction on SportEventBetStopRestriction {\n  type\n  sportEventId\n}\n\nfragment NotEnoughBalanceRestriction on NotEnoughBalanceRestriction {\n  type\n  actualBalance\n}\n\nfragment WLDefinedRestriction on WLDefinedRestriction {\n  type\n  code\n}\n\nfragment InternalErrorRestriction on InternalErrorRestriction {\n  type\n  code\n}\n\nfragment PlayerLimitRestriction on PlayerLimitRestriction {\n  type\n  reason\n}\n\nfragment CashOutOrders on CashOutOrder {\n  id\n  amount\n  refundAmount\n  betId\n  status {\n    code\n    reason\n  }\n  selections {\n    oddId\n    marketId\n    sportEventId\n    value\n  }\n  context {\n    restrictions {\n      ...CashOutRestriction\n    }\n  }\n}\n\nfragment CashOutRestriction on CashOutRestriction {\n  ...CashOutBetSelectionsMismatchRestriction\n  ...CashOutOrderStatusRestriction\n  ...CashOutAmountLimitRestriction\n  ...BetStatusRestriction\n  ...SportEventExistenceRestriction\n  ...OddExistenceRestriction\n  ...MarketExistenceRestriction\n  ...MarketStatusRestriction\n  ...MarketDefectiveRestriction\n  ...OddStatusRestriction\n  ...SelectionValueRestriction\n  ...BaselineSelectionExistenceRestriction\n  ...BetProviderRestriction\n  ...BetSelectionExistenceRestriction\n  ...CashOutUnavailableRestriction\n  ...CashOutBetTypeRestriction\n  ...CashOutRefundAmountRestriction\n  ...SportEventStatusRestriction\n}\n\nfragment CashOutBetSelectionsMismatchRestriction on CashOutBetSelectionsMismatchRestriction {\n  type\n  cashOutSelections\n  betSelections\n}\n\nfragment CashOutOrderStatusRestriction on CashOutOrderStatusRestriction {\n  type\n  cashOutOrderId\n  cashOutOrderStatus\n}\n\nfragment CashOutAmountLimitRestriction on CashOutAmountLimitRestriction {\n  type\n  cashOutAmount\n  cashOutMaxAmount\n  cashOutMinAmount\n}\n\nfragment BetStatusRestriction on BetStatusRestriction {\n  type\n  betStatus\n}\n\nfragment BaselineSelectionExistenceRestriction on BaselineSelectionExistenceRestriction {\n  type\n  marketId\n  oddId\n  sportEventId\n}\n\nfragment BetProviderRestriction on BetProviderRestriction {\n  type\n  betProvider\n}\n\nfragment CashOutUnavailableRestriction on CashOutUnavailableRestriction {\n  type\n  reason\n}\n\nfragment CashOutBetTypeRestriction on CashOutBetTypeRestriction {\n  type\n  cashOutBetType\n}\n\nfragment CashOutRefundAmountRestriction on CashOutRefundAmountRestriction {\n  type\n  cashOutCalculatedRefundAmount\n  cashOutRefundAmount\n}\n\nfragment BetSelectionExistenceRestriction on BetSelectionExistenceRestriction {\n  type\n  marketId\n  oddId\n  sportEventId\n}"
        }
    }


async def handle_resp(resp: dict, session: Session):
    """Update bets from response."""
    if not conf.BetWhale.IS_ACTIVE:
        return

    txns = _parse_txns(resp)
    update_count = 0
    bets_to_update = session.query(Bet).filter(
        and_(
            Bet.is_winner.is_(None),
            # Bet.status.in_(["PENDING", "SUCCESS", "FAIL"]),
            Bet.book_id == Book.get_id_by_name(session, bw.SITE_NAME),
            Bet.bet_id.is_not(None),
        )
    ).all()
    for bet in bets_to_update:
        txn = txns.get(bet.bet_id)
        if not txn:
            # logger.info(f"Bet {bet.bet_id} not found in txns")
            continue

        bet.status = "SUCCESS"
        if txn["is_push"]:
            logger.info(f"Updating bet {bet} with outcome {txn['status']}")
            bet.is_winner = True
            bet.graded_status = "PUSH"
            bet.win_amount = txn["win_amount"]
            update_count += 1
        else:
            graded_status = "WIN" if txn["is_win"] else "LOSS"
            # logger.info(f"Updating bet {bet} with outcome {txn['outcome']}")
            bet.is_winner = txn["is_win"]
            bet.graded_status = graded_status
            bet.win_amount = txn["win_amount"]
            update_count += 1

    session.commit()
    logger.info(f"Page  1: {update_count} rows updated")


def _parse_txns(resp: dict) -> Dict:
    """Parse transactions from response.

    {"payload":{"data":{"bets":[
    {
        "id": "pzbiesq8S1es...",
        "type": "SINGLE",
        "status": "SETTLED",
        "stake": "100.00",
        "stakeInUsd": "100.00",
        "refundSum": "0.00",
        "refundSumInUsd": "0.00",
        "systemSizes": [1],
        "playerId": "",
        "createdAt": "2024-07-19T17:05:07+00:00",
        "updatedAt": "2024-07-19T21:16:57+00:00",
        "currencyCode": "USD",
        "freebetId": "",
        "betInsurance": None,
        "cashOutOrders": [],
        "declineReason": "",
    }
    ]}}}

    """
    txns = {}
    for txn in resp["payload"]["data"]["bets"]:
        bet_id = txn["id"]
        txns[bet_id] = {
            "status": txn["status"],
            "is_push": float(txn["stakeInUsd"]) == float(txn["refundSumInUsd"]),
            "is_win": float(txn["refundSumInUsd"]) > 0,
            "risked": float(txn["stakeInUsd"]),
            "win_amount": float(txn["refundSumInUsd"]),
            "decline_reason": txn["declineReason"],
        }
    return txns
