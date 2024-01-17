from typing import List

from src.betting_data import BettingData
from src import odds
from src.websites import markets
from src.websites.bovada import Bovada
from src.websites.betonline import BetOnline


# Search comparisons
# Need to match event and market and switch line
def find_matches(data1: List[BettingData], data2: List[BettingData]):
    matches = []
    d1_copy = data1.copy()
    d2_copy = data2.copy()

    while len(d1_copy) > 0:
        row = d1_copy.pop(0)
        new_match = []

        for i in range(len(d2_copy)):
            if d2_copy[i].event == row.event and d2_copy[i].market == row.market and d2_copy[i].line != row.line:
                row2 = d2_copy.pop(i)
                new_match = [row, row2]
                matches.append(new_match)
                break

    return matches


# Search for matches
market = markets.COLLEGE_BASKETBALL

bovada = Bovada()
betonline = BetOnline()

_ = bovada.fetch_data(market)
_ = betonline.fetch_data(market)

matches = find_matches(bovada.data, betonline.data)

returns = [odds.compute_match_bet(m[0].odds, m[1].odds) for m in matches]
print(sorted(returns)[::-1][:10])
