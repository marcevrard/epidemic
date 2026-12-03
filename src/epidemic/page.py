"""HTML page around the Plotly figure."""

from datetime import UTC, datetime
from importlib.resources import files
from pathlib import Path
from string import Template

import plotly.graph_objects as go

TEMPLATE = files("epidemic") / "templates" / "index.html"


def render_page(fig: go.Figure, updated: datetime | None = None) -> str:
    """Fill the page template with the figure and the update time (UTC)."""
    updated = updated or datetime.now(UTC)
    return Template(TEMPLATE.read_text(encoding="utf-8")).substitute(
        updated_utc=updated.strftime("%Y-%m-%d %H:%M UTC"),
        plot_html=fig.to_html(full_html=False, include_plotlyjs="cdn"),
    )


def write_page(html: str, site_dir: Path) -> Path:
    """Write the page as site_dir/index.html and return its path."""
    site_dir.mkdir(parents=True, exist_ok=True)
    path = site_dir / "index.html"
    path.write_text(html, encoding="utf-8")
    return path
