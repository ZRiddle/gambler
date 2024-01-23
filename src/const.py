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