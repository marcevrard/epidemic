"""Download and normalize the Odissé surveillance datasets."""

import io
from dataclasses import dataclass
from typing import Self

import pandas as pd
import requests

from epidemic.config import (
    DATA_DIR,
    DATASETS,
    GEOJSON_URL,
    GITHUB_DATA_BASE_URL,
    HISTORY_YEARS,
    METRO_REGIONS,
    ODISSE_BASE,
    PATHOGENS,
    TIMELINE_AREAS,
)


# ---------------------------------------------------------------------------
# Download
# ---------------------------------------------------------------------------
def fetch_csv(key: str) -> pd.DataFrame:
    """Download CSV from an upstream GitHub repo if configured, else Odissé."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    local_cache = DATA_DIR / f"{key}.csv"

    if GITHUB_DATA_BASE_URL:
        url = f"{GITHUB_DATA_BASE_URL}/{key}.csv"
        sep = ","
    else:
        slug = DATASETS[key]
        url = (
            f"{ODISSE_BASE}/{slug}/exports/csv"
            "?lang=fr&timezone=Europe%2FParis&use_labels=false&delimiter=%3B"
        )
        sep = ";"

    resp = requests.get(url, timeout=60)
    resp.raise_for_status()
    df = pd.read_csv(io.StringIO(resp.text), sep=sep, low_memory=False)
    # Odissé exports rows in no fixed order: sort them so that the daily
    # snapshot commits only show actual data changes
    df = df.sort_values(list(df.columns), ignore_index=True)
    df.to_csv(local_cache, index=False)
    return df


def load_geojson() -> dict:
    """Download the simplified region boundaries."""
    resp = requests.get(GEOJSON_URL, timeout=60)
    resp.raise_for_status()
    return resp.json()


# ---------------------------------------------------------------------------
# Normalization
# ---------------------------------------------------------------------------
def _find_col(df: pd.DataFrame, candidates: list[str]) -> str:
    """Locate the first matching column name (case-insensitive substring match)."""
    cols_lower = {c.lower(): c for c in df.columns}
    for cand in candidates:
        if cand in cols_lower:
            return cols_lower[cand]
    for cand in candidates:
        for col_l, orig in cols_lower.items():
            if cand in col_l:
                return orig
    raise KeyError(f"None of {candidates} found in columns: {list(df.columns)}")


def format_week_range(start: pd.Timestamp) -> str:
    """Format the Monday-to-Sunday span of a week, e.g. 'Nov 23–29, 2026'."""
    end = start + pd.Timedelta(days=6)
    if start.year != end.year:
        return f"{start:%b} {start.day}, {start.year} – {end:%b} {end.day}, {end.year}"
    if start.month != end.month:
        return f"{start:%b} {start.day} – {end:%b} {end.day}, {end.year}"
    return f"{start:%b} {start.day}–{end.day}, {end.year}"


def normalize_surveillance_df(df: pd.DataFrame, is_regional: bool) -> pd.DataFrame:
    """Standardize date, age group ('Tous âges'), region code, and incidence rates."""
    date_col = _find_col(df, ["date_complet", "date_de_passage", "date", "semaine"])
    age_col = _find_col(
        df, ["sursaud_cl_age_gene", "sursaud_cl_age", "cl_age", "classe_d_age"]
    )
    er_col = _find_col(
        df,
        [
            "taux_passages_grippe_sau",
            "taux_passages_covid_sau",
            "taux_passages_urgences",
            "passages_urgences",
        ],
    )
    sos_col = _find_col(
        df,
        [
            "taux_actes_grippe_sos",
            "taux_actes_covid_sos",
            "taux_actes_sos",
            "actes_sos",
        ],
    )

    # Filter to all-ages aggregate ("Tous âges" or legacy code "0")
    age_series = df[age_col].astype(str).str.strip()
    df = df[age_series.isin(["0", "Tous âges", "tous ages"])].copy()

    # Parse ISO week or Monday date (date_complet)
    if (
        "semaine" in date_col.lower()
        and df[date_col].astype(str).str.contains("-S").any()
    ):
        df["week_date"] = pd.to_datetime(
            df[date_col].astype(str).str.replace("-S", "-W") + "-1",
            format="%G-W%V-%u",
            errors="coerce",
        )
        df["week_label"] = df[date_col].astype(str)
    else:
        df["week_date"] = pd.to_datetime(df[date_col], errors="coerce")
        iso = df["week_date"].dt.isocalendar()
        df["week_label"] = (
            iso["year"].astype(str) + "-S" + iso["week"].astype(str).str.zfill(2)
        )

    df["er_rate"] = pd.to_numeric(df[er_col], errors="coerce")
    df["sos_rate"] = pd.to_numeric(df[sos_col], errors="coerce")

    # Keep the trailing history window
    cutoff = pd.Timestamp.now().normalize() - pd.DateOffset(years=HISTORY_YEARS)
    df = df[df["week_date"] >= cutoff].dropna(subset=["week_date"])
    df["week_range"] = df["week_date"].map(format_week_range)

    if is_regional:
        reg_col = _find_col(df, ["region", "code_region", "reg"])
        df["reg_code"] = (
            df[reg_col].astype(str).str.replace(r"\.0$", "", regex=True).str.zfill(2)
        )
        df = df[df["reg_code"].isin(METRO_REGIONS)].copy()
        df["reg_name"] = df["reg_code"].map(METRO_REGIONS)
        return (
            df[
                [
                    "week_date",
                    "week_label",
                    "week_range",
                    "reg_code",
                    "reg_name",
                    "er_rate",
                    "sos_rate",
                ]
            ]
            .sort_values(["week_date", "reg_code"])
            .drop_duplicates(subset=["week_date", "reg_code"], keep="last")
        )

    return (
        df[["week_date", "week_label", "week_range", "er_rate", "sos_rate"]]
        .sort_values("week_date")
        .drop_duplicates(subset=["week_date"], keep="last")
    )


# ---------------------------------------------------------------------------
# Loaded data
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class SurveillanceData:
    """Normalized regional and national data, keyed by pathogen key."""

    regional: dict[str, pd.DataFrame]
    national: dict[str, pd.DataFrame]

    @classmethod
    def load(cls) -> Self:
        """Download and normalize every dataset (also refreshes data/*.csv)."""
        return cls(
            regional={
                p.key: normalize_surveillance_df(
                    fetch_csv(f"{p.key}_reg"), is_regional=True
                )
                for p in PATHOGENS
            },
            national={
                p.key: normalize_surveillance_df(
                    fetch_csv(f"{p.key}_nat"), is_regional=False
                )
                for p in PATHOGENS
            },
        )

    def latest_regional(self, key: str) -> pd.DataFrame:
        """Rows of the latest available week, one per region."""
        df = self.regional[key]
        return df[df["week_date"] == df["week_date"].max()]

    def timeline(self, area: str, key: str) -> pd.DataFrame:
        """Weekly series of one pathogen for an area of TIMELINE_AREAS."""
        reg_code = TIMELINE_AREAS[area]
        if reg_code is None:
            return self.national[key]
        df = self.regional[key]
        return df[df["reg_code"] == reg_code]
