from epidemic.config import PATHOGENS, TIMELINE_AREAS
from epidemic.figure import build_figure
from epidemic.page import render_page

GEOJSON = {"type": "FeatureCollection", "features": []}


def test_trace_order_and_visibility(data) -> None:
    fig = build_figure(GEOJSON, data)
    names = [trace.name for trace in fig.data]
    assert names == [
        "Flu (Regional)",
        "COVID-19 (Regional)",
        "Flu ER visits",
        "COVID-19 ER visits",
        "Flu SOS Médecins",
        "COVID-19 SOS Médecins",
    ]
    assert [trace.visible for trace in fig.data] == [
        True,
        False,
        True,
        True,
        "legendonly",
        "legendonly",
    ]


def test_buttons(data) -> None:
    fig = build_figure(GEOJSON, data)
    map_menu, area_menu = fig.layout.updatemenus
    assert [b.label for b in map_menu.buttons] == [
        f"Map: {p.button_label}" for p in PATHOGENS
    ]
    assert [b.label for b in area_menu.buttons] == [
        f"Chart: {area}" for area in TIMELINE_AREAS
    ]
    # Map buttons change only the maps; area buttons only the time series
    assert all(list(b.args[2]) == [0, 1] for b in map_menu.buttons)
    assert all(list(b.args[2]) == [2, 3, 4, 5] for b in area_menu.buttons)
    idf = area_menu.buttons[1].args
    assert idf[1] == {
        "annotations[1].text": "Île-de-France Weekly Evolution (per 100k)"
    }
    # Île-de-France values come from region 11 (rate 100 + 11)
    assert idf[0]["y"][0] == [111.0, 111.0]


def test_render_page(data) -> None:
    html = render_page(build_figure(GEOJSON, data))
    assert html.startswith("<!DOCTYPE html>")
    assert "Last updated: " in html
    assert "$" not in html.split("<script", 1)[0]
