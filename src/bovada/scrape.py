"""Scrape data from Bovada's website."""
import time
from typing import List

import grequests
import requests
import tqdm

from src import leagues
from src.bovada import logger
from src.bovada import core as bv
from src.proxy import get_smart_proxy_dict

_USE_PROXY = True

_SPORTS_TO_SCRAPE = [
    leagues.Sport.SOCCER,
    leagues.Sport.TENNIS,
    leagues.Sport.BASKETBALL,
    leagues.Sport.HOCKEY,
    leagues.Sport.VOLLEYBALL,
    leagues.Sport.HANDBALL,
    leagues.Sport.FOOTBALL,
    leagues.Sport.MMA,
    leagues.Sport.BASEBALL,

    leagues.Sport.BOXING,
    leagues.Sport.CRICKET,
    leagues.Sport.RUGBY_UNION,
    leagues.Sport.TABLE_TENNIS,
]

def _async_fetch_data(sport_list: List[leagues.Sport]) -> List[requests.Response]:
    MAX_CONNECTIONS = 10
    temp_list = [_get_url(sport) for sport in sport_list]
    results = []
    while temp_list:
        time.sleep(0.3)
        sublist = temp_list[:MAX_CONNECTIONS]
        del temp_list[:MAX_CONNECTIONS]
        if _USE_PROXY:
            rs = (grequests.get(u, headers=bv.HEADERS, timeout=1, proxies=get_smart_proxy_dict()) for u in sublist)
        else:
            rs = (grequests.get(u, headers=bv.HEADERS, timeout=1) for u in sublist)
        results.extend(grequests.map(rs))
    return results


def _get_url(sport: leagues.Sport):
    url_params = bv.URL_PARAMS[sport]
    return bv.BASE_URL.format("/".join(url_params))

def scrape_lines(commit: bool = True):
    """Scrape lines from Bovada's website."""
    resp_list = _async_fetch_data(_SPORTS_TO_SCRAPE)
    loop = [[sport, resp] for sport, resp in zip(_SPORTS_TO_SCRAPE, resp_list)]
    for sport, resp in loop:
        scrape_sport(sport, commit)


def scrape_sport(sport: leagues.Sport, commit: bool):
    """Scrape lines for a specific sport."""
    logger.info(f"Scraping {sport} lines")
    url = _get_url(sport)
    json_data = bv.get_json_data(url)
    if json_data:
        data = bv.parse_json_data(json_data, sport)
        if commit:
            bv.commit_lines(data, sport)
    else:
        logger.error(f"Failed to get data for {sport}")
