import os

# Project paths — single source of truth
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(PROJECT_ROOT, "data")
DB_PATH = os.path.join(DATA_DIR, "bet.db")
TOKEN_DIR = os.path.join(DATA_DIR, "tokens")


def token_path(book_name: str) -> str:
    """Return the auth-token file path for a given book/service."""
    return os.path.join(TOKEN_DIR, f".{book_name.lower()}_auth_token")


class Market:
    SPREAD = "Spread"
    MONEYLINE = "MoneyLine"
    TOTAL = "Total"

    SET_SPREAD = "Set Spread"
    SET_TOTAL = "Set Total"

    ROUND_SPREAD = "Round Spread"
    ROUND_TOTAL = "Round Total"

    TOTAL_180S = "Total 180s"
    TOTAL_TIE_BREAKS = "Total Tie Breaks"

    BOTH_TEAMS_TO_SCORE = "Both Teams to Score"
    TEAM_TO_SCORE_FIRST = "Team to Score First"
    TEAM_TO_SCORE_LAST = "Team to Score Last"
    TO_WIN_BOTH_HALVES = "To Win Both Halves"
    TO_SCORE_BOTH_HALVES = "To Score Both Halves"
    DOUBLE_CHANCE = "Double Chance"
    DRAW_NO_BET = "Draw No Bet"
    EVEN_ODD_TOTAL = "Even/Odd Total"

    CORNERS_MONEYLINE = "Corners MoneyLine"
    CORNERS_TOTAL = "Corners Total"
    MOST_CORNERS = "Most Corners"
    FIRST_CORNER = "First Corner"
    CORNERS_SPREAD = "Corners Spread"
    CLEAN_SHEET = "Clean Sheet"

    PENALTY_IN_MATCH = "Penalty in Match"
    HATTRICK = "HatTrick"
    RED_CARD = "Red Card"
    OVERTIME = "Overtime"
    SHOOTOUT = "Shootout"
    MONEYLINE_SHOTS_ON_GOAL = "MoneyLine Shots on Goal"
    TOTAL_SHOTS_ON_GOAL = "Total Shots on Goal"
    SPREAD_SHOTS_ON_GOAL = "Spread Shots on Goal"

    BOOKINGS_TOTAL = "Total Bookings"
    BOOKINGS_SPREAD = "Bookings Spread"
    BOOKINGS_MONEYLINE = "Bookings MoneyLine"
    TOTAL_ATTEMPTS = "Total Attempts"
    TOTAL_ATTEMPTS_ON_TARGET = "Total Attempts on Target"
    TOTAL_TACKLES = "Total Tackles"
    TOTAL_OFFSIDES = "Total Offsides"
    TOTAL_PASSES = "Total Passes"

    TOTAL_TAKEDOWNS = "Total TakeDowns"
    TOTAL_STRIKES = "Total Strikes"

    GOES_THE_DISTANCE = "Goes The Distance"

    # Baseball
    RUN_SCORED_BOOL = "Run Scored Bool"
    TOTAL_BASES = "Total Bases"
    TOTAL_HITS = "Total Hits"
    TOTAL_HITS_ALLOWED = "Total Hits Allowed"
    TOTAL_EARNED_RUNS = "Total Runs"
    TOTAL_PITCHER_WALKS = "Total Pitcher Walks"
    TOTAL_STRIKEOUTS = "Total Strikeouts"
    TOTAL_PITCHER_OUTS = "Total Pitcher Outs"
    TOTAL_HRE = "Total H+R+E"


CSV_FILENAME = "data.csv"
HISTORY_FILENAME = "history.json"
BASE_URL = "https://www.bovada.lv/services/sports/event/coupon/events/A/description/basketball/college-basketball?marketFilterId=def&preMatchOnly=true&eventsLimit=5000&lang=en"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/75.0.3770.142 Safari/537.36",
    "Dnt": "1",
    "Gsetting": "bolnasite",
}
EVEN_MATCHES = ["EVEN", "Ev"]

# If there are a lot of options for a line, take the top X rows and ignore the others.
TOP_N_ROWS = 7

TQDM_BAR_FORMAT = '{desc}{percentage:4.0f}%|{bar:30}{r_bar}'