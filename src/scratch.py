# pip install zenrows
import grequests
from zenrows import ZenRowsClient
from src.proxy import get_smart_proxy_dict

_ZENROWS_API_KEY = "bdaf3d3ebe551f6e8720c66ac7b1bc2e06ec3112"

client = ZenRowsClient(_ZENROWS_API_KEY)
url = "https://sports.betonline.ag/sportsbook/table-tennis/russia/game/490339612"
data = {
	"sport": "table-tennis",
	"league": "russia",
	"gameID": "490339612",
	"scheduleText": "null",
}
params = {
    "js_render": "true",
	"premium_proxy": "true",
}
headers = {
    "Contests": "na",
    "gsetting": "bolnasite",
    "Dnt": "1"
}

resp = client.post(
	url,
	params=params,
	# proxies=get_smart_proxy_dict(),
	headers=headers,
	json=data,
)

print(resp.text)
