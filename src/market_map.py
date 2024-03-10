"""Map market names to a standardized name."""
from typing import Dict
from src.const import Market

# Capture 2-way arb opportunities
MARKET_MAP: Dict[str, str] = {
    # Bovada MoneyLines
    "3-way moneyline": Market.MONEYLINE,
    "fight winner": Market.MONEYLINE,
    "match winner": Market.MONEYLINE,

    # Bovada Spreads
    "goal spread": Market.SPREAD,
    "spread": Market.SPREAD,
    "point spread": Market.SPREAD,
    "point spread game": Market.SPREAD,
    "puck line": Market.SPREAD,
    "puck line game": Market.SPREAD,

    # Bovada Totals
    "total": Market.TOTAL,
    "total goals o/u": Market.TOTAL,
    "total rounds over/under": Market.TOTAL,

    # Bovada Other
    "to qualify": "To Qualify",
    "draw no bet": Market.DRAW_NO_BET,
    "draw no bet - 1st half": Market.DRAW_NO_BET,
    "draw no bet  - regulation time": Market.DRAW_NO_BET,
    "number of sets played": "Number of Sets Played",
    # Hockey
    "team scoring first wins game": "Team Scoring First Wins Game",
    "total shots on goal": "Total Shots On Goal",
    # "{TEAM_NAME} shots on goal": "Total Shots On Goal",
    # {TEAM_NAME} to score in both halves
    # Total Corners O/U - {TEAM NAME}
    # Total Bookings O/U - {TEAM_NAME}
    # Total Offsides - {TEAM_NAME}
    # Total Attempts - {TEAM_NAME/PLAYER_NAME}
    # Total Attempts On-Target - {TEAM_NAME/PLAYER_NAME}
    # Total Tackles - {TEAM_NAME/PLAYER_NAME}
    # Total Passes - {TEAM_NAME/PLAYER_NAME}
    # {TEAM_NAME} to keep a clean sheet
    # {TEAM_NAME} to record a shutout win

    "both teams to score": Market.BOTH_TEAMS_TO_SCORE,
    "both teams to score  - first half": Market.BOTH_TEAMS_TO_SCORE,
    "both teams to score  - Regulation Time": Market.BOTH_TEAMS_TO_SCORE,
    "both teams to score  - 1st period": Market.BOTH_TEAMS_TO_SCORE,
    "both teams to score  - 2nd period": Market.BOTH_TEAMS_TO_SCORE,
    "both teams to score  - 3rd period": Market.BOTH_TEAMS_TO_SCORE,
    "odd/even total points": Market.EVEN_ODD_TOTAL,
    "odd/even total points  - 1st half": Market.EVEN_ODD_TOTAL,
    "odd/even total points  - 1st quarter": Market.EVEN_ODD_TOTAL,
    "odd/even total points  - 2nd quarter": Market.EVEN_ODD_TOTAL,
    "odd/even total points  - 3rd quarter": Market.EVEN_ODD_TOTAL,
    "odd/even total points  - 4th quarter": Market.EVEN_ODD_TOTAL,
    "odd/even total goals": Market.EVEN_ODD_TOTAL,
    "even/odd total goals": Market.EVEN_ODD_TOTAL,
    "even/odd total goals  - 1st period": Market.EVEN_ODD_TOTAL,
    "even/odd total goals  - 2nd period": Market.EVEN_ODD_TOTAL,
    "even/odd total goals  - 3rd period": Market.EVEN_ODD_TOTAL,
    "will the game go to overtime?  - regulation time": "OverTime",
    "will the game go to overtime?": "OverTime",
    "will the game go to shootout?  - regulation time": "ShootOut",
    "team to score 1st goal": Market.TEAM_TO_SCORE_FIRST,
    "first team to score": Market.TEAM_TO_SCORE_FIRST,
    "last team to score": Market.TEAM_TO_SCORE_LAST,
    "to win both halves": Market.TO_WIN_BOTH_HALVES,
    "total corners": Market.CORNERS_TOTAL,
    "total corners  - first half": Market.CORNERS_TOTAL,
    "total corners handicap": Market.CORNERS_SPREAD,
    "total bookings under/over": Market.TOTAL_BOOKINGS,
    "total bookings under/over  - first half": Market.TOTAL_BOOKINGS,

    "runline": Market.SPREAD,
    # BetOnline MoneyLines

    # BetOnline Spreads

    # BetOnline Totals

    # BetOnline Other
    "clean sheet": Market.CLEAN_SHEET,
    "most corners": Market.MOST_CORNERS,
    "team scoring first to win game": "Team Scoring First Wins Game",
    "team to score first": Market.TEAM_TO_SCORE_FIRST,
    "team to score last": Market.TEAM_TO_SCORE_LAST,
    "time of first score": "Time of First Score",
    "game to go to overtime": "OverTime",
    "double chance": Market.DOUBLE_CHANCE,
    "corners result": Market.CORNERS_TOTAL,
    "3way handicap": Market.SPREAD,
    # Hockey
    "both teams to score in the 1st period": Market.BOTH_TEAMS_TO_SCORE,
    "final game total (ot/so included) - odd/even": Market.EVEN_ODD_TOTAL,
    "total cards": Market.TOTAL_BOOKINGS,
    # MMA
    "goes the distance": "Goes the Distance",
    "will the fight go the distance": "Goes the Distance",

    # EveryGame MoneyLines
    "game winner": Market.MONEYLINE,
    "to win fight": Market.MONEYLINE,
    "any set to nil": "",
    "1st half winner": Market.MONEYLINE,
    "2nd half winner": Market.MONEYLINE,
    "1st set winner": Market.MONEYLINE,
    "2nd set winner": Market.MONEYLINE,
    "1st period winner / end of 60 minutes winner": Market.MONEYLINE,

    # EveryGame Spreads
    "handicap": Market.SPREAD,
    "match handicap games": Market.SPREAD,

    # EveryGame Totals
    "alternate total games": Market.TOTAL,
    "total rounds": Market.TOTAL,
    "1st half goals 0.5": Market.TOTAL,
    "1st half goals 1.5": Market.TOTAL,
    "1st half goals 2.5": Market.TOTAL,
    "2nd half goals": Market.TOTAL,
    "match goals 1.5": Market.TOTAL,
    "match goals 2.5": Market.TOTAL,
    "match goals 3.5": Market.TOTAL,


    # EveryGame Other
    "first corner": Market.FIRST_CORNER,
    "penalty in match": Market.PENALTY_IN_MATCH,
    "hattrick in match": Market.HATTRICK,
    "to score a hat trick": Market.HATTRICK,
    "to keep a clean sheet": Market.CLEAN_SHEET,
    "number of corners": Market.CORNERS_TOTAL,
    "will there be a sending off (red card)?": Market.RED_CARD,
    "will the game go to shootout?": "ShootOut",


    # Bad markets to ignore
    "correct score": "",
    "half-time / full-time": "",
    "match result / both teams to score": "",
    "half time / full time": "",
    "highest scoring half": "",
    "margin of victory": "",
    "winning margin": "",
    "match result and both teams to score": "",
    "match result and o/u 1.5 goals": "",
    "match result and o/u 2.5 goals": "",
    "match result and o/u 3.5 goals": "",
    "match result and o/u 4.5 goals": "",
    "halftime / fulltime and exact goals": "",
    "halftime/fulltime & o/u 1.5 goals": "",
    "halftime/fulltime & o/u 2.5 goals": "",
    "halftime/fulltime & o/u 3.5 goals": "",
    "halftime/fulltime & o/u 4.5 goals": "",
    "halftime/fulltime and first half o/u 0.5 goals": "",
    "halftime/fulltime and first half o/u 1.5 goals": "",
    "halftime/fulltime and first half o/u 2.5 goals": "",
    "double chance and o/u 1.5 goals": "",
    "double chance and o/u 2.5 goals": "",
    "double chance and o/u 3.5 goals": "",
    "double chance and o/u 4.5 goals": "",

    "game specials": "",
    "both teams to score and o/u 2.5 goals": "",
    "anytime goal scorer": "",
    "player to score 1st goal": "",
    "last goal scorer": "",
    "1st goal & match result": "",
    "team to take 1st corner": "",
    "highest scoring period": "",
    "who will win the toss?" : "",
    "method of victory": "",
    "set correct score": "",
    "set correct score  - 1st set": "",
    "set betting": "",
    "round betting": "",
    "to assist a goal": "",
    "to score or assist a goal": "",
    "to score 2 or more goals": "",
    "half with most goals": "",
    "squares game (shots on goal)": "",
    "highest scoring quarter": "",
    "player stat specials": "",
    "first basket / exact method": "",
    "match correct score': "","
    "Correct Score After 2 Sets": "",
    "Correct Score After 3 Sets": "",
    "To Go To Extra Points": "",  # TODO

    "first basket / game winner parlay": "",
    "largest lead": "",
    "largest lead range": "",
    "to record a double-double": "",
    "to record a triple-double": "",
    "to score 10+ points": "",
    "to score 15+ points": "",
    "to score 20+ points": "",
    "to score 25+ points": "",
    "to score 30+ points": "",
    "to record 4+ rebounds": "",
    "to record 6+ rebounds": "",
    "to record 8+ rebounds": "",
    "to record 10+ rebounds": "",
    "to record 12+ rebounds": "",
    "to record 14+ rebounds": "",
    "to make 2+ three pointers": "",
    "to make 3+ three pointers": "",
    "to make 4+ three pointers": "",
    "to make 5+ three pointers": "",
    "to record 4+ assists": "",
    "to record 6+ assists": "",
    "to record 8+ assists": "",
    "to record 10+ assists": "",
    "squares game (fixed odds)": "",
    "scorecast (anytime gs) - barcelona": "",
    "scorecast (first gs) - barcelona": "",
    "to score a header": "",
    "to score from outside the penalty area": "",
    "race to 20": "",
    "race to 25": "",
    "race to 30": "",
    "race to 35": "",
    "race to 40": "",
    "race to 45": "",
    "race to 50": "",
    "race to 55": "",
    "race to 10": "",
    "race to 15": "",
    "which team wins the coin toss and match": "",
    "match specials": "",
    "match parlays": "",
    "man of the match": "",
    "to assist 2 or more goals": "",
    "round group betting - (10 rounds)": "",
    "when will the fight end - (10 rounds)": "",
    "when will the fight end - group betting - (10 rounds)": "",
    "requested specials": "",
}

# TODO
"""
 'To Assist 2 or more Goals'


[09:13:12] Warning: Couldn't match market: 'Runs At Fall of 1st Wicket - Delhi Capitals'
[09:13:12] Warning: Couldn't match market: 'Runs At Fall of 1st Wicket - UP Warriorz'

# Bovada Cricket

[09:13:12] Warning: Couldn't match market: 'Wicket in Over 1? - Delhi Capitals'
[09:13:12] Warning: Couldn't match market: 'Wicket in Over 1? - UP Warriorz'
[09:13:12] Warning: Couldn't match market: 'Wicket in Over 2? - Delhi Capitals'
[09:13:12] Warning: Couldn't match market: 'Wicket in Over 2? - UP Warriorz'
[09:13:12] Warning: Couldn't match market: 'Wicket in Over 3? - Delhi Capitals'
[09:13:12] Warning: Couldn't match market: 'Wicket in Over 3? - UP Warriorz'
[09:13:12] Warning: Couldn't match market: 'Wicket in Over 4? - Delhi Capitals'
[09:13:12] Warning: Couldn't match market: 'Wicket in Over 4? - UP Warriorz'
[09:13:12] Warning: Couldn't match market: 'Wicket in Over 5? - Delhi Capitals'
[09:13:12] Warning: Couldn't match market: 'Wicket in Over 5? - UP Warriorz'
[09:13:12] Warning: Couldn't match market: 'Wicket in Over 6? - Delhi Capitals'
[09:13:12] Warning: Couldn't match market: 'Wicket in Over 6? - UP Warriorz'
[09:13:06] Warning: Couldn't match market: 'Highest Individual Score'
[09:13:06] Warning: Couldn't match market: 'Highest Individual Score - Peshawar Zalmi'
[09:13:06] Warning: Couldn't match market: 'Highest Individual Score - Quetta Gladiators'
[09:13:06] Warning: Couldn't match market: 'Batsman Milestones'
[09:13:06] Warning: Couldn't match market: 'Boundary in Over 1? - Peshawar Zalmi'
[09:13:06] Warning: Couldn't match market: '4 Scored in Over 1? - Peshawar Zalmi'
[09:13:06] Warning: Couldn't match market: '6 Scored in Over 1? - Peshawar Zalmi'
[09:13:06] Warning: Couldn't match market: 'Boundary in Over 1? - Quetta Gladiators'
[09:13:06] Warning: Couldn't match market: '4 Scored in Over 1? - Quetta Gladiators'
[09:13:06] Warning: Couldn't match market: '6 Scored in Over 1? - Quetta Gladiators'
[09:13:06] Warning: Couldn't match market: 'Wicket in Over 1? - Peshawar Zalmi'
[09:13:06] Warning: Couldn't match market: 'Wicket in Over 1? - Quetta Gladiators'
[09:13:06] Warning: Couldn't match market: 'Wicket in Over 2? - Peshawar Zalmi'
[09:13:06] Warning: Couldn't match market: 'Wicket in Over 2? - Quetta Gladiators'
[09:13:06] Warning: Couldn't match market: 'Wicket in Over 3? - Peshawar Zalmi'
[09:13:06] Warning: Couldn't match market: 'Wicket in Over 3? - Quetta Gladiators'
[09:13:06] Warning: Couldn't match market: 'Wicket in Over 4? - Peshawar Zalmi'
[09:13:06] Warning: Couldn't match market: 'Wicket in Over 4? - Quetta Gladiators'
[09:13:06] Warning: Couldn't match market: 'Wicket in Over 5? - Peshawar Zalmi'
[09:13:06] Warning: Couldn't match market: 'Wicket in Over 5? - Quetta Gladiators'
[09:13:06] Warning: Couldn't match market: 'Wicket in Over 6? - Peshawar Zalmi'
[09:13:06] Warning: Couldn't match market: 'Wicket in Over 6? - Quetta Gladiators'
[09:13:06] Warning: Couldn't match market: 'First Ball Outcome'
[09:13:06] Warning: Couldn't match market: 'First Ball Outcome (2 Way)'
[09:13:06] Warning: Couldn't match market: 'First Scoring Shot Of The Match'
[09:13:06] Warning: Couldn't match market: 'Method of 1st Wicket '
[09:13:06] Warning: Couldn't match market: 'Method of 1st Wicket (2 Way)'
[09:13:06] Warning: Couldn't match market: 'Team To Hit The Most Sixes'
[09:13:06] Warning: Couldn't match market: 'Team To Hit The Most Sixes & Win The Match'
[09:13:06] Warning: Couldn't match market: 'Team To Hit The Most Fours'
[09:13:06] Warning: Couldn't match market: 'Highest Opening Partnership 2-way'
[09:13:06] Warning: Couldn't match market: 'Will A Fifty be Scored In The Match?'
[09:13:06] Warning: Couldn't match market: 'Will A Century Be Scored In The Match?'
[09:13:06] Warning: Couldn't match market: 'Peshawar Zalmi - Any batsman to score 100 or more?'
[09:13:06] Warning: Couldn't match market: 'Quetta Gladiators - Any batsman to score 100 or more?'
[09:13:06] Warning: Couldn't match market: 'Peshawar Zalmi - Any batsman to score 50 or more?'
[09:13:06] Warning: Couldn't match market: 'Quetta Gladiators - Any batsman to score 50 or more?'
[09:13:06] Warning: Couldn't match market: 'Team of Top Batsman'
[09:13:06] Warning: Couldn't match market: 'Most Run Outs (Batting)'
[09:13:06] Warning: Couldn't match market: 'To Go To a Super Over?'
[09:13:06] Warning: Couldn't match market: 'Runs At Fall of 1st Wicket - Peshawar Zalmi'
[09:13:06] Warning: Couldn't match market: 'Runs At Fall of 1st Wicket - Quetta Gladiators'
[09:13:06] Warning: Couldn't match market: 'Most Runs In A Single Over'
[09:13:06] Warning: Couldn't match market: 'Most Runs In A Single Over - Peshawar Zalmi'
[09:13:06] Warning: Couldn't match market: 'Most Runs In A Single Over - Quetta Gladiators'



# Hockey - Bovada? or Everygame?
[16:29:57] Warning: Couldn't match market: 'Who Will Score 2 Or More Goals'
[16:29:57] Warning: Couldn't match market: 'Who Will Score 3 Or More Goals'
[16:29:57] Warning: Couldn't match market: 'Goal In The First 4m 59s of The Period'
[16:29:57] Warning: Couldn't match market: 'Goal In The First 4m 59s of The Period'
[16:29:57] Warning: Couldn't match market: 'Goal In The First 4m 59s of The Period'
[16:29:57] Warning: Couldn't match market: 'Goal In The First 9m 59s of The Period'
[16:29:57] Warning: Couldn't match market: 'Goal In The First 9m 59s of The Period'
[16:29:57] Warning: Couldn't match market: 'Goal In The First 9m 59s of The Period'
[16:29:57] Warning: Couldn't match market: 'Team To Win Most Periods'
[16:29:57] Warning: Couldn't match market: 'Washington Capitals To Score A Goal In Each Period'
[16:29:57] Warning: Couldn't match market: 'Chicago Blackhawks To Score A Goal In Each Period'
[16:29:57] Warning: Couldn't match market: 'Washington Capitals To Win All Periods'
[16:29:57] Warning: Couldn't match market: 'Chicago Blackhawks To Win All Periods'
[16:29:57] Warning: Couldn't match market: 'Player To Record 1 Or More Points'
[16:29:57] Warning: Couldn't match market: 'Player To Record 2 Or More Points'
[16:29:57] Warning: Couldn't match market: 'Player To Record 3 Or More Points'
[16:29:57] Warning: Couldn't match market: 'Player To Record 1 Or More Assists'
[16:29:57] Warning: Couldn't match market: 'Player To Record 1 Or More Powerplay Points'
[16:29:57] Warning: Couldn't match market: 'Will Charlie Lindgren (WSH) Record A Shutout?'
[16:29:57] Warning: Couldn't match market: 'Will Petr Mrazek (CHI) Record A Shutout?'



"""