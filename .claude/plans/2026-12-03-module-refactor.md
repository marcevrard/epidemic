# Split `build_dashboard.py` into modules

## Context

`src/epidemic/build_dashboard.py` has grown to 505 lines that do five separate jobs:

- configuration;
- downloading and normalizing the Odissé data;
- the map;
- the time series and its France / Île-de-France switch;
- the HTML page.

`build_figure` alone is about 220 lines, and the page template is an f-string full of doubled braces (`{{ }}`).
The goal is one module per job, with no change in behavior: the same CSVs, the same figure, and the same page.

**On object-oriented programming:** a class hierarchy would not pay off here, because the code is a straight pipeline (fetch → normalize → plot → write) with no state to manage.
Two small dataclasses do help, though:

- a frozen `Pathogen` dataclass, instead of the `PATHOGENS` dicts of strings, so typos in keys such as `cfg["map_colorscale"]` become attribute errors that editors and linters catch;
- a `SurveillanceData` dataclass that holds the normalized frames and answers "data for this area", replacing the dict-of-dicts juggling in `build_figure`.

Everything else stays as plain functions.

## Target layout

```
src/epidemic/
├── __init__.py
├── config.py            # constants only
├── data.py              # download, normalization, SurveillanceData
├── figure.py            # Plotly figure: map, time series, buttons, layout
├── page.py              # HTML page around the figure
├── templates/index.html # page template (string.Template, $-placeholders)
└── build_dashboard.py   # main(): load → figure → page (entry point unchanged)
tests/
├── test_data.py
└── test_figure.py
```

`pyproject.toml` keeps `build-dashboard = "epidemic.build_dashboard:main"`, so the workflows and the README commands don't change.
Hatch already packages everything under `src/epidemic`, including `templates/`.

## Steps

### 1. `config.py`

Move these from `build_dashboard.py`: `GEOJSON_URL`, `GITHUB_DATA_BASE_URL`, `ODISSE_BASE`, `DATASETS`, `METRO_REGIONS`, `TIMELINE_AREAS`, `DATA_DIR`, and `SITE_DIR`.

- Add `HISTORY_YEARS = 5`, which replaces the hard-coded `years=5` in `normalize_surveillance_df`.
- Replace the `PATHOGENS` dict with a tuple of a frozen `Pathogen` dataclass (`key`, `label`, `button_label`, `map_colorscale`, `line_color`).
- Derive the dataset keys from it (`f"{p.key}_reg"`, `f"{p.key}_nat"`), as `main()` does today.

### 2. `data.py`

Move `fetch_csv`, `_find_col`, `format_week_range`, and `normalize_surveillance_df` unchanged, except for using `HISTORY_YEARS`.

- Add `load_geojson()`, which moves the `requests.get(GEOJSON_URL)` call out of `main()`.
- Add the `SurveillanceData` dataclass:
  - fields `regional` and `national`, of type `dict[str, pd.DataFrame]`, keyed by pathogen;
  - a `load()` classmethod that does what `main()` does today (fetch + normalize, 4 datasets);
  - `latest_regional(key)`, the latest week's rows, now computed in `build_figure`;
  - `timeline(area)`, which returns the national frames or one region's rows, replacing the `timelines` dict comprehension in `build_figure`.

### 3. `figure.py`

Split `build_figure` into small private functions, each about 30–60 lines:

- `_add_map_traces(fig, data, geojson)`, which returns the map titles;
- `_add_timeline_traces(fig, data)`, which returns the trace index list;
- `_map_buttons(...)` and `_area_buttons(...)`, which keep the current `timeline_data` logic;
- `_apply_layout(fig, map_buttons, area_buttons)`, with the rangeselector, legend, margins, and projection.

`build_figure(geojson, data)` calls these in order.
The trace order (maps first, then ER and SOS lines) and every style value stay identical.

### 4. `page.py` and `templates/index.html`

Move the HTML into `templates/index.html` as a `string.Template`, with `$updated_utc` and `$plot_html` placeholders and plain `{ }` in the CSS.
`render_page(fig) -> str` reads the template with `importlib.resources`, and `write_page(html, SITE_DIR)` writes it out.

### 5. `build_dashboard.py`

Reduce it to a `main()` of about 10 lines: `SurveillanceData.load()` → `load_geojson()` → `build_figure()` → `write_page()`.

### 6. Tests

- Add pytest with `uv add --dev pytest`.
- **`tests/test_data.py`:**
  - `format_week_range` cases (same month, across months, across years: Nov 23–29, Nov 30 – Dec 6, Dec 28 – Jan 3);
  - `normalize_surveillance_df` on a tiny in-memory frame (age filter, region codes, week label and range);
  - `SurveillanceData.timeline("Île-de-France")`, which must keep only region `11`.
- **`tests/test_figure.py`:** build the figure from small synthetic frames, then check the trace count and order, the button labels, and that the area buttons target traces 2–5.
- Add a `uv run pytest` step to `.github/workflows/ci.yaml` after `uv sync --locked`.

### 7. Docs

Update the "Repository Structure" tree in `README.md`.

## Verification

1. **Before** the refactor, use the committed `data/*.csv` and the cached GeoJSON to save `fig.to_json()` to the scratchpad (the offline `render.py` approach used earlier).
2. **After** the refactor, produce the same JSON and diff it. It must be identical.
   This holds as long as both runs happen on the same day, because the 5-year cutoff uses today's date.
3. Run `uv run ruff format`, `uv run ruff check --extend-select I,UP`, and `uv run pytest`.
4. Run `uv run build-dashboard` in a scratch folder against live data. The CSVs must be byte-identical to the repo's, and `_site/index.html` must be non-empty and match the previous page apart from the timestamp.
5. Run actionlint on `ci.yaml`.
