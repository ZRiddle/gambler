"""Handle auth files and tokens."""
import json
import os
from typing import Dict

from src.const import ALL_BOOKS

# book, account_id, auth_data
_AUTH_DATA: Dict[str, Dict[int, Dict[str, str]]] = {
    b: {} for b in ALL_BOOKS
}

_AUTH_TOKEN_FILEPATH = ".{}_auth_token"


def _get_filepath(book: str, account_id: int) -> str:
    """Get the filepath for the auth token."""
    filepath = _AUTH_TOKEN_FILEPATH.format(book.lower())
    if account_id > 0:
        filepath = f"{account_id}" + filepath
    return filepath


def get_auth_data(book: str, account_id: int = 0) -> dict:
    """Get auth token."""
    global _AUTH_DATA
    if book not in _AUTH_DATA:
        raise ValueError(f"Book not found: {book}")
    if _AUTH_DATA[book].get(account_id) is None:
        filepath = _get_filepath(book, account_id)
        if not os.path.exists(filepath):
            raise ValueError(f"Auth token file not found: {filepath}")
        with open(filepath, "r") as f:
            _AUTH_DATA[book][account_id] = json.load(f)
    return _AUTH_DATA[book][account_id]


def set_auth_data(book: str, account_id: int, data: dict):
    """Set auth data and update file."""
    global _AUTH_DATA
    if book not in _AUTH_DATA:
        raise ValueError(f"Book not found: {book}")
    _AUTH_DATA[book][account_id] = data
    filepath = _get_filepath(book, account_id)
    with open(filepath, "w") as f:
        json.dump(data, f, indent=4)


def clear_auth_data(book: str, account_id: int):
    """Clear auth data."""
    global _AUTH_DATA
    if book not in _AUTH_DATA:
        raise ValueError(f"Book not found: {book}")
    try:
        del _AUTH_DATA[book][account_id]
    except:
        pass


def parse_cookies(cookie_str: str, good_cookies: list = None) -> dict:
    """Parse cookie string."""
    good_cookies = good_cookies or []
    cookie_dict = {}
    for cookie in cookie_str.split("; "):
        key, value = cookie.split("=", 1)
        if key in good_cookies or key.startswith("TS"):
            cookie_dict[key] = value
    return cookie_dict

