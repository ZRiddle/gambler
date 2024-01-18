import os

_HOME = os.path.expanduser("~")
_DOWNLOADS = os.path.join(_HOME, "Downloads/")
_ALL_COOKIES_FILEPATH = os.path.join(_DOWNLOADS, "all_cookies.txt")


def read_site_cookies(site: str) -> dict:
    """Read cookies from Downloads are return dict."""
    with open(f"{_DOWNLOADS}{site}.cookies.txt") as f:
        rows = f.readlines()
    output = {}
    for row in rows:
        if row.startswith("#") or row == "\n":
            continue
        vals = row.strip().split("\t")
        output[vals[-2]] = vals[-1]

    return output


def read_all_cookies(site: str) -> dict:
    """Read all cookies from a domain are return dict."""
    with open(_ALL_COOKIES_FILEPATH) as f:
        rows = f.readlines()
    output = {}
    for row in rows:
        if row.startswith("#") or row == "\n":
            continue
        vals = row.strip().split("\t")
        if site.lower() in vals[0].lower():
            output[vals[-2]] = vals[-1]

    return output


def clean_esports_name(name: str) -> str:
    name = name.lower()
    name = name.replace(" esports", "")
    name = name.replace(" e-sports", "")
    name = name.replace(" gaming", "")
    name = name.replace("AF willhaben", "Austrian Force")

    return name
