from typing import List
from src.utils import odds


def parse_lines(bet_text: List[str]):
    """Parse bet lines.

    Order is Point Spread, MoneyLine, Total for each team
    Input: [
        '301', 'Houston Texans', '+9½ -110', '+338', 'O\xa043½\xa0\n-110', 'O\xa017½\xa0\n-135\n\nU\xa017½\xa0\n+105',
        '302', 'Baltimore Ravens', '-440', 'U\xa043½\xa0\n-110', 'O\xa027½\xa0\n-110\n\nU\xa027½\xa0\n-120',
    ]
    Sports with Draw look like:
    Input: [
        '222685', 'Italy', '0, -½ -130', '+115', 'O\xa02\xa0\n-130', 'O\xa01½\xa0\n+160\n\nU\xa01½\xa0\n-190',
        '222686', 'Ecuador', '0, +½ +100', '+260', 'U\xa02\xa0\n+100', 'O\xa0½\xa0\n-165\n\nU\xa0½\xa0\n+135',
        'Draw', '', 'Draw', '', '+205', ''
    ]
    """
    output = [
        {
            "Id": bet_text[0],
            "Team": bet_text[1],
            "Spread": _parse_point_spread(bet_text[2], bet_text[1]),
            "MoneyLine": {
                "line": bet_text[1],
                "odds": odds.guess_odds_type_to_american(float(bet_text[3])) if bet_text[3] else 0,
                "value": 0,
            },
            "Total": _parse_total(bet_text[4])
        },
        {
            "Id": bet_text[6],
            "Team": bet_text[7],
            "Spread": _parse_point_spread(bet_text[8], bet_text[7]),
            "MoneyLine": {
                "line": bet_text[7],
                "odds": odds.guess_odds_type_to_american(float(bet_text[9])) if bet_text[9] else 0,
                "value": 0,
            },
            "Total": _parse_total(bet_text[10])
        },
    ]
    if "Draw" in bet_text:
        output.append({
            "MoneyLine": {
                "line": "Draw",
                "odds": odds.guess_odds_type_to_american(float(bet_text[-2])) if bet_text[-2] else 0,
                "value": 0,
            },
            "Spread": {},
            "Total": {},
        })
    return output



def _parse_point_spread(txt: str, team: str) -> dict:
    """Parse point spread.

    Input: '-9½ -110'
    Output: {
        "line": team,
        "value": -9.5,
        "odds": -110,
    }
    """
    parsed_txt = txt.replace("½", ".5").replace(",", "").replace("Ev", "100").strip().split(" ")

    if len(parsed_txt) < 2:
        return {
            "line": "",
            "odds": "",
            "value": "",
        }
    last_odds = parsed_txt[-1].strip()
    values = parsed_txt[:-1]
    value = sum([float(v.strip()) for v in values])/len(values)
    return {
        "line": team.strip(),
        "odds": odds.guess_odds_type_to_american(float(last_odds)) if last_odds else 0,
        "value": float(value),
    }


def _parse_total(txt: str) -> dict:
    """Parse Total Over/Under.

    Input: 'O\xa043½\xa0\n-110'
    Output: {
        "line": Over,
        "value": 43.5,
        "odds": -110,
    }
    """
    parsed_txt = txt.strip().replace(",", "").replace("Ev", "100").replace("½", ".5").split("\xa0")
    if len(parsed_txt) < 3:
        # print(f"Bad Total: '{txt}'")
        return {
            "line": "",
            "odds": "",
            "value": "",
        }
    line = parsed_txt[0]
    last_odds = parsed_txt[-1]
    values = parsed_txt[1].split()
    value = sum([float(v.strip()) for v in values])/len(values)
    if line == "O":
        line_txt = "Over"
    elif line == "U":
        line_txt = "Under"
    else:
        raise ValueError(f"Line not in [O, U], got {line} from {txt}")
    return {
        "line": line_txt.strip(),
        "odds": int(last_odds.strip()),
        "value": value,
    }
