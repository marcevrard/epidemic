"""Entry point: fetch the data, build the figure, and write the static site."""

from epidemic.config import SITE_DIR
from epidemic.data import SurveillanceData, load_geojson
from epidemic.figure import build_figure
from epidemic.page import render_page, write_page


def main() -> None:
    data = SurveillanceData.load()
    fig = build_figure(load_geojson(), data)
    write_page(render_page(fig), SITE_DIR)


if __name__ == "__main__":
    main()
