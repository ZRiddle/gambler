"""

* Start from a fixed portfolio
* Separate the model from the portfolio manager from the book simulator

Separation of concerns:

Quant -> PortfolioManager <-> Portfolio <-> BookSimulator

1. Quant sends probs, scores to PM
2. PM submits orders based on existing bankroll, recorded in the Portfolio class
3. Portfolio bets are decided by the BookSimulator, Portfolio's bankroll is updated, bets are closed

All state information is contained in the portfolio object!

PortfolioManager should really just be a static function that just takes a Portfolio class and a vector of 
probs for new games, and updates accordingly.
"""

import pandas as pd
import numpy as np
# import matplotlib.pyplot as plt 
# import seaborn as sns 
from abc import ABC, abstractmethod
from tqdm import tqdm
import heapq

from src.ml.portfolio_management import multi_kelly_bet


BET_OUTCOME_COL = "outcome"
WIN_OUTCOME = "win"
LOSS_OUTCOME = "loss"
PUSH_OUTCOME = "push" # don't like 1, 0, 0.5 because float comparison is bad

BET_PAYOUT_PER_DOLLAR_COL = "actual_payout_per_dollar"

BET_ID_COL = "bet_id"
MAX_BET_COL = "max_bet"

# useful for the history_df
HISTORY_COLS = [BET_ID_COL, "event_id", "outcome_id", "market", "book_id", "period", "bet_dt"]

class Portfolio(object):
    """
    Class for keeping track of the actual portfolio itself. All state information should
    be contained in the portfolio object - other objects simply reference that.

    Data is stored as a dict for fast lookups. The Portfolio doesn't know when bets are 
    due to be paid out - that's the job of the BookSimulator.

    Doesn't do any of the actual bet selection, nor does it track the
    full history of portfolio holdings, just keeps track of
    the current state of the portfolio.
    """

    def __init__(self, initial_bankroll = 1):
        self.cash = initial_bankroll
        self.portfolio_value = initial_bankroll
        self.data = dict()


    def place_bet(self, bet_id: int, bet_amount: float, max_bet: float = None):
        """
        Adds a bet to the portfolio. This subtracts the bet amount from the cash holdings,
        but the portfolio value is not updated until the bet is settled.

        Args:
            event_id (int): ID of the event.
            outcome_id (int): ID of the outcome.
            market (str): Market for the bet. eg Spread, Moneyline, etc.
            book_id (int): ID of the sportsbook.
            period (str): Period of the game. eg Game, Reg, 1H, etc.
            bet_odds_decimal (float): Decimal Odds for the bet.
            payout_dt (str): Date and time of the bet payout.
            bet_dt (str): Date and time the bet was placed.
            bet_amount (float): Amount of money placed on the bet.

        Raises:
            ValueError: If the bet amount exceeds the available cash.
        """
        if bet_amount > self.cash:
            raise ValueError("Bet amount exceeds available cash.")
        if max_bet is not None and bet_amount > max_bet:
            raise ValueError(f"Bet amount exceeds max_bet. bet_amount: {bet_amount}, max_bet: {max_bet}")
        self.data[bet_id] = bet_amount
        self.cash -= bet_amount

    def place_bets_batch(self, bets_df: pd.DataFrame):
        """
        Place multiple bets at once. This is faster than placing them one by one.
        
        Args:
            bets_df: DataFrame with columns 'event_id', 'outcome_id', 'market', 'book_id',
                'period', 'bet_odds_decimal', 'payout_dt', 'bet_dt', 'bet_amount'
        """
        self.data.update(
            # TODO is this made more efficient by using bets_df[[BET_ID_COL, "bet_amount"]].set_index(BET_ID_COL).to_dict()?
            bets_df.set_index(BET_ID_COL)["bet_amount"].to_dict()
        )
        self.cash -= bets_df["bet_amount"].sum()

    def settle_bet(self, bet_id: int, actual_payout_per_dollar: float):
        """
        Removes a bet from the portfolio, and updates the portfolio value and cash holdings.

        Returns the payout for the bet (wager + profit, So 0 if loss).
        """
        bet_amount = self.data.pop(bet_id)
        if bet_amount is None:
            raise ValueError(f"Bet {bet_id} not found in the portfolio.")

        payout = bet_amount * actual_payout_per_dollar
        self.cash += payout
        self.portfolio_value += (payout - bet_amount)
        return bet_amount, payout
    
    def settle_bets_batch(self, bets_df: pd.DataFrame):
        """
        Settle multiple bets at once. This is faster than settling them one by one.

        Args:
            bets_df: DataFrame with columns 'event_id', 'outcome_id', 'market', 'book_id',
                'period', 'bet_dt', 'actual_payout_per_dollar'
        """
        actual_payouts = bets_df[BET_PAYOUT_PER_DOLLAR_COL] * bets_df["bet_amount"]
        self.cash += actual_payouts.sum()
        self.portfolio_value += (actual_payouts.sum() - bets_df["bet_amount"].sum())
        for _, row in bets_df.iterrows():
            self.data.pop(row["bet_id"])
        return bets_df[[BET_ID_COL, BET_PAYOUT_PER_DOLLAR_COL]].assign(payout=actual_payouts)
    

class PortfolioManager(ABC):
    """
    Abstract base class for portfolio managers. 
    Maintain a portfolio of bets, and update it as new bets are made
    and old bets are paid out.
    """

    def __init__(self, use_max_bet=False):
        """
        Args:
            use_max_bet: If True, limit bet amounts to max_bet column. Throw error if max_bet not available.
        """
        self.use_max_bet = use_max_bet

    @abstractmethod
    def calculate_bets(self, upcoming_df, portfolio: Portfolio):
        """
        Returns modified DataFrame with bet_amount calculated.
        If use_max_bet is True, limit bet amounts to max_bet column. Throw error if max_bet not available.

        Args:
            upcoming_df: DataFrame with columns 'bet_odds', 'no_vig_price'. Represents
                upcoming games to bet on.

        Returns:
            DataFrame with columns 'bet_amount' added.
        """
        raise NotImplementedError()

    def place_bets(self, upcoming_df: pd.DataFrame, portfolio: Portfolio):
        if upcoming_df.empty:
            return
        upcoming_df = self.calculate_bets(upcoming_df, portfolio)
        if upcoming_df["bet_amount"].isnull().any():
            print(upcoming_df)
            print(portfolio.cash)
            raise ValueError("NaNs in bet_amount column.")
        # portfolio.place_bets_batch(upcoming_df)
        bet_cols = [
            BET_ID_COL, "bet_amount",
        ]
        if self.use_max_bet:
            bet_cols.append(MAX_BET_COL)
        for _, row in upcoming_df.iterrows():
            portfolio.place_bet(**row[bet_cols].to_dict())


class MultiKellyPortfolioManager(PortfolioManager):
    """
    Use an extension of the Kelly criterion to determine bet sizes. 
    """

    def __init__(self, max_bankroll_fraction=1, shrinkage=1, use_max_bet=False):
        """
        Args:
            max_bankroll_fraction: Maximum fraction of the bankroll to bet on a single bet_dt.
            shrinkage: Fraction of the calculated bet to actually bet.
            use_max_bet: If True, limit bet amounts to max_bet column. Throw error if max_bet not available.
        """
        self.max_bankroll_fraction = max_bankroll_fraction
        assert 0 < shrinkage <= 1, "Shrinkage must be between 0 and 1."
        self.shrinkage_fraction = shrinkage
        self.use_max_bet = use_max_bet

    def calculate_bets(self, upcoming_df: pd.DataFrame, portfolio: Portfolio):
        p_bankroll = multi_kelly_bet(upcoming_df, self.max_bankroll_fraction)
        p_bankroll_shrunk = p_bankroll * self.shrinkage_fraction
        bet_amount = p_bankroll_shrunk * portfolio.cash
        if self.use_max_bet:
            bet_amount = np.minimum(bet_amount, upcoming_df[MAX_BET_COL])
        return upcoming_df.assign(
            bet_amount=bet_amount,
            p_bankroll=p_bankroll, # for debugging
        )
    

class BookSimulator(object):
    """
    So BookSimulator iterates over times and passes upcoming 
    matches to PortfolioManager, then calculates returns from completed 
    matches from PortfolioManager's allocations. Record returns and 
    increment PortfolioManager's bankroll accordingly.
    """
    def __init__(self, portfolio_manager: PortfolioManager, history_df: pd.DataFrame, initial_bankroll=1, use_max_bet=False):
        """
        portfolio_manager: PortfolioManager object
        history_df: pd.DataFrame with historical outcome of games. Contains columns:
            bet_id, event_id, outcome_id, period, bet_dt, payout_dt, actual_payout_per_dollar
        use_max_bet: if True, limit bet amounts to max_bet column. Throw error if max_bet not available.
        """
        self.pm = portfolio_manager
        self.history_df = history_df
        self.initial_bankroll = initial_bankroll
        self.use_max_bet = use_max_bet
        if use_max_bet:
            assert MAX_BET_COL in self.history_df.columns, "max_bet column required for max_bet usage."
            assert self.history_df[MAX_BET_COL].notnull().all(), "max_bet column must not have NaNs."
        self._time_returns = [] # list of dicts with keys dt, cash, portfolio_value
        self._bet_returns = [] # list of dicts with keys event_id, outcome_id, bet_amount, payout, etc
        self.time_returns_df = None
        self.bet_returns_df = None
        self.daily_returns_df = None
        # priority queue of (payout_dt, bet) tuples
        # Use this to get bets that are due to be paid out
        self._bet_pq = None
        self._history_cols = [*HISTORY_COLS, BET_PAYOUT_PER_DOLLAR_COL]
        if self.use_max_bet:
            self._history_cols.append(MAX_BET_COL)

    def _build_pq(self):
        """
        Build the priority queue of bets for faster access. Order bets by payout_dt.

        _bet_pq is a heap of tuples (payout_dt, pd.DataFrame of bet_ids for that payout_dt)
        """
        self._bet_pq = list(self.history_df.groupby("payout_dt")[BET_ID_COL])
        heapq.heapify(self._bet_pq)

    def run(self):
        """
        Simulates betting and payouts over all datetimes in `history_df`.
        """
        portfolio = Portfolio(self.initial_bankroll)
        dt_range = sorted(
            set(self.history_df["bet_dt"].unique()) |
            set(self.history_df["payout_dt"].unique())
        )
        upcoming_games = dict(list(self.history_df.groupby("bet_dt")))
        payout_dates = self.history_df["payout_dt"].unique()
        self._build_pq()

        for curr_dt in tqdm(dt_range):
            # PM places new bets on upcoming games, updating portfolio
            if curr_dt in upcoming_games:
                self.pm.place_bets(upcoming_games[curr_dt], portfolio)
            
            # Bets for current games are settled, updating portfolio
            if curr_dt in payout_dates:
                self.settle_bets(curr_dt, portfolio)
        
        self.time_returns_df = pd.DataFrame(self._time_returns)
        self.bet_returns_df = pd.DataFrame(self._bet_returns).sort_values("bet_dt")
        temp_daily_returns = self.time_returns_df.assign(
            date=self.time_returns_df["dt"].dt.date
        )
        self.daily_returns_df = temp_daily_returns.groupby("date").agg({
            "cash": "last",
            "portfolio_value": "last",
        }).reset_index()

    def get_completed_bets(self, curr_dt) -> pd.DataFrame:
        """
        Yield bets that have payout_dts <= curr_dt.
        """
        result = []
        while self._bet_pq and self._bet_pq[0][0] <= curr_dt:
            # earliest bet is at the head of the pq
            _, batch_df = heapq.heappop(self._bet_pq)
            result.append(batch_df)
        return pd.concat(result)


    def settle_bets(self, curr_dt: pd.Timestamp, portfolio: Portfolio):
        """
        Settles bets in portfolio for games in portfolio that completed <= curr_dt. 
        Updates bankroll in portfolio and removes allocations for those completed.
        Updates record of returns.

        This function lives with BookSimulator: nobody else gets to calculate profits.
        """
        # get games that completed <= curr_dt
        completed_bet_ids = self.get_completed_bets(curr_dt)
        if completed_bet_ids.empty:
            return
        # look up outcomes for completed games
        completed_df = self.history_df.loc[self.history_df[BET_ID_COL].isin(completed_bet_ids), self._history_cols]
        prev_portfolio_size = len(portfolio.data)
        
        for _, row in completed_df.iterrows():
            bet_amount, curr_payout = portfolio.settle_bet(
                **row[[BET_ID_COL, BET_PAYOUT_PER_DOLLAR_COL]].to_dict()
            )
            curr_bet_returns = {
                **row.to_dict(),
                "bet_amount": bet_amount,
                "payout": curr_payout,
                "payout_dt": curr_dt,
            }
            self._bet_returns.append(curr_bet_returns)

        # check that portfolio shape is correct. We should be deleting
        # games that were in our portfolio that have now been paid out.
        if len(portfolio.data) != prev_portfolio_size - completed_df.shape[0]:
            raise ValueError(f"portfolio shape mismatch: previously {prev_portfolio_size}, \
                now {len(portfolio.data)}, with {completed_df.shape[0]} completed bets.")
        # record returns
        self._time_returns.append({
            "dt": curr_dt,
            "cash": portfolio.cash,
            "portfolio_value": portfolio.portfolio_value,
        })

        # assert len(self.get_completed_bets(curr_dt)), "Completed bets not removed."