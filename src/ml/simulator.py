"""
Simulate various betting strats based on
- Sport/League/Book multipliers
- Limit
- Odds
- EV

"""

import dataclasses as dc
from typing import Optional

from src.db import *
from src.ml.processors import *

from src.bet_amount import GOOD_LEAGUES, SUPER_LEAGUES

_DEFAULT_SPORT_MULTS = {
    "Baseball": 1.5,
    "Basketball": 1.0,
    "Tennis": 1.0,
    "Hockey": 0.6,
    "Volleyball": 0.9,
    "Handball": 1.0,
    "Soccer": 1.0,
    "MMA": 0.2,
    "Football": 1.0,
}


@dc.dataclass
class BetParams:
    base_amount: float = 75.0  # Base bet amount
    max_odds: int = 600  # Don't bet above this amount
    max_bet_amount: float = 3000.0  # Don't bet above this amount
    # Sport Mults
    sport_mults: dict = dc.field(default_factory=lambda: _DEFAULT_SPORT_MULTS)
    # League Mults
    good_leagues_mult: float = 1.3  # Multiplier for good leagues
    super_leagues_mult: float = 3.0  # Multiplier for super leagues
    # Limit Mults
    limit_high_base: float = -21.7
    limit_high_mult: float = 3.12
    limit_low_base: float = -0.261
    limit_low_mult: float = 5.36e-4
    limit_low_mult2: float = 9.72e-8
    limit_mult_max: float = 10.0
    # EV Mults
    ev_base: float = 2.57
    ev_mult: float = 0.491
    ev_max: float = 0.15  # Any EV above this is considered sus


def get_mult_from_limit(bet_limit: pd.Series, params: BetParams) -> pd.Series:
    """Get multiplier based on bet limit.

    Simple functions to create continuous multiplier based on bet limit.
    """
    output = (
        params.limit_low_base +
        params.limit_low_mult * bet_limit +
        params.limit_low_mult2 * bet_limit**2
    )

    mask_gt_2000 = bet_limit > 2000
    output[mask_gt_2000] = params.limit_high_base + params.limit_high_mult * np.log(bet_limit[mask_gt_2000])
    output[output > params.limit_mult_max] = params.limit_mult_max
    return output


def get_mult_from_odds(bet_odds: pd.Series) -> pd.Series:
    """Convert to percent then divide by ratio of 0.5 so that 100-->1.0."""
    positive_odds = bet_odds > 0
    # First set output for negative odds
    output = bet_odds / (bet_odds - 100) / 0.5
    # Then set output for positive odds
    output[positive_odds] = 100 / (100 + bet_odds[positive_odds]) / 0.5
    return output


def get_mult_from_ev(ev: pd.Series, params: BetParams) -> pd.Series:
    """Get multiplier based on EV."""
    output = params.ev_base + params.ev_mult * np.log(ev)
    output[ev > params.ev_max] = 0.01
    return output


def get_league_mult(league_series: pd.Series, params: BetParams) -> pd.Series:
    output = np.ones(len(league_series))
    output[league_series.isin(GOOD_LEAGUES)] = params.good_leagues_mult
    output[league_series.isin(SUPER_LEAGUES)] *= params.super_leagues_mult
    return pd.Series(output)


def get_sport_mult(sport_series: pd.Series, params: BetParams) -> pd.Series:
    return sport_series.map(params.sport_mults).fillna(1.0)


def get_all_mults(df: pd.DataFrame, params: BetParams) -> pd.Series:
    """Apply all mults."""
    mult = (
        get_mult_from_limit(df["bet_limit"], params) *
        get_mult_from_odds(df["bet_odds"]) *
        get_mult_from_ev(df["ev"], params) *
        get_league_mult(df["league"], params) *
        get_sport_mult(df["sport"], params)
    )
    return mult


def get_data(book_ids: Optional[List[int]] = None) -> pd.DataFrame:
    """Get data."""
    if not book_ids:
        book_ids = [1, 3, 6, 7]
    with get_session() as session:
        bets = (
            session.query(Bet)
            .join(PodAlert, PodAlert.id == Bet.alert_id)
            .join(Line, Line.id == Bet.line_id)
            .filter(
                Bet.event_id,
                Bet.status == "SUCCESS",
                Bet.is_winner.is_not(None),
                Bet.to_win > 0,
                Bet.alert_id.is_not(None),
                Bet.alert_id > 0,
                Line.id.is_not(None),
                Bet.book_id.in_(book_ids),
                Bet.max_bet > 0,
                PodAlert.no_vig_price != 0,
                # Bet.created_at < dt.datetime.utcnow() - dt.timedelta(days=3)
            )
            .all()
        )
        data = []
        for bet in bets:
            data.append({
                "event_id": bet.event_id,
                "outcome_id": bet.line.outcome_id,
                "sport": bet.event.sport.name,
                "league": bet.event.league,
                "time_to_game": bet.alert.time_to_game_seconds,
                # "perc_change": bet.alert.perc_change,
                "period": bet.line.period,
                "market": bet.line.market,
                "bet_odds": bet.line.last_odds,
                "no_vig_price": bet.alert.no_vig_price,
                "book_id": bet.book_id,
                "bet_limit": bet.alert.bet_limit,
                "bet_amount": bet.bet_amount,
                "win_amount": bet.win_amount,
                "win_amount_mult": bet.win_amount / bet.bet_amount,
                "line_max_bet": bet.max_bet,
                "ev": odds.compute_ev_profit(int(bet.line.last_odds), int(bet.alert.no_vig_price))
            })
    output_df = pd.DataFrame(data)
    output_df["bet_amount_sim"] = output_df["bet_amount"]
    output_df["win_amount_sim"] = output_df["win_amount"]
    return output_df


def simulate_params(df, params: BetParams) -> pd.DataFrame:
    df["bet_amount_sim"] = params.base_amount * get_all_mults(df, params)
    # Cap bet_amount based on line_max_bet
    df["bet_amount_sim"] = df[["bet_amount_sim", "line_max_bet"]].min(axis=1)
    # Cap bet amount based on max_bet
    df.loc[df["bet_amount_sim"] > params.max_bet_amount, "bet_amount_sim"] = params.max_bet_amount
    # Zero out bets above max_odds
    df.loc[df["bet_odds"] > params.max_odds, "bet_amount_sim"] = 0.0
    # Win amount is adjusted based on the new bet amount
    df["win_amount_sim"] = df["bet_amount_sim"] * df["win_amount_mult"]
    return df


def eval_df(
    df_temp,
    params: BetParams = None,
    max_bet_list: list = None,
    base_amount_list: list = None,
) -> pd.DataFrame:
    if params is None:
        params = BetParams()
    if not max_bet_list:
        max_bet_list = [500, 1000, 1500, 2000, 3000, 5000]
    if not base_amount_list:
        base_amount_list = [100, 150, 200]
    #
    base_profit = df_temp["win_amount"].sum() - df_temp["bet_amount"].sum()
    base_bet_amount = df_temp["bet_amount"].sum()
    #
    print("Max\tAmt\tProfit\tBet\tProfit\tBetAmt\tProfit %")
    print("-"*55)
    print(
        f"Base\t"
        f"Base\t"
        f"{base_profit / 1000:.1f}k\t"
        f"{base_bet_amount / 1000:.0f}k\t"
        f"---\t"
        f"---\t"
        f"---\t"
    )
    output = []
    for max_bet in max_bet_list:
        params.max_bet_amount = max_bet
        for base_amt in base_amount_list:
            params.base_amount = base_amt
            df_temp = simulate_params(df_temp, params)
            profit = df_temp["win_amount_sim"].sum() - df_temp["bet_amount_sim"].sum()
            bet_amount = df_temp["bet_amount_sim"].sum()
            print(
                f"{max_bet}\t"
                f"{base_amt}\t"
                f"{profit/1000:.1f}k\t"
                f"{bet_amount/1000:.0f}k\t"
                f"{(profit-base_profit)/1000:.1f}k\t"
                f"{(bet_amount-base_bet_amount)/1000:.1f}k\t"
                f"{(profit-base_profit)/base_profit:.1%}\t"
            )
            output.append([
                max_bet, base_amt, profit, bet_amount, profit-base_profit,
                bet_amount-base_bet_amount, (profit-base_profit)/base_profit
            ])
            grp = df.groupby(["book_id", "sport"])[["bet_amount_sim", "win_amount_sim", "profit"]].sum()
            print(grp.win_amount_sim - grp.bet_amount_sim)
    return pd.DataFrame(output, columns=[
        "max_bet",
        "base_amt",
        "profit",
        "bet_amount",
        "profit_diff",
        "bet_amount_diff",
        "profit_perc",
    ])


df = get_data([6])

print(df.shape)


# Top leagues
df["profit"] = df["win_amount"] - df["bet_amount"]
grp = df.groupby("sport")["profit"].sum().sort_values(ascending=False)
print(grp.head(10))

eval_df(df)




# Try to backfill bet limits??
# df_mlb = df[(df.league == "MLB") & (df.book_id == 7)]
# df_mlb = df_mlb[~df_mlb.market.str.contains('Total -')]
# df_mlb = df_mlb[~(df_mlb.period == "1H")]
# grp = df_mlb.groupby(["book_id", "market", "bet_limit"])[["book_id"]].count()
# # grp.tail(50)


# Always max bet
df["bet_amount_sim"] = df["line_max_bet"]
df["win_amount_sim"] = df["bet_amount_sim"] * df["win_amount_mult"]
profit = df["win_amount_sim"].sum() - df["bet_amount_sim"].sum()


