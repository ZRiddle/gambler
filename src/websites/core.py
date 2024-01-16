
import abc
import dataclasses as dc
from typing import Dict, List, Optional

from src.betting_data import BettingData


@dc.dataclass
class SiteBaseClass(abc.ABC):
    """Base Class for a website."""
    name: str
    base_url: str
    additional_headers: Optional[Dict[str, str]] = None

    @abc.abstractmethod
    def scrape_data(self) -> List[BettingData]:
        """Scrape site and get data."""

