import pandas as pd
import pytest

from epidemic.data import format_week_range, normalize_surveillance_df

from .conftest import WEEKS, raw_frame


@pytest.mark.parametrize(
    ("monday", "expected"),
    [
        ("2026-11-23", "Nov 23–29, 2026"),
        ("2026-11-30", "Nov 30 – Dec 6, 2026"),
        ("2026-12-28", "Dec 28, 2026 – Jan 3, 2027"),
    ],
)
def test_format_week_range(monday: str, expected: str) -> None:
    assert format_week_range(pd.Timestamp(monday)) == expected


def test_normalize_regional_keeps_all_ages_and_codes_regions() -> None:
    df = normalize_surveillance_df(raw_frame("grippe", regional=True), True)
    # 2 weeks x 2 regions, all-ages rows only
    assert len(df) == 4
    assert set(df["reg_code"]) == {"11", "53"}
    assert set(df["reg_name"]) == {"Île-de-France", "Bretagne"}
    assert df.loc[df["reg_code"] == "11", "er_rate"].eq(111.0).all()
    assert df["week_range"].iloc[-1] == format_week_range(WEEKS[-1])


def test_normalize_national() -> None:
    df = normalize_surveillance_df(raw_frame("covid", regional=False), False)
    assert list(df["week_date"]) == WEEKS
    assert df["sos_rate"].eq(50.0).all()
    iso = WEEKS[-1].isocalendar()
    assert df["week_label"].iloc[-1] == f"{iso.year}-S{iso.week:02d}"


def test_timeline_selects_area(data) -> None:
    assert data.timeline("France", "flu") is data.national["flu"]
    idf = data.timeline("Île-de-France", "flu")
    assert set(idf["reg_code"]) == {"11"}
    assert len(idf) == len(WEEKS)


def test_latest_regional(data) -> None:
    latest = data.latest_regional("covid")
    assert set(latest["week_date"]) == {WEEKS[-1]}
    assert len(latest) == 2
