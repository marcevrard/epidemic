"""Small synthetic Odissé-like data shared by the tests."""

import pandas as pd
import pytest

from epidemic.config import PATHOGENS
from epidemic.data import SurveillanceData, normalize_surveillance_df

# Two recent Mondays, inside the history window
WEEKS = [pd.Timestamp.now().normalize() - pd.Timedelta(weeks=n) for n in (2, 1)]
WEEKS = [d - pd.Timedelta(days=d.weekday()) for d in WEEKS]


def raw_frame(prefix: str, regional: bool) -> pd.DataFrame:
    """Rows like an Odissé export: two weeks, two age groups, two regions."""
    rows = []
    for week in WEEKS:
        for age in ("Tous âges", "00-04 ans"):
            for region in (11, 53) if regional else (None,):
                row = {
                    "date_complet": week.strftime("%Y-%m-%d"),
                    "semaine": f"{week.isocalendar().year}-S{week.isocalendar().week:02d}",
                    "sursaud_cl_age_gene": age,
                    f"taux_passages_{prefix}_sau": 100.0 + (region or 0),
                    f"taux_actes_{prefix}_sos": 50.0 + (region or 0),
                }
                if regional:
                    row["region"] = region
                rows.append(row)
    return pd.DataFrame(rows)


@pytest.fixture
def data() -> SurveillanceData:
    prefixes = {"flu": "grippe", "covid": "covid"}
    return SurveillanceData(
        regional={
            p.key: normalize_surveillance_df(raw_frame(prefixes[p.key], True), True)
            for p in PATHOGENS
        },
        national={
            p.key: normalize_surveillance_df(raw_frame(prefixes[p.key], False), False)
            for p in PATHOGENS
        },
    )
