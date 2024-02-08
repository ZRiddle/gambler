from src import odds
from src.bet.utils import green
from src.db import *
from src.bovada import *
from src.bovada.scrape import parse_lines
from src.pod.fetch import find_matching_events

session = get_session()

alert = session.query(PodAlert).order_by(PodAlert.id.desc()).first()

def find_event_lines(session, alert):
    book_id = session.query(Book).filter(Book.name == "Bovada").first().id
    matches = find_matching_events(session, alert)
    match_event, score = matches[0]

    # TODO - logic using score

    json_data = get_event_data(match_event.bovada_link)
    # Parse lines
    event_data = json_data[0]["events"][0]
    lines = parse_lines(session, event_data, match_event, book_id, verbose=False)

    value_txt = ""
    if alert.points:
        value_txt = f" {alert.points}"

    print(
        f"Alert line: [{alert.market}{value_txt}]\t"
        f"{odds.guess_odds_type_to_american(alert.no_vig_price) }"
        f"| {alert.period} "
        f"| {alert.outcome} "
    )

    for line in lines:
        value_txt = ""
        if line.value:
            value_txt = f" {line.value}"
        if line.market == alert.market and line.value == alert.points:
            print(green(f"[{line.market}{value_txt}]\t{line.last_odds} | {alert.period} | {line.name}"))
        else:
            print(f"[{line.market}{value_txt}]\t{line.last_odds} | {alert.period} | {line.name}")
    return lines
