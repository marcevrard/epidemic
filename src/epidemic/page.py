"""HTML page around the Plotly figures."""

import json
from datetime import UTC, datetime
from importlib.resources import files
from pathlib import Path
from string import Template

import plotly.graph_objects as go
import plotly.io as pio
from plotly.offline import get_plotlyjs_version

TEMPLATE = files("epidemic") / "templates" / "index.html"


def _script_json(obj: object) -> str:
    """JSON safe to embed in a <script> element."""
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace(
        "</", "<\\/"
    )


def figures_json(figures: dict[str, go.Figure]) -> tuple[str, str]:
    """Serialize the figures, with the map boundaries stored once.

    Return (figures, geojson) as JSON. The page puts the boundaries back
    into each choropleth trace before drawing.
    """
    specs = {name: json.loads(pio.to_json(fig)) for name, fig in figures.items()}
    geojson = None
    for spec in specs.values():
        for trace in spec["data"]:
            if trace["type"] == "choropleth":
                geojson = trace.pop("geojson")
    return _script_json(specs), _script_json(geojson)


def render_page(figures: dict[str, go.Figure], updated: datetime | None = None) -> str:
    """Fill the page template with the figures and the update time (UTC).

    figures holds the "desktop", "map" (phone portrait), and "timeline"
    (phone landscape) figures.
    """
    updated = updated or datetime.now(UTC)
    figures_spec, geojson = figures_json(figures)
    return Template(TEMPLATE.read_text(encoding="utf-8")).substitute(
        updated_utc=updated.strftime("%Y-%m-%d %H:%M UTC"),
        plotlyjs_url=f"https://cdn.plot.ly/plotly-{get_plotlyjs_version()}.min.js",
        figures_json=figures_spec,
        geojson_json=geojson,
    )


def write_page(html: str, site_dir: Path) -> Path:
    """Write the page as site_dir/index.html and return its path."""
    site_dir.mkdir(parents=True, exist_ok=True)
    path = site_dir / "index.html"
    path.write_text(html, encoding="utf-8")
    return path
