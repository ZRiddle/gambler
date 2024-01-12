
import os
from typing import List, Optional

import pandas as pd

from src import const
from src.betting_data import BettingData, pprint_data

def load_data() -> pd.DataFrame:
    return pd.read_csv(os.path.join("data", const.CSV_FILENAME))


def to_obj(df: pd.DataFrame, date: Optional[str] = None) -> List[BettingData]:
    if date:
        rows = df[df.date == date].to_records(index=False)
    else:
        rows = df.to_records(index=False)
    return [BettingData(*row) for row in rows]

