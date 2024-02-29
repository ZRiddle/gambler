# Setting up BetOnline bets

from src.betonline.bet import *
from src.db import get_session
from src.bet.browsers import get_browser, get_new_browser

amount = 1.0
balance_amount = True
alert = None


session = get_session()
line = session.query(Line).filter(Line.book_id == 3).order_by(Line.id.desc()).first()

if balance_amount and line.last_odds < 0:
    amount = odds.compute_bet_amount(amount, line.last_odds)

payload = build_payload(line, amount)
headers = bo.get_headers_with_auth()
book_id = Book.get_id_by_name(session, bo.SITE_NAME)
# new_bet = Bet(
#         book_id=book_id,
#         event_id=line.event_id,
#         line_id=line.id,
#         alert_id=alert.id if alert else None,
#         bet_amount=amount,
#         to_win=odds.compute_win_amount(amount, line.last_odds),
#         odds=line.last_odds,
#     )
# logger.info(f"Placing bet {new_bet} with amount {amount}")


# keycloak
"""
keycloakConfig: {
    realm: r("KEY_CLOAK_REALM", "string", "dev-betonline"),
    url: r("KEY_CLOAK_API_URL", "string", "https://bol-api.dev.pposervices.local/api/auth"),
    clientId: r("KEY_CLOAK_CLIENT_ID", "string", "betonline-web")
},
"""
from keycloak import KeycloakOpenID
keycloak_openid = KeycloakOpenID(
    server_url="https://api.betonline.eu/api/auth/realms/betonline/protocol/openid-connect/token",
    client_id="betonline-web",
    realm_name="dev-betonline",
)

init_url = "https://api.betonline.eu/api/auth/realms/betonline/protocol/openid-connect/login-status-iframe.html/init?client_id=betonline-web&origin=https%3A%2F%2Fsports.betonline.eu"


resp = requests.post(bo.BETSLIP_URL, json=payload, headers=headers, cookies=bo.get_cookies_with_auth())
print(resp)


driver = get_browser(headless=False)
driver.add_cookie({
    "domain":".betonline.eu",
     "expirationDate":1708085043,
     "hostOnly":False,
     "httpOnly":False,
     "name":"key",
     "secure":True,
     "session":False,
     "storeId":"0",
     "value": bo.get_auth_token(),
    })
driver.add_cookie({"domain":".betonline.eu","hostOnly":False,"httpOnly":True,"name":"__cfruid","path":"/","sameSite":"no_restriction","secure":True,"session":True,"storeId":"0","value":"4bd2b67096cea1a5f7676f532c58e537c9159962-1707883415"},)
driver.get("https://sports.betonline.eu/sportsbook")


cookies = [
    {"domain":".betonline.eu","expirationDate":1708085050,"hostOnly":False,"httpOnly":False,"name":"CK_sportsbookIn","path":"/sportsbook","sameSite":"unspecified","secure":False,"session":False,"storeId":"0","value":"True"},
    {"domain":".betonline.eu","expirationDate":1739332972.975659,"hostOnly":False,"httpOnly":False,"name":"LAST_MODE","path":"/","sameSite":"unspecified","secure":False,"session":False,"storeId":"0","value":"SAS"},
    {"domain":".betonline.eu","expirationDate":1739419386,"hostOnly":False,"httpOnly":False,"name":"LPVID","path":"/","sameSite":"unspecified","secure":False,"session":False,"storeId":"0","value":"ExYzBkNTUyMTNjYjlmNTMz"},
    {"domain":".betonline.eu","hostOnly":False,"httpOnly":False,"name":"LPSID-90263191","path":"/","sameSite":"unspecified","secure":False,"session":True,"storeId":"0","value":"EmJp3wVASpKwkmiac1Nbow"},
    {"domain":".betonline.eu","hostOnly":False,"httpOnly":True,"name":"__cfruid","path":"/","sameSite":"no_restriction","secure":True,"session":True,"storeId":"0","value":"4bd2b67096cea1a5f7676f532c58e537c9159962-1707883415"},
    {"domain":".betonline.eu","expirationDate":1715659416.014004,"hostOnly":False,"httpOnly":False,"name":"redirect-to-auth-server","path":"/","sameSite":"unspecified","secure":True,"session":False,"storeId":"0","value":""},
    {"domain":".betonline.eu","expirationDate":1739419419.765747,"hostOnly":False,"httpOnly":False,"name":"kameleoonVisitorCode","path":"/","sameSite":"unspecified","secure":False,"session":False,"storeId":"0","value":"0dpyqqkjgnwoj5r3"},
    {"domain":".betonline.eu","hostOnly":False,"httpOnly":False,"name":"showvipsnackbar","path":"/","sameSite":"unspecified","secure":False,"session":True,"storeId":"0","value":"True"},
    {"domain":"sports.betonline.eu","hostOnly":True,"httpOnly":True,"name":"BIGipServer~prod-k8s-cis~Shared~istio_ingressgateway_8080_istio_ingress","path":"/","sameSite":"unspecified","secure":True,"session":True,"storeId":"0","value":"776212908.47741.0000"},
    {"domain":".betonline.eu","expirationDate":1708031950,"hostOnly":False,"httpOnly":False,"name":"CK_homepageIn","path":"/","sameSite":"unspecified","secure":False,"session":False,"storeId":"0","value":"True"},
    {"domain":".betonline.eu","expirationDate":1708085043,"hostOnly":False,"httpOnly":False,"name":"key","path":"/","sameSite":"no_restriction","secure":True,"session":False,"storeId":"0","value":"eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdHJpbmciOiJlYjk2MDcxZi1jODFmLTQ3N2QtYmQ4Ni04YjczMjY0NWEyNjQiLCJiYXNlIjoib0JDSFBVWmExVHE3QmRlQkZZazNSUT09IiwibmJmIjoxNzA3ODgzNDE1LCJleHAiOjE3MDc5Njk4MTUsImlzcyI6Imlzc3VlciIsImF1ZCI6ImF1ZGllbmNlIn0.mS97k2hUEHi7WfdFQdC4e92ROVG4TI2_qMHtnoTblT4"},
    {"domain":".betonline.eu","expirationDate":1715795085.749491,"hostOnly":False,"httpOnly":False,"name":"CT.CONTENT.NA.STATUS","path":"/","sameSite":"unspecified","secure":True,"session":False,"storeId":"0","value":"3"},
    {"domain":".betonline.eu","expirationDate":1715774655.470514,"hostOnly":False,"httpOnly":False,"name":"PreviousUrlNav","path":"/","sameSite":"unspecified","secure":True,"session":False,"storeId":"0","value":"%2F"},
    {"domain":".betonline.eu","expirationDate":1708021800.679621,"hostOnly":False,"httpOnly":True,"name":"__cf_bm","path":"/","sameSite":"no_restriction","secure":True,"session":False,"storeId":"0","value":"Lhin..yU_wVoBoVPyTwJDzv8d6hpL.WLNuLrB75UJqU-1708020000-1.0-Aa7ylezOxnlKwUJf72v955VFv1ZQC4aQg2OzGRFJnLAo1iXXR591ICg1zUv9rV5Zzpzq65++gEbhCfw7LMWv0FA="}
]

for cookie in cookies:
    driver.add_cookie(cookie)


len("eyJhbGciOiJSUzI1NiIsInR5cCIgOiAiSldUIiwia2lkIiA6ICJTQS1hVUczc05wcnZkSkVRSlZtTW1OVWxSLVNJOHBWZHNtSHV4enp6OUNRIn0.eyJleHAiOjE3MDgwMjQxMzgsImlhdCI6MTcwODAyMzgzOCwiYXV0aF90aW1lIjoxNzA3ODgzNDE1LCJqdGkiOiIwN2U4NzNiYy0wMjA2LTQwNmItYmRmZS02MDQ2NDlmYmIwNWQiLCJpc3MiOiJodHRwczovL2FwaS5iZXRvbmxpbmUuZXUvYXBpL2F1dGgvcmVhbG1zL2JldG9ubGluZSIsInN1YiI6ImY6NmRmMjgzYWMtNWE0NC00OTE0LWEwZjQtMTdhMTcwZmQ5ZTEwOkI0ODQ2ODYzIiwidHlwIjoiQmVhcmVyIiwiYXpwIjoiYmV0b25saW5lLXdlYiIsIm5vbmNlIjoiMmNmYTVmODgtYjA1Ni00NjJkLTk2MjItNDk4MjYyZjBiZDgzIiwic2Vzc2lvbl9zdGF0ZSI6IjQwZTJkODYwLTA1MDEtNDNiZC05YWZkLWM0MjY4YWFlMmVjNSIsImFjciI6IjAiLCJhbGxvd2VkLW9yaWdpbnMiOlsiaHR0cHM6Ly8qLmthbWVsZW9vbi5pbyIsImh0dHBzOi8vYmV0YS5iZXRvbmxpbmUuZXUiLCJodHRwczovLyoua2FtZWxlb29uLmV1IiwiaHR0cHM6Ly9saXZlLmJldG9ubGluZS5ldSIsImh0dHBzOi8vKi5rYW1lbGVvb24uY29tIiwiaHR0cHM6Ly9tb2JpbGUuYmV0b25saW5lLmV1IiwiaHR0cHM6Ly93d3cuYmV0b25saW5lLmV1IiwiaHR0cHM6Ly9iZXRvbmxpbmUuZXUiLCJodHRwczovL2NsYXNzaWMuYmV0b25saW5lLmV1IiwiaHR0cHM6Ly9jbGFzc2ljbS5iZXRvbmxpbmUuZXUiLCJodHRwczovL2Nhc2luby5iZXRvbmxpbmUuZXUiLCJodHRwczovL2FwaS5iZXRvbmxpbmUuZXUiLCJodHRwczovL3Nwb3J0cy5iZXRvbmxpbmUuZXUiXSwic2NvcGUiOiJvcGVuaWQgcHJvZmlsZSBlbWFpbCIsImVtYWlsX3ZlcmlmaWVkIjp0cnVlLCJiaXJ0aGRhdGUiOiIxOTg3LTEwLTA3VDAwOjAwOjAwLjAwMDAwMDAiLCJuYW1lIjoiWmFjaGFyeSBSaWRkbGUiLCJwcmVmZXJyZWRfdXNlcm5hbWUiOiJiNDg0Njg2MyIsImdpdmVuX25hbWUiOiJaYWNoYXJ5IiwiZmFtaWx5X25hbWUiOiJSaWRkbGUiLCJlbWFpbCI6InpkcmlkZGxlQGdtYWlsLmNvbSIsImp3dC1uYS10b2tlbiI6ImV5SmhiR2NpT2lKSVV6STFOaUlzSW5SNWNDSTZJa3BYVkNKOS5leUp6ZEhKcGJtY2lPaUpoWVdFNU5HTm1aaTAyTmpVeUxUUXlaREl0T1dVeFlpMHlObVE0TkRVMU5Ea3hObU1pTENKaVlYTmxJam9pYjBKRFNGQlZXbUV4VkhFM1FtUmxRa1paYXpOU1VUMDlJaXdpYm1KbUlqb3hOekEzT0Rnek5ERTFMQ0psZUhBaU9qRTNNRGM0T0RNMU9UVXNJbWx6Y3lJNkltbHpjM1ZsY2lJc0ltRjFaQ0k2SW1GMVpHbGxibU5sSW4wLnpTUHVJb01DYTFCbUItRzZxWV91QV9NX2JTRWRuZHpIbDVyckJwOGFKQVUifQ.U4VuDFEyCCSlTHH5LRI9CCnAMdZW0WgorqiUebhDXN8c8Ljn-Ym6FFI8g3Ag-GAvui49dV5xVDfs9EWU0meoDIeg1_18ZNvKcANqA8Jajypb2nGWwdZYLcuLNj39G-xxepkraMonbA5WN3KmVTs3Ey7N6rX9rckBarO_sWqJF-6JXtswXFU1XkQR4U-EizvbuNb1Qw02ilIUSV6zHGVBb4IzemW6XQm2V28fOEeEuuQOEcGJOaDRmrYeRBuK9ih0eFr7fGgjW1Vul44M6cZ7MBkAcIprGCBgiAmuxKsc9TQihkkS9kXv13F6VGMund1kWF_zIxYRd1HjwOMYZnXvWw")




# Heritage
HERITAGE_WSS_GET = "https://sys-wss.heritagesports.eu/socket.io/?EIO=3&transport=polling&t=OsokSnq"

resp = requests.get(HERITAGE_WSS_GET, headers=headers)


# Create Lines
# https://www.betus.com.pa/sportsbook/usa-mls/houston-vs-new-york-red-bu/
session = get_session()
event_id = 49296
event = session.query(Event).filter_by(id=49296).first()
alert = PodAlert(
    period="Game",
    game_start_timestamp=dt.datetime.now().timestamp(),
    no_vig_price=150,
)

lines = find_event_lines(session, event, alert)
#
# New session
line_id = 215626
line = session.query(Line).filter_by(id=line_id).first()

