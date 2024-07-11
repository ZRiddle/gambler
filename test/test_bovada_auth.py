from src.book.bovada.auth import parse_cookies

TEST_COOKIE_STR = """
VISITED=true; Device-Type=Desktop|false; _hjSessionUser_512373=1234555==; JOINED=true; LANG=en; url-prefix=/; ln_grp=2; odds_format=AMERICAN; _hjSession_520333=gg5534t=; TS01890ddd030=asldkfj; audiences=8eeeee; sid=abf-062; variant=v:1|lgn:1|dt:d|os:mac|cntry:US|cur:USD|jn:1|rt:o|pb:0; JSESSIONID=BDFAACCB0F324638AFA63B7BADA9E16A; TS01890ddd=sffdsfsdf; wt_rla=1207389174
"""


def test_parse_cookies():
    cookie_dict = parse_cookies(TEST_COOKIE_STR)
    assert cookie_dict == {
        "sid": "abf-062",
        "JSESSIONID": "BDFAACCB0F324638AFA63B7BADA9E16A",
        "TS01890ddd030": "asldkfj",
        "TS01890ddd": "sffdsfsdf",
    }
