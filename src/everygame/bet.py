import time

import requests

from sqlalchemy.orm import Session

from src import odds
from src.db import Line, Bet, PodAlert, Book
from src.everygame import logger
from src.everygame import core as eg

# EveryGame Bet workflow
# 1. Add bet to betslip w/ line_id, amount, odds, and points
# 2. AcceptAll??
# 3. Place Bets

# Response to step 1
"""
{
  "SingleBets": [
    {
      "OptionID": 67413365,
      "Event": "Mount St Marys @ Rider",
      "Market": "Game Total",
      "Type": "Game Total",
      "Points": "146.5",
      "Related": false,
      "NonParlayable": false,
      "ToteBet": false,
      "OddsChanged": false,
      "PointsChanged": false,
      "Parlayed": null,
      "TeaseredPoints": "141.5",
      "BetID": 2,
      "Name": "Game Total OVER",
      "Odds": 1.9091,
      "OddsText": "-110",
      "MinStake": 1,
      "MaxStake": 550,
      "LimitExceeded": false,
      "Disabled": false,
      "MaxStakeConsumed": false,
      "MaxWinExceeded": false,
      "Stake": 100,
      "OddsDec": "1.90",
      "OddsFrc": "10/11",
      "OddsCnt": "-110"
    }
  ],
  "MultiBets": [],
  "ScorecastBets": [],
  "TeaserBets": [
    {
      "Line": "6.0",
      "LineText": "Spread AF 6.0, BK 4.0; Total AF 5.0, BK 5.0",
      "LineHtml": "Spread AF 6.0, BK 4.0<br/>Total AF 5.0, BK 5.0",
      "MinSelections": "2",
      "MaxSelections": "8",
      "PointsChanged": false,
      "BetID": 1,
      "Name": "1 Team",
      "Odds": 1.4,
      "OddsText": "-250",
      "MinStake": 1,
      "MaxStake": 5000,
      "LimitExceeded": false,
      "Disabled": true,
      "MaxStakeConsumed": false,
      "MaxWinExceeded": false,
      "Stake": null,
      "OddsDec": "1.40",
      "OddsFrc": "2/5",
      "OddsCnt": "-250"
    }
  ],
  "MaxWin": 100000,
  "MaxSelections": 14,
  "Balance": null,
  "HasNonCombinable": false,
  "PurchaseID": null
}
"""


# Response to step 3 from placing a bet
"""
{
  "SingleBets": [],
  "MultiBets": [],
  "ScorecastBets": [],
  "TeaserBets": [],
  "MaxWin": 100000,
  "MaxSelections": 14,
  "Balance": 512.83,
  "HasNonCombinable": false,
  "PurchaseID": 102000892
}
"""


# Response from txn history
# Need to use bs4
# <li class="pending">
# <li class="wonbet">
# <li class="lostbet">
