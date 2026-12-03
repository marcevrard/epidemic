"""Data sources, display settings, and paths for the dashboard."""

import os
from dataclasses import dataclass
from pathlib import Path

# ---------------------------------------------------------------------------
# Data sources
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

# Trailing window kept from each dataset
HISTORY_YEARS = 5


# ---------------------------------------------------------------------------
# Display settings
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Pathogen:
    """A monitored pathogen: its dataset key prefix and how it is drawn."""

    key: str
    label: str
    button_label: str
    map_colorscale: str
    line_color: str


# In trace order: the first map shows at load
PATHOGENS = (
    Pathogen("flu", "Flu", "Grippe (Flu)", "YlOrRd", "#d95f02"),
    Pathogen("covid", "COVID-19", "COVID-19", "PuBuGn", "#1b9e77"),
)

# Areas the time series can show: national data, or one region's rows
# from the regional datasets (None means national)
TIMELINE_AREAS = {"France": None, "Île-de-France": "11"}

# ---------------------------------------------------------------------------
# Paths (relative to the working directory, the repository root in CI)
# ---------------------------------------------------------------------------
DATA_DIR = Path("data")
SITE_DIR = Path("_site")
