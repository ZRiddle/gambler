"""
Simulate various betting strats based on
- Sport/League/Book multipliers
- Limit
- Odds
- EV

"""

import dataclasses as dc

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
    good_leagues_mult: float = 1.3  # Multiplier for good leagues
    super_leagues_mult: float = 3.0  # Multiplier for super leagues
    max_odds: int = 550  # Don't bet above this amount
    limit_high_base: float = -21.7
    limit_high_mult: float = 3.12
    limit_low_base: float = -0.261
    limit_low_mult: float = 5.36e-4
    limit_low_mult2: float = 9.72e-8
    limit_mult_max: float = 10.0
    odds_base: float = 1.14
    odds_mult: float = -1.83e-3
    odds_mult2: float = -1.33e-6
    odds_mult_max: float = 1.6
    ev_base: float = 2.57
    ev_mult: float = 0.491
    ev_max: float = 0.15  # Any EV above this is considered sus
    sport_mults: dict = dc.field(default_factory=lambda: _DEFAULT_SPORT_MULTS)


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


def get_mult_from_odds(bet_odds: pd.Series, params: BetParams) -> pd.Series:
    """Get multiplier based on odds."""
    output = (
        params.odds_base -
        params.odds_mult * bet_odds -
        params.odds_mult2 * bet_odds**2
    )
    output[output > params.odds_mult_max] = params.odds_mult_max
    return output


def get_mult_from_ev(ev: pd.Series, params: BetParams) -> pd.Series:
    """Get multiplier based on EV."""
    output = params.ev_base + params.ev_mult * np.log(ev)
    output[ev > params.ev_max] = 0.02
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
        get_mult_from_odds(df["bet_odds"], params) *
        get_mult_from_ev(df["ev"], params) *
        get_league_mult(df["league"], params) *
        get_sport_mult(df["sport"], params)
    )
    return mult


def get_data() -> pd.DataFrame:
    """Get data."""
    with get_session() as session:
        bets = (
            session.query(Bet)
            .join(PodAlert, PodAlert.id == Bet.alert_id)
            .join(Line, Line.id == Bet.line_id)
            .filter(
                Bet.event_id,
                Bet.is_winner.is_not(None),
                Bet.to_win > 0,
                Bet.odds <= 350,
                Bet.alert_id.is_not(None),
                Bet.alert_id > 0,
                PodAlert.bet_limit >= 1000,
                Line.id.is_not(None),
                Bet.created_at < dt.datetime.utcnow() - dt.timedelta(days=3)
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
                "time_to_game": bet.alert.time_to_game_seconds/60/60,
                # "perc_change": bet.alert.perc_change,
                "period": bet.line.period,
                "market": bet.line.market,
                "bet_odds": bet.line.last_odds,
                "no_vig_price": bet.alert.no_vig_price,
                "book_id": bet.book_id,
                "bet_limit": bet.alert.bet_limit,
                "bet_amount": bet.bet_amount,
                "win_amount": bet.win_amount,
                "line_max_bet": bet.max_bet,
                "ev": odds.compute_ev_profit(int(bet.line.last_odds), int(bet.alert.no_vig_price))
            })
    return pd.DataFrame(data)


def simulate_mult(df, mult: float, max_bet: float):
    df["bet_amount_sim"] = df["bet_amount"] * mult
    # Cap bet_amount based on line_max_bet
    df["bet_amount_sim"] = df[["bet_amount_sim", "line_max_bet"]].min(axis=1)
    # Cap bet amount based on max_bet
    df.loc[df["bet_amount_sim"] > max_bet, "bet_amount_sim"] = max_bet
    # Win amount is adjusted based on the new bet amount
    df["win_amount_sim"] = df["bet_amount_sim"] * (df["win_amount"] / df["bet_amount"])
    return df


def eval_df(
    df_temp,
    mult_list: list = None,
    max_bet_list: list = None,
) -> pd.DataFrame:
    if not mult_list:
        mult_list = [1.0, 2.0, 3.0, 5.0, 10, 100, 1000, 10000]
    if not max_bet_list:
        max_bet_list = [2000, 3000, 4500, 5000, 5500, 6000, 7000, 10000]
    # df_temp = df[df.league == league].copy()
    #
    base_profit = df_temp["win_amount"].sum() - df_temp["bet_amount"].sum()
    base_bet_amount = df_temp["bet_amount"].sum()
    #
    print("Max\tMult\tProfit\tBet\tProfit\tBetAmt\tProfit %")
    print("-"*55)
    output = []
    for max_bet in max_bet_list:
        for mult in mult_list:
            df_temp = simulate_mult(df_temp, mult, max_bet)
            profit = df_temp["win_amount_sim"].sum() - df_temp["bet_amount_sim"].sum()
            bet_amount = df_temp["bet_amount_sim"].sum()
            print(
                f"{max_bet}\t"
                f"{mult}\t"
                f"{profit/1000:.1f}k\t"
                f"{bet_amount/1000:.0f}k\t"
                f"{(profit-base_profit)/1000:.1f}k\t"
                f"{(bet_amount-base_bet_amount)/1000:.1f}k\t"
                f"{(profit-base_profit)/base_profit:.1%}\t"
            )
            output.append([
                max_bet, mult, profit, bet_amount, profit-base_profit,
                bet_amount-base_bet_amount, (profit-base_profit)/base_profit
            ])
    return pd.DataFrame(output, columns=[
        "max_bet",
        "mult",
        "profit",
        "bet_amount",
        "profit_diff",
        "bet_amount_diff",
        "profit_perc",
    ])


df = get_data()


df = df.loc[df.book_id.isin([3, 7])]
df = df[df.line_max_bet > 0]
print(df.shape)


df["bet_amount_sim"] = df["bet_amount"]
df["win_amount_sim"] = df["win_amount"]


# Top leagues
df["profit"] = df["win_amount"] - df["bet_amount"]
grp = df.groupby("league")["profit"].sum().sort_values(ascending=False)
print(grp.head(10))


league_sims = []
for league in ["MLB"]:
    print(f"\n{league}")
    df_t = eval_df(
        df.loc[df.league == league].copy(),
        # mult_list=[1.0, 2.7],
        # max_bet_list=[2500, 3000, 3500],
    )
    league_sims.append(df_t)
    print(f"\n~{league}")
    df_t = eval_df(
        df.loc[df.league != league].copy(),
        # mult_list=[1.0, 2.7],
        # max_bet_list=[2500, 3000, 3500],
    )
    league_sims.append(df_t)

df_mlb = league_sims[0]
df_mlb.sort_values("profit_diff", ascending=False).head(10)


# Try to backfill bet limits??

df = df.loc[df.book_id.isin([3, 7])]
df_mlb = df[df.league == "MLB"]
df_mlb = df_mlb[~df_mlb.market.str.contains('Total -')]
grp = df_mlb.groupby(["book_id", "period", "market", "bet_limit"])[["book_id"]].count()
grp.tail(50)

