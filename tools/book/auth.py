
def get_auth_data() -> str:
    """Get BetOnline auth token."""
    global _AUTH_DATA
    if _AUTH_DATA is None:
        if not os.path.exists(_AUTH_TOKEN_FILEPATH):
            raise ValueError(f"Auth token file does not exist: {_AUTH_TOKEN_FILEPATH}")
        with open(_AUTH_TOKEN_FILEPATH, "r") as f:
            _AUTH_DATA = json.load(f)
    return _AUTH_DATA
