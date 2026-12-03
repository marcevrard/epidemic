import io
import os
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import requests
from plotly.subplots import make_subplots

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
GEOJSON_URL = (
    "https://raw.githubusercontent.com/gregoiredavid/france-geojson/"
    "master/regions-version-simplifiee.geojson"
)

# Optional: set this env var to a GitHub raw folder URL if you pull from an
# upstream GitHub data repo (e.g., https://raw.githubusercontent.com/user/repo/main/data)
GITHUB_DATA_BASE_URL = os.getenv("GITHUB_DATA_BASE_URL", "").rstrip("/")

# Santé publique France (Odissé) OpenDataSoft v2.1 CSV export endpoints
ODISSE_BASE = "https://odisse.santepubliquefrance.fr/api/explore/v2.1/catalog/datasets"
DATASETS = {
    "flu_reg": "grippe-passages-urgences-et-actes-sos-medecin_reg",
    "flu_nat": "grippe-passages-aux-urgences-et-actes-sos-medecins-france",
    "covid_reg": "covid-19-passages-aux-urgences-et-actes-sos-medecins-region",
    "covid_nat": "covid-19-passages-aux-urgences-et-actes-sos-medecins-france",
}

# Metropolitan France INSEE region codes matching france-geojson
METRO_REGIONS = {
    "11": "Île-de-France",
    "24": "Centre-Val de Loire",
    "27": "Bourgogne-Franche-Comté",
    "28": "Normandie",
    "32": "Hauts-de-France",
    "44": "Grand Est",
    "52": "Pays de la Loire",
    "53": "Bretagne",
    "75": "Nouvelle-Aquitaine",
    "76": "Occitanie",
    "84": "Auvergne-Rhône-Alpes",
    "93": "Provence-Alpes-Côte d'Azur",
    "94": "Corse",
}

# Display settings per pathogen, in trace order (the first map shows at load)
PATHOGENS = {
    "flu": {
        "label": "Flu",
        "button_label": "Grippe (Flu)",
        "map_colorscale": "YlOrRd",
        "line_color": "#d95f02",
    },
    "covid": {
        "label": "COVID-19",
        "button_label": "COVID-19",
        "map_colorscale": "PuBuGn",
        "line_color": "#1b9e77",
    },
}

# Areas the time series can show: national data, or one region's rows
# from the regional datasets (None means national)
TIMELINE_AREAS = {"France": None, "Île-de-France": "11"}

DATA_DIR = Path("data")
SITE_DIR = Path("_site")


# ---------------------------------------------------------------------------
# Data Ingestion & Normalization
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

    # Keep trailing 5 years
    cutoff = pd.Timestamp.now().normalize() - pd.DateOffset(years=5)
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
# Visualization (Plotly)
# ---------------------------------------------------------------------------
def build_figure(
    geojson: dict,
    regional: dict[str, pd.DataFrame],
    national: dict[str, pd.DataFrame],
) -> go.Figure:
    """Create an interactive choropleth + 5-year weekly time-series figure.

    `regional` and `national` map each key of PATHOGENS to its normalized data.
    """
    timelines = {
        area: national
        if reg_code is None
        else {key: df[df["reg_code"] == reg_code] for key, df in regional.items()}
        for area, reg_code in TIMELINE_AREAS.items()
    }
    timeline_titles = {
        area: f"{area} Weekly Evolution (per 100k)" for area in TIMELINE_AREAS
    }
    first_area = next(iter(TIMELINE_AREAS))
    latest = {
        key: df[df["week_date"] == df["week_date"].max()]
        for key, df in regional.items()
    }
    map_titles = {
        key: (
            f"Regional {cfg['label']} ER Visits "
            f"({latest[key]['week_label'].iloc[0]}, {latest[key]['week_range'].iloc[0]})"
        )
        for key, cfg in PATHOGENS.items()
    }
    first_key = next(iter(PATHOGENS))

    fig = make_subplots(
        rows=1,
        cols=2,
        column_widths=[0.46, 0.54],
        specs=[[{"type": "choropleth"}, {"type": "xy"}]],
        subplot_titles=(
            map_titles[first_key],
            timeline_titles[first_area],
        ),
        horizontal_spacing=0.06,
    )

    # Horizontal colorbar centered under the map, clear of the time-series axis
    map_colorbar = {
        "title": {"text": "ER / 100k", "side": "right"},
        "orientation": "h",
        "x": sum(fig.layout.geo.domain.x) / 2,
        "xanchor": "center",
        "y": -0.04,
        "yanchor": "top",
        "len": 0.3,
        "thickness": 12,
    }

    # One regional map per pathogen; the buttons below switch between them
    for key, cfg in PATHOGENS.items():
        df = latest[key]
        label = cfg["label"]
        fig.add_trace(
            go.Choropleth(
                geojson=geojson,
                locations=df["reg_code"],
                z=df["er_rate"],
                featureidkey="properties.code",
                colorscale=cfg["map_colorscale"],
                colorbar=map_colorbar,
                marker={"line": {"color": "white", "width": 0.8}},
                customdata=df[["reg_name", "sos_rate", "week_label", "week_range"]],
                hovertemplate=(
                    "<b>%{customdata[0]}</b><br>"
                    "%{customdata[2]} (%{customdata[3]})<br>"
                    f"{label} ER visits: <b>%{{z:.1f}}</b> / 100k<br>"
                    f"{label} SOS Médecins: <b>%{{customdata[1]:.1f}}</b> / 100k"
                    "<extra></extra>"
                ),
                name=f"{label} (Regional)",
                visible=key == first_key,
            ),
            row=1,
            col=1,
        )

    # Weekly rates: ER visits shown, SOS Médecins toggled from the legend
    series = [
        ("er_rate", "ER", "ER visits", {"width": 2.2}, True),
        (
            "sos_rate",
            "SOS",
            "SOS Médecins",
            {"width": 1.5, "dash": "dot"},
            "legendonly",
        ),
    ]
    timeline_traces = []
    for column, short_name, long_name, line_style, visible in series:
        for key, cfg in PATHOGENS.items():
            df = timelines[first_area][key]
            label = cfg["label"]
            timeline_traces.append((len(fig.data), key, column))
            fig.add_trace(
                go.Scatter(
                    x=df["week_date"],
                    y=df[column],
                    mode="lines",
                    name=f"{label} {long_name}",
                    line={"color": cfg["line_color"], **line_style},
                    visible=visible,
                    customdata=df[["week_label", "week_range"]],
                    hovertemplate=(
                        "%{customdata[0]} (%{customdata[1]})<br>"
                        f"{label} {short_name}: <b>%{{y:.1f}}</b> / 100k"
                        "<extra></extra>"
                    ),
                ),
                row=1,
                col=2,
            )

    # Map viewport framing Metropolitan France, in a Lambert conformal conic
    # projection (standard parallels of Lambert-93) instead of the default
    # equirectangular one, which stretches France horizontally
    fig.update_geos(
        fitbounds="locations",
        visible=False,
        projection={"type": "conic conformal", "parallels": [44, 49]},
        row=1,
        col=1,
    )

    # Map switcher buttons: they only change the map traces (indices 0..n-1),
    # so the legend choices on the time series are kept
    map_traces = list(range(len(PATHOGENS)))
    map_buttons = [
        {
            "label": f"Map: {cfg['button_label']}",
            "method": "update",
            "args": [
                {"visible": [other == key for other in PATHOGENS]},
                {"annotations[0].text": map_titles[key]},
                map_traces,
            ],
        }
        for key, cfg in PATHOGENS.items()
    ]

    # Area switcher buttons: they swap the data of the time-series traces in
    # place, so the legend choices are kept
    def timeline_data(area: str) -> dict[str, list]:
        frames = [timelines[area][key] for _, key, _ in timeline_traces]
        return {
            "x": [df["week_date"].dt.strftime("%Y-%m-%d").tolist() for df in frames],
            "y": [
                df[column].astype(object).where(df[column].notna(), None).tolist()
                for df, (_, _, column) in zip(frames, timeline_traces, strict=True)
            ],
            "customdata": [
                df[["week_label", "week_range"]].to_numpy().tolist() for df in frames
            ],
        }

    area_buttons = [
        {
            "label": f"Chart: {area}",
            "method": "update",
            "args": [
                timeline_data(area),
                {"annotations[1].text": timeline_titles[area]},
                [index for index, _, _ in timeline_traces],
            ],
        }
        for area in TIMELINE_AREAS
    ]

    # Both button groups share the top row; the legend sits on the row below
    button_style = {
        "type": "buttons",
        "direction": "right",
        "y": 1.22,
        "xanchor": "left",
        "yanchor": "top",
        "bgcolor": "#f1f5f9",
        "bordercolor": "#cbd5e1",
    }
    fig.update_layout(
        updatemenus=[
            {**button_style, "x": 0.0, "buttons": map_buttons},
            {**button_style, "x": fig.layout.xaxis.domain[0], "buttons": area_buttons},
        ],
        xaxis={
            "title": "Week",
            "rangeselector": {
                "buttons": [
                    {
                        "count": 6,
                        "label": "6M",
                        "step": "month",
                        "stepmode": "backward",
                    },
                    {"count": 1, "label": "1Y", "step": "year", "stepmode": "backward"},
                    {"count": 3, "label": "3Y", "step": "year", "stepmode": "backward"},
                    {"step": "all", "label": "5Y"},
                ]
            },
            "rangeslider": {"visible": True, "thickness": 0.06},
            "type": "date",
        },
        yaxis={"title": "Rate per 100,000 coded visits/acts", "rangemode": "tozero"},
        hovermode="x unified",
        legend={
            "orientation": "h",
            "yanchor": "bottom",
            "y": 1.08,
            "xanchor": "right",
            "x": 1.0,
        },
        margin={"l": 20, "r": 25, "t": 135, "b": 30},
        height=640,
        template="plotly_white",
    )

    return fig


def main() -> None:
    geojson = requests.get(GEOJSON_URL, timeout=60).json()

    regional = {
        key: normalize_surveillance_df(fetch_csv(f"{key}_reg"), is_regional=True)
        for key in PATHOGENS
    }
    national = {
        key: normalize_surveillance_df(fetch_csv(f"{key}_nat"), is_regional=False)
        for key in PATHOGENS
    }

    fig = build_figure(geojson, regional, national)
    plot_html = fig.to_html(full_html=False, include_plotlyjs="cdn")

    updated_utc = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    html_page = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>France Epidemic Surveillance — Flu &amp; COVID-19</title>
  <style>
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      margin: 0 auto;
      max-width: 1400px;
      padding: 1.5rem 2rem;
      color: #1e293b;
      background: #ffffff;
    }}
    header {{
      display: flex;
      justify-content: space-between;
      align-items: baseline;
      border-bottom: 1px solid #e2e8f0;
      padding-bottom: 0.75rem;
      margin-bottom: 1rem;
    }}
    h1 {{ font-size: 1.35rem; margin: 0; }}
    .meta {{ font-size: 0.85rem; color: #64748b; }}
    footer {{
      margin-top: 1rem;
      font-size: 0.8rem;
      color: #64748b;
    }}
  </style>
</head>
<body>
  <header>
    <h1>Epidemic Surveillance in France: Grippe (Flu) &amp; COVID-19</h1>
    <span class="meta">Last updated: {updated_utc}</span>
  </header>
  {plot_html}
  <footer>
    Data: Santé publique France (SurSaUD® / Odissé) &bull;
    Boundaries: <a href="https://github.com/gregoiredavid/france-geojson">gregoiredavid/france-geojson</a>
  </footer>
</body>
</html>
"""

    SITE_DIR.mkdir(parents=True, exist_ok=True)
    (SITE_DIR / "index.html").write_text(html_page, encoding="utf-8")


if __name__ == "__main__":
    main()
