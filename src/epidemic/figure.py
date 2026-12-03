"""Plotly figures: regional map and weekly time series, with their switches.

The desktop figure shows both side by side. Phones get one figure each:
the map in portrait, the time series in landscape.
"""

import plotly.graph_objects as go
from plotly.subplots import make_subplots

from epidemic.config import PATHOGENS, TIMELINE_AREAS
from epidemic.data import SurveillanceData

# Time-series lines: (column, hover name, legend name, line style, visibility).
# ER visits are shown; SOS Médecins rates are toggled from the legend.
SERIES = (
    ("er_rate", "ER", "ER visits", {"width": 2.2}, True),
    ("sos_rate", "SOS", "SOS Médecins", {"width": 1.5, "dash": "dot"}, "legendonly"),
)

FIRST_AREA = next(iter(TIMELINE_AREAS))

BUTTON_STYLE = {
    "type": "buttons",
    "direction": "right",
    "y": 1.22,
    "xanchor": "left",
    "yanchor": "top",
    "bgcolor": "#f1f5f9",
    "bordercolor": "#cbd5e1",
}

# On phones, the buttons sit a fixed number of pixels above the plot area
# (above its title), whatever the screen height
PHONE_BUTTON_STYLE = {**BUTTON_STYLE, "y": 1.0, "yanchor": "bottom"}

RANGE_BUTTONS = [
    {"count": 6, "label": "6M", "step": "month", "stepmode": "backward"},
    {"count": 1, "label": "1Y", "step": "year", "stepmode": "backward"},
    {"count": 3, "label": "3Y", "step": "year", "stepmode": "backward"},
    {"step": "all", "label": "5Y"},
]


def _map_title(
    data: SurveillanceData, key: str, label: str, compact: bool = False
) -> str:
    """Map title; compact puts the week on a second line (phones)."""
    latest = data.latest_regional(key)
    week = f"{latest['week_label'].iloc[0]}, {latest['week_range'].iloc[0]}"
    if compact:
        return f"Regional {label} ER Visits<br>{week}"
    return f"Regional {label} ER Visits ({week})"


def _timeline_title(area: str) -> str:
    return f"{area} Weekly Evolution (per 100k)"


def _add_map_traces(
    fig: go.Figure, data: SurveillanceData, geojson: dict, colorbar: dict
) -> None:
    """Add one regional map per pathogen; only the first is visible."""
    for i, p in enumerate(PATHOGENS):
        df = data.latest_regional(p.key)
        fig.add_trace(
            go.Choropleth(
                geojson=geojson,
                locations=df["reg_code"],
                z=df["er_rate"],
                featureidkey="properties.code",
                colorscale=p.map_colorscale,
                colorbar=colorbar,
                marker={"line": {"color": "white", "width": 0.8}},
                customdata=df[["reg_name", "sos_rate", "week_label", "week_range"]],
                hovertemplate=(
                    "<b>%{customdata[0]}</b><br>"
                    "%{customdata[2]} (%{customdata[3]})<br>"
                    f"{p.label} ER visits: <b>%{{z:.1f}}</b> / 100k<br>"
                    f"{p.label} SOS Médecins: <b>%{{customdata[1]:.1f}}</b> / 100k"
                    "<extra></extra>"
                ),
                name=f"{p.label} (Regional)",
                visible=i == 0,
            ),
            row=1,
            col=1,
        )

    # Lambert conformal conic projection (standard parallels of Lambert-93)
    # instead of the default equirectangular one, which stretches France
    fig.update_geos(
        fitbounds="locations",
        visible=False,
        projection={"type": "conic conformal", "parallels": [44, 49]},
        row=1,
        col=1,
    )


def _add_timeline_traces(
    fig: go.Figure, data: SurveillanceData, col: int, short_legend: bool = False
) -> list[tuple]:
    """Add the weekly lines for the first area.

    Return (trace index, pathogen key, column) for each line, in trace order.
    """
    traces = []
    for column, short_name, long_name, line_style, visible in SERIES:
        legend_name = short_name if short_legend else long_name
        for p in PATHOGENS:
            df = data.timeline(FIRST_AREA, p.key)
            traces.append((len(fig.data), p.key, column))
            fig.add_trace(
                go.Scatter(
                    x=df["week_date"],
                    y=df[column],
                    mode="lines",
                    name=f"{p.label} {legend_name}",
                    line={"color": p.line_color, **line_style},
                    visible=visible,
                    customdata=df[["week_label", "week_range"]],
                    hovertemplate=(
                        "%{customdata[0]} (%{customdata[1]})<br>"
                        f"{p.label} {short_name}: <b>%{{y:.1f}}</b> / 100k"
                        "<extra></extra>"
                    ),
                ),
                row=1,
                col=col,
            )
    return traces


def _map_buttons(
    data: SurveillanceData, prefix: str = "Map: ", compact: bool = False
) -> list[dict]:
    """Switch between maps; only the map traces change, so the legend is kept.

    The map title is the figure's first annotation.
    """
    map_traces = list(range(len(PATHOGENS)))
    return [
        {
            "label": f"{prefix}{p.button_label}",
            "method": "update",
            "args": [
                {"visible": [other.key == p.key for other in PATHOGENS]},
                {"annotations[0].text": _map_title(data, p.key, p.label, compact)},
                map_traces,
            ],
        }
        for p in PATHOGENS
    ]


def _area_buttons(
    data: SurveillanceData,
    traces: list[tuple],
    prefix: str = "Chart: ",
    title_index: int = 1,
) -> list[dict]:
    """Switch the time-series area by swapping the trace data in place.

    The time-series title is the annotation at title_index.
    """

    def timeline_data(area: str) -> dict[str, list]:
        frames = [data.timeline(area, key) for _, key, _ in traces]
        return {
            "x": [df["week_date"].dt.strftime("%Y-%m-%d").tolist() for df in frames],
            "y": [
                df[column].astype(object).where(df[column].notna(), None).tolist()
                for df, (_, _, column) in zip(frames, traces, strict=True)
            ],
            "customdata": [
                df[["week_label", "week_range"]].to_numpy().tolist() for df in frames
            ],
        }

    return [
        {
            "label": f"{prefix}{area}",
            "method": "update",
            "args": [
                timeline_data(area),
                {f"annotations[{title_index}].text": _timeline_title(area)},
                [index for index, _, _ in traces],
            ],
        }
        for area in TIMELINE_AREAS
    ]


def _apply_layout(
    fig: go.Figure, map_buttons: list[dict], area_buttons: list[dict]
) -> None:
    """Place both button groups on the top row, the legend on the row below."""
    fig.update_layout(
        updatemenus=[
            {**BUTTON_STYLE, "x": 0.0, "buttons": map_buttons},
            {**BUTTON_STYLE, "x": fig.layout.xaxis.domain[0], "buttons": area_buttons},
        ],
        xaxis={
            "title": "Week",
            "rangeselector": {"buttons": RANGE_BUTTONS},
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


def build_figure(geojson: dict, data: SurveillanceData) -> go.Figure:
    """Create the desktop figure: regional map + weekly time series."""
    first = PATHOGENS[0]
    fig = make_subplots(
        rows=1,
        cols=2,
        column_widths=[0.46, 0.54],
        specs=[[{"type": "choropleth"}, {"type": "xy"}]],
        subplot_titles=(
            _map_title(data, first.key, first.label),
            _timeline_title(FIRST_AREA),
        ),
        horizontal_spacing=0.06,
    )
    # Horizontal colorbar centered under the map, clear of the time-series axis
    colorbar = {
        "title": {"text": "ER / 100k", "side": "right"},
        "orientation": "h",
        "x": sum(fig.layout.geo.domain.x) / 2,
        "xanchor": "center",
        "y": -0.04,
        "yanchor": "top",
        "len": 0.3,
        "thickness": 12,
    }
    _add_map_traces(fig, data, geojson, colorbar)
    traces = _add_timeline_traces(fig, data, col=2)
    _apply_layout(fig, _map_buttons(data), _area_buttons(data, traces))
    return fig


def build_map_figure(geojson: dict, data: SurveillanceData) -> go.Figure:
    """Create the phone portrait figure: the regional map alone.

    It has no fixed height: it fills its container.
    """
    first = PATHOGENS[0]
    fig = make_subplots(
        rows=1,
        cols=1,
        specs=[[{"type": "choropleth"}]],
        subplot_titles=(_map_title(data, first.key, first.label, compact=True),),
    )
    colorbar = {
        "title": {"text": "ER / 100k", "side": "top"},
        "orientation": "h",
        "x": 0.5,
        "xanchor": "center",
        "y": -0.02,
        "yanchor": "top",
        "len": 0.8,
        "thickness": 12,
    }
    _add_map_traces(fig, data, geojson, colorbar)
    fig.update_layout(
        updatemenus=[
            {
                **PHONE_BUTTON_STYLE,
                "x": 0.5,
                "xanchor": "center",
                "pad": {"b": 50},
                "buttons": _map_buttons(data, prefix="", compact=True),
            }
        ],
        # Panning the map would trap the page scroll; tapping still shows
        # the region's values
        dragmode=False,
        margin={"l": 5, "r": 5, "t": 95, "b": 65},
        template="plotly_white",
    )
    return fig


def build_timeline_figure(data: SurveillanceData) -> go.Figure:
    """Create the phone landscape figure: the weekly time series alone.

    It has no fixed height: it fills its container.
    """
    fig = make_subplots(rows=1, cols=1, subplot_titles=(_timeline_title(FIRST_AREA),))
    traces = _add_timeline_traces(fig, data, col=1, short_legend=True)
    fig.update_layout(
        updatemenus=[
            {
                **PHONE_BUTTON_STYLE,
                "x": 0.0,
                "pad": {"b": 30},
                "buttons": _area_buttons(data, traces, prefix="", title_index=0),
            }
        ],
        xaxis={"rangeselector": {"buttons": RANGE_BUTTONS}, "type": "date"},
        yaxis={"rangemode": "tozero", "fixedrange": True},
        hovermode="x unified",
        # Top right of the figure, level with the area buttons
        legend={
            "orientation": "h",
            "yref": "container",
            "yanchor": "top",
            "y": 1.0,
            "xanchor": "right",
            "x": 1.0,
        },
        font={"size": 11},
        margin={"l": 40, "r": 10, "t": 68, "b": 25},
        template="plotly_white",
    )
    return fig


def build_figures(geojson: dict, data: SurveillanceData) -> dict[str, go.Figure]:
    """Create the figures of the page, keyed by the view that shows them."""
    return {
        "desktop": build_figure(geojson, data),
        "map": build_map_figure(geojson, data),
        "timeline": build_timeline_figure(data),
    }
