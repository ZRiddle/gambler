
import abc
import dataclasses as dc
from typing import Dict, List, Optional

from src.betting_data import BettingData


@dc.dataclass
class SiteBaseClass(abc.ABC):
    """Base Class for a website."""
    name: str
    data: Optional[List[BettingData]] = None

    @abc.abstractmethod
    def fetch_data(self, market: str) -> List[BettingData]:
        """Scrape site and get data."""

