
import dataclasses as dc

from src.utils.proxy import SmartProxy


@dc.dataclass
class BookConfig:
    """Config class for a book."""
    ACCOUNT_ID: int
    SITE_NAME: str
    IS_ACTIVE: bool
    IS_BETTING_ACTIVE: bool
    USE_PROXY: bool
    USE_BET_PROXY: bool
    BET_TIMEOUT: int
    MAX_BET: float
    MIN_BET_AMOUNT: float
    MIN_ODDS: int
    BET_MULTIPLIER: float
    PROXY: SmartProxy

    @classmethod
    def from_dict(cls, d: dict):
        return cls(
            ACCOUNT_ID=d.get('account_id'),
            SITE_NAME=d.get('site_name'),
            IS_ACTIVE=d.get('is_active', False),
            IS_BETTING_ACTIVE=d.get('is_betting_active', False),
            USE_PROXY=d.get('use_proxy', False),
            USE_BET_PROXY=d.get('use_bet_proxy', False),
            BET_TIMEOUT=d.get('bet_timeout', 20),
            MAX_BET=d.get('max_bet', 500),
            # For Betwhale, If you have a rollover the min is $10,
            # otherwise $2-3 will work.
            MIN_BET_AMOUNT=d.get('min_bet_amount', 1.0),
            MIN_ODDS=d.get('min_odds', -200),
            BET_MULTIPLIER=d.get('bet_multiplier', 1.0),
            PROXY=SmartProxy.from_config(d.get('proxy', {})),
        )

