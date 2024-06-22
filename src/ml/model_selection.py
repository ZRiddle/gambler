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

from src.ml.portfolio_management import multi_kelly_bet

from sklearn.metrics import log_loss, accuracy_score

OUTCOME_COL = "outcome"
WIN_OUTCOME = "win"
LOSS_OUTCOME = "loss"
PUSH_OUTCOME = "push" # don't like 1, 0, 0.5 because float comparison is bad

# cols that uniquely identify a bet
BET_KEY_COLS = ["event_id", "outcome_id", "market", "book_id", "period"]

class Portfolio(object):
    """
    Class for keeping track of the actual portfolio itself. All state information should
    be contained in the portfolio object - other objects simply reference that.

    Basically just a wrapper around a pandas dataframe, with 
    an extra attribute for cash holdings.
    Doesn't do any of the actual bet selection, nor does it track the
    full history of portfolio holdings, just keeps track of
    the current state of the portfolio.
    """

    def __init__(self, initial_bankroll = 1):
        self.cash = initial_bankroll
        self.portfolio_value = initial_bankroll
        self.data = pd.DataFrame([], columns=[
            *BET_KEY_COLS, "bet_odds_decimal", "bet_amount", "payout_dt", "bet_dt",
        ])

    def place_bet(self, event_id: int, outcome_id: int, market: str, book_id: int,
                  period: str, bet_odds_decimal: float, 
                  payout_dt: str, bet_dt: str, bet_amount: float,):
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
        
        new_bet = {
            "event_id": event_id,
            "outcome_id": outcome_id,
            "market": market,
            "book_id": book_id,
            "period": period,
            "bet_odds_decimal": bet_odds_decimal,
            "payout_dt": payout_dt,
            "bet_dt": bet_dt,
            "bet_amount": bet_amount,
        }
        # add new bet to .data dataframe
        # TODO @JC: this is very inefficient - moving fast for now
        new_data = pd.DataFrame([new_bet])
        # print(new_data)
        self.data = pd.concat([self.data, new_data], ignore_index=True).reset_index(drop=True)
        self.cash -= bet_amount
        assert self.data["bet_amount"].isnull().sum() == 0, "NaNs in bet_amount column"

    def del_bet(self, event_id: int, outcome_id: int, book_id: int, market: str, period: str):
        """
        Removes a bet from the portfolio, and from the portfolio value. Does not
        return the bet amount to the cash holdings - that should be done by the
        BookSimulator.

        Args:
            event_id (int): ID of the event.
            outcome_id (int): ID of the outcome.
            market (str): Market for the bet.
        """
        bet_index = self.data[
            (self.data["event_id"] == event_id) &
            (self.data["outcome_id"] == outcome_id) &
            (self.data["market"] == market) &
            (self.data["book_id"] == book_id) &
            (self.data["period"] == period)
        ].index
        if not bet_index.empty:
            bet_value = self.data.loc[bet_index, "bet_amount"].sum()
            self.portfolio_value -= bet_value
            self.data = self.data.drop(bet_index)
        else:
            print(self.data)
            bet_key_dict = {
                "event_id": event_id,
                "outcome_id": outcome_id,
                "market": market,
                "book_id": book_id,
                "period": period,
            }
            raise ValueError(f"Bet {bet_key_dict} not found in the portfolio.")


class PortfolioManager(ABC):
    """
    Abstract base class for portfolio managers. 
    Maintain a portfolio of bets, and update it as new bets are made
    and old bets are paid out.
    """

    @abstractmethod
    def calculate_bets(self, upcoming_df):
        """
        Returns modified DataFrame with bet amounts calculated.

        Args:
            upcoming_df: DataFrame with columns 'bet_odds', 'no_vig_price'. Represents
                upcoming games to bet on.
        """
        raise NotImplementedError()

    def place_bets(self, upcoming_df: pd.DataFrame, portfolio: Portfolio):
        upcoming_df = self.calculate_bets(upcoming_df)
        upcoming_df["bet_amount"] = upcoming_df["p_bankroll"] * portfolio.cash
        if upcoming_df["bet_amount"].isnull().any():
            print(upcoming_df)
            print(portfolio.cash)
            raise ValueError("NaNs in bet_amount column.")
        for _, row in upcoming_df.iterrows():
            portfolio.place_bet(**row[[
                *BET_KEY_COLS, "bet_odds_decimal", "payout_dt", "bet_dt", "bet_amount",
            ]].to_dict())


class MultiKellyPortfolioManager(PortfolioManager):
    """
    Use an extension of the Kelly criterion to determine bet sizes. 
    """

    def __init__(self, max_bankroll_fraction=1):
        self.max_bankroll_fraction = max_bankroll_fraction

    def calculate_bets(self, upcoming_df: pd.DataFrame):
        return upcoming_df.assign(
            p_bankroll=multi_kelly_bet(upcoming_df, self.max_bankroll_fraction)
        )


class BookSimulator(object):
    """
    So BookSimulator iterates over times and passes upcoming 
    fights to PortfolioManager, then calculates returns from completed 
    matches from PortfolioManager's allocations. Record returns and 
    increment PortfolioManager's bankroll accordingly.
    """
    def __init__(self, portfolio_manager: PortfolioManager, history_df: pd.DataFrame):
        """
        portfolio_manager: PortfolioManager object
        history_df: pd.DataFrame with historical outcome of games. Contains columns:
            event_id, outcome_id, outcome, bet_dt, payout_dt
        """
        self.pm = portfolio_manager
        self.history_df = history_df.drop_duplicates(subset=BET_KEY_COLS)
        self._time_returns = [] # list of dicts with keys dt, cash, portfolio_value
        self._bet_returns = [] # list of dicts with keys event_id, outcome_id, bet_amount, payout, etc
        self.time_returns_df = None
        self.bet_returns_df = None

    def run(self):
        """
        Simulates betting and payouts over all datetimes in `history_df`.
        """
        portfolio = Portfolio()
        dt_range = sorted(
            set(self.history_df["bet_dt"].unique()) |
            set(self.history_df["payout_dt"].unique())
        )
        for curr_dt in tqdm(dt_range):
            # PM places new bets on upcoming games, updating portfolio
            # TODO @JC: is there a better way to identify "upcoming" games? Maybe we would have
            # placed the same bet at a different time...
            upcoming_df = self.history_df[
                self.history_df["bet_dt"] == curr_dt
            ]
            self.pm.place_bets(upcoming_df, portfolio)
            # Bets for current games are settled, updating portfolio
            self.settle_bets(curr_dt, portfolio)
        
        self.time_returns_df = pd.DataFrame(self._time_returns)
        self.bet_returns_df = pd.concat(self._bet_returns).sort_values("bet_dt")

    def settle_bets(self, curr_dt: pd.Timestamp, portfolio: Portfolio):
        """
        Settles bets in portfolio for games in portfolio that completed <= curr_dt. 
        Updates bankroll in portfolio and removes allocations for those completed.
        Updates record of returns.

        This function lives with BookSimulator: nobody else gets to calculate profits.
        """
        # get games that completed <= curr_dt
        completed_df = portfolio.data[
            (portfolio.data["payout_dt"] <= curr_dt)
        ]
        if completed_df.empty:
            return
        # look up outcomes for completed games
        completed_df = completed_df.merge(
            self.history_df[[*BET_KEY_COLS, OUTCOME_COL]],
            on=BET_KEY_COLS,
            how="inner"
        )
        win_mask = completed_df[OUTCOME_COL] == WIN_OUTCOME
        loss_mask = completed_df[OUTCOME_COL] == LOSS_OUTCOME
        push_mask = completed_df[OUTCOME_COL] == PUSH_OUTCOME
        assert (win_mask | loss_mask | push_mask).all()
        # print(completed_df)
        # calculate payouts
        completed_df["payout"] = (
            win_mask * (1 + completed_df["bet_odds_decimal"]) * completed_df["bet_amount"] +
            push_mask * completed_df["bet_amount"] +
            loss_mask * 0
        )
        # update bankroll
        portfolio.cash += completed_df["payout"].sum()
        portfolio.portfolio_value += completed_df["payout"].sum()
        # delete rows
        prev_portfolio_shape = portfolio.data.shape
        for _, row in completed_df.iterrows():
            portfolio.del_bet(**row[BET_KEY_COLS].to_dict())
        # check that portfolio shape is correct. We should be deleting
        # fights that were in our portfolio that have now been paid out.
        if portfolio.data.shape[0] != prev_portfolio_shape[0] - completed_df.shape[0]:
            raise ValueError(f"portfolio shape mismatch: previously {portfolio.data.shape}, \
                now {prev_portfolio_shape}, with {completed_df.shape} completed bets.")
        # record returns
        self._time_returns.append({
            "dt": curr_dt,
            "cash": portfolio.cash,
            "portfolio_value": portfolio.portfolio_value,
        })
        self._bet_returns.append(completed_df[[
            *BET_KEY_COLS, "bet_amount", "payout", "payout_dt", "bet_dt"
        ]])

    # def plot_returns(self):
    #     fig, ax = plt.subplots(1, 1, figsize=(12, 8))
    #     sns.lineplot(x="dt", y="cash", data=self.time_returns_df, ax=ax, label="Cash")
    #     sns.lineplot(x="dt", y="portfolio_value", data=self.time_returns_df, ax=ax, label="Portfolio Value")
    #     ax.set_title("Portfolio Returns")
    #     ax.set_ylabel("Value")
    #     ax.set_xlabel("Date")
    #     plt.show()