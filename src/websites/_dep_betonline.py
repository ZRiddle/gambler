

import bs4
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.by import By


def _parse_game_row(
    game: bs4.element.Tag,
    market_name: str,
    league: _MenuLeague,
    event_name: str,
    colnames: List[str],
    game_url: str,
    game_datetime_text: str,
    has_draw: bool
) -> List[dict]:
    output = []
    # Ignore MoneyLines with Draws right now:
    if has_draw:
        return output
    teams = [el.text.strip() for el in game.find_all(class_="participant-name")]
    cells = game.find_all(class_="is-pick")
    for colname, cell, team_name in zip(colnames, cells, teams):
        label = cell.find(class_="label")
        value = label.text.strip() if label else ""
        odds_tag = cell.find(class_="odds")
        odds_text = odds_tag.text.strip() if odds_tag else ""
        if not odds_text:
            continue
        line_name = _clean_name(team_name, league.sport)
        market = _get_market_name(market_name, colname)
        if "Total" in market:
            ou, value = value.strip().split(" ")
            if ou == "O":
                line_name = "Over"
            elif ou == "U":
                line_name = "Under"
            else:
                raise ValueError(f"Bad Over/Under, got {ou}, {value}")

        output.append(
            {
                "sport": league.sport,
                "league": league.league_name,
                "event": event_name,
                "market": market,
                "line": line_name,
                "value": value,
                "odds": odds_text,
                "has_draw_line": has_draw,
                "last_modified": None,
                "start_time": game_datetime_text,

                "group_id": 0,
                "event_id": 0,
                "line_id": 0,
                "link": game_url,
            }
        )
    return output


def _parse_game_rows(
    game: bs4.element.Tag,
    market_name: str,
    league: _MenuLeague,
    event_name: str,
    colnames: List[str],
    game_url: str,
    game_datetime_text: str,
    has_draw: bool
) -> List[dict]:
    output = []
    for row in game.find_all(class_="marketsBoard-participantsSlot"):
        team_name = row.find(class_="participant-name").text.strip()
        if team_name == "Draw":
            continue
        cells = row.find_all(class_="is-pick")
        for colname, cell in zip(colnames, cells):
            label = cell.find(class_="label")
            value = label.text.strip() if label else ""
            odds_tag = cell.find(class_="odds")
            odds_text = odds_tag.text.strip() if odds_tag else ""
            if not odds_text:
                continue
            line_name = _clean_name(team_name, league.sport)
            market = _get_market_name(market_name, colname)
            if colname == "Total" or market == "Total":
                ou, value = value.split(" ")
                if ou == "O":
                    line_name = "Over"
                elif ou == "U":
                    line_name = "Under"
                else:
                    raise ValueError(f"Bad Over/Under, got {ou}, {value}")
            output.append(
                {
                    "sport": league.sport,
                    "league": league.league_name,
                    "event": event_name,
                    "market": market,
                    "line": line_name,
                    "value": value,
                    "odds": odds_text,
                    "has_draw_line": has_draw,
                    "last_modified": None,
                    "start_time": game_datetime_text,

                    "group_id": 0,
                    "event_id": 0,
                    "line_id": 0,
                    "link": game_url,
                }
            )
    return output


def _fetch_league_data(driver, league: _MenuLeague) -> List[dict]:
    soups = {}

    driver.get(league.url)
    markets_selector = EC.presence_of_element_located((By.CLASS_NAME, 'marketsBoard'))
    WebDriverWait(driver, 5).until(markets_selector)
    time.sleep(0.3)  # Wait for all buttons to load
    button_section = driver.find_element(By.CLASS_NAME, "MuiTabs-flexContainer")
    buttons = [b for b in button_section.find_elements(By.CLASS_NAME, "MuiButtonBase-root")]
    # driver.save_screenshot(f'img/{league.schedule_text}.png')
    for button in buttons:
        time.sleep(0.1)
        button.click()
        markets_selector = EC.presence_of_element_located((By.CLASS_NAME, 'marketsBoard'))
        WebDriverWait(driver, 5).until(markets_selector)
        soups[button.text.strip()] = bs4.BeautifulSoup(
            driver.find_element(By.TAG_NAME, "html").get_attribute("innerHTML"), "html.parser"
        )

    output = []
    for market_name, soup in soups.items():
        try:
            output.extend(_parse_soup_data(market_name, soup, league))
        except:
            print(f"[BetOnline] broke parsing data: {league.league} - {market_name}")

    return output


def _parse_soup_data(market_name: str, soup: bs4.BeautifulSoup, league: _MenuLeague) -> List[dict]:
    """
    markets:
        All 3:     "Game", "1st Half", "1st Quarter", "1st Period",
        MoneyLine: "Game Winner", "1st Half Winner", "Match Winner", "1st Set Winner",
        Spread:    "Game Spread", "1st Half Spread", "Match Spread",
        Total:     "Game Totals", "1st Half Totals", "Match Totals",
    """
    output = []
    for board in soup.find_all(class_="marketsBoard"):
        colnames = [x.text for x in board.find_all(class_="competitionHeading-item")]
        # Ignore Ties for now.
        if "Tie" in colnames:
            continue
        for day_section in board.find_all(class_="marketsBoard-dropDown"):
            date_text = day_section.find(class_="marketsBoard-dropDownTrigger").text.strip()
            date_text = date_text.split("Collapse")[0].split(",")[1].strip()
            date_text = dt.datetime.strptime(date_text, '%b %d %Y').strftime("%Y-%m-%d")

            for game in board.find_all(class_="marketsBoard-row"):
                game_url = _BASE_URL[:-1] + game.find(class_="marketsBoard-clickableContent")["href"].replace(" ", "%20")
                time_text = game.find(class_="marketsBoard-gameTime").text
                game_datetime_text = date_text + dt.datetime.strptime(time_text, "%I:%M %p").strftime("T%H:%M:%S")

                teams = [el.text.strip() for el in game.find_all(class_="participant-name")]
                event_name = f"{_clean_name(teams[0], league.sport)} vs {_clean_name(teams[1], league.sport)}"
                has_draw = "Draw" in teams or "Tie" in colnames

                if market_name in _ALL_3_MARKETS:
                    output.extend(
                        _parse_game_rows(
                            game, market_name, league, event_name, colnames, game_url, game_datetime_text, has_draw
                        )
                    )
                else:
                    output.extend(
                        _parse_game_row(
                            game, market_name, league, event_name, colnames, game_url, game_datetime_text, has_draw
                        )
                    )
        return output
