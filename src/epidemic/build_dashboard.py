"""Entry point: fetch the data, build the figures, and write the static site."""

from epidemic.config import SITE_DIR
from epidemic.data import SurveillanceData, load_geojson
from epidemic.figure import build_figures
from epidemic.page import render_page, write_page


def main() -> None:
    data = SurveillanceData.load()
    figures = build_figures(load_geojson(), data)
    write_page(render_page(figures), SITE_DIR)


if __name__ == "__main__":
    main()
