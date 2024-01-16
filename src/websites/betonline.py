import requests
import json

URL = "https://api-offering.betonline.ag/api/offering/Sports/get-contests-by-contest-type"
PAYLOAD = {
    "ContestType": "us-election",
    # "ContestType2": "trump-indictment",
    "filterTime": 0,
}
site_name = "betonline"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/75.0.3770.142 Safari/537.36",
    "Dnt": "1",
    "Gsetting": "bolnasite",
}
r = requests.post(URL, json=PAYLOAD, headers=HEADERS)
