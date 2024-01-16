CSV_FILENAME = "data.csv"
HISTORY_FILENAME = "history.json"
BASE_URL = "https://www.bovada.lv/services/sports/event/coupon/events/A/description/politics/us-politics?marketFilterId=rank&preMatchOnly=true&eventsLimit=50&lang=en"
HEADERS = {
    "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/75.0.3770.142 Safari/537.36",
    "dnt": "1",
    "gsetting": "bolnasite",
}
EVEN = "EVEN"

# If there are a lot of options for a line, take the top X rows and ignore the others.
TOP_N_ROWS = 7
