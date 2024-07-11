
import pandas as pd
import matplotlib.pyplot as plt

from src.db import *

qry = """
select

    case 
        when p.bet_limit <= 500 then 500
        when p.bet_limit <= 750 then 750
        when p.bet_limit <= 1000 then 1000
        when p.bet_limit <= 1500 then 1500
        when p.bet_limit <= 2000 then 2000
        when p.bet_limit <= 2500 then 2500
        when p.bet_limit <= 3000 then 3000
        else 5000 end bet_limit_grp,
    sum(win_amount - b.bet_amount) profit,
    count(1) num_bets
from bet b
    left join event e on b.event_id = e.id
    left join sport s on e.sport_id = s.id
    left join line l on b.line_id = l.id
    left join pod_alert p on b.alert_id = p.id
where status = 'SUCCESS'
  and is_winner is not null
  and p.bet_limit > 0
group by bet_limit_grp
order by bet_limit_grp desc
;
"""


def plot_profit_by_bet_limit():
    with get_session() as session:
        df = pd.read_sql(qry, session.bind)

    df["profit_cml"] = df.profit.cumsum()

    fig, ax = plt.subplots()
    ax.plot(df.bet_limit_grp.astype(str), df.profit_cml, label="Profit")
    ax.set_xlabel("Bet Limit")
    ax.set_ylabel("Cumulative Profit")
    plt.show()


if __name__ == "__main__":
    plot_profit_by_bet_limit()
