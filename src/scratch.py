
from src.bet.browsers import get_browser
import json
import requests
from src.proxy import get_smart_proxy_dict

headers = {
    "Accept": "application/json",
    "Accept-Encoding": "gzip, deflate, br",
    "Accept-Language": "en-US",
    "Content-Type": "application/json",
    "Dnt": "1",
    "Gsetting": "bolnasite",
    "Origin": "https://sports.betonline.ag",
    "Sec-Ch-Ua": "\"Not A(Brand\";v=\"99\", \"Google Chrome\";v=\"121\", \"Chromium\";v=\"121\"",
    "Sec-Ch-Ua-Mobile": "?0",
    "Sec-Ch-Ua-Platform": "\"macOS\"",
    "Sec-Fetch-Dest": "empty",
    "Sec-Fetch-Mode": "cors",
    "Sec-Fetch-Site": "same-site",
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    "Utc-Offset": "420",
}
#
# for k, v in headers.items():
#     k_fixed = '-'.join([x.capitalize() for x in k.split("-")])
#     print(f'"{k_fixed}": "{v}",')


def build_request(url, headers: dict, payload: dict) -> str:
    jsrequest = "var xhr = new XMLHttpRequest();\n"
    jsrequest += f"xhr.open('POST', '{url}', false);\n"
    for k, v in headers.items():
        jsrequest += f"xhr.setRequestHeader('{k}', '{v}');\n"
    param_str = json.dumps(payload).replace(" ", "")
    jsrequest += f"xhr.send('{param_str}');\n"
    jsrequest += "return xhr.response;"
    return jsrequest


url = "https://api-offering.betonline.ag/api/offering/Sports/offering-by-scheduletext"
payload = {"Sport":"soccer","League":"epl","ScheduleText":"english-premier-league","filterTime":0}

from http.client import HTTPConnection
HTTPConnection.debuglevel = 1
#
# sess = requests.Session()
# # _ = sess.send(b'CONNECT api-offering.betonline.ag:443 HTTP/1.0\r\n\r\n')
# _ = sess.get("https://sports.betonline.ag", headers=headers, proxies=get_smart_proxy_dict())
# res = sess.post(
#     url,
#     json=payload,
#     headers=headers,
#     proxies=get_smart_proxy_dict(),
#     cookies={"__cf_bm": sess.cookies.get("__cf_bm")}
# )
# print(res.ok, res.reason)
# print(len(res.json()))

jsrequest = build_request(url, headers, payload)

driver = get_browser(headless=True, proxy=True)
driver.get("https://sports.betonline.ag/sportsbook")
result = driver.execute_script(jsrequest)
