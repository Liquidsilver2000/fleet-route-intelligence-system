"""Fleet & Route Intelligence System — synthetic local demonstration."""

from pathlib import Path

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.analytics import compare_routes, fleet_snapshot, maintenance_alerts
from src.data import generate_fleet
from src.ui import apply_theme, banner, excel_bytes, kpis, plotly_style

st.set_page_config(page_title="Fleet Route Intelligence", page_icon="F", layout="wide")
apply_theme()
banner(
    "MISSION 02 / FLEET INTELLIGENCE",
    "Fleet & Route Intelligence System",
    "Synthetic GPS telemetry, interactive geospatial monitoring and transparent collection-route optimization.",
)
st.sidebar.header("Simulation controls")
seed = st.sidebar.number_input("Random seed", 1, 9999, 42)
vehicle_count = st.sidebar.slider("Fleet size", 6, 24, 15, 3)
route_type = st.sidebar.selectbox("Route visibility", ["All", "Residential", "Commercial", "Recycling"])
selected_vehicle = st.sidebar.selectbox("Inspection vehicle", [f"WP-{101 + i}" for i in range(vehicle_count)])
fleet, routes, stops, telemetry, maintenance, safety = generate_fleet(int(seed), vehicle_count)
if route_type != "All":
    ids = routes.loc[routes.route_type.eq(route_type), "route_id"]
    fleet = fleet[fleet.route_id.isin(ids)]
    stops = stops[stops.route_id.isin(ids)]
    telemetry = telemetry[telemetry.route_id.isin(ids)]
max_time = telemetry.event_time.max()
at_time = st.sidebar.slider(
    "Route playback",
    min_value=telemetry.event_time.min().to_pydatetime(),
    max_value=max_time.to_pydatetime(),
    value=max_time.to_pydatetime(),
    format="MM-DD HH:mm",
)
current = telemetry[telemetry.event_time <= at_time]
snapshot = fleet_snapshot(current)
latest = current.sort_values("event_time").groupby("vehicle_id").tail(1)
completed = (current.groupby("vehicle_id").size() // 4).sum()
kpis(
    [
        ("Active trucks", f"{snapshot['active_vehicles']} / {vehicle_count}"),
        ("Stops completed", f"{int(completed)} / {len(stops)}"),
        ("Route progress", f"{completed / len(stops):.1%}"),
        ("Avg speed", f"{snapshot['average_speed']:.1f} mph"),
        ("Fuel remaining", f"{snapshot['average_fuel']:.1f}%"),
    ]
)
map_tab, optimize, operations, architecture, downloads = st.tabs(
    ["Command center", "Route optimization", "Maintenance + safety", "Architecture", "Downloads"]
)
with map_tab:
    colors = {"Residential": "#22C55E", "Commercial": "#2EE9F6", "Recycling": "#F59E0B"}
    fig = go.Figure()
    for route_id, group in stops.groupby("route_id"):
        kind = routes.loc[routes.route_id.eq(route_id), "route_type"].iloc[0]
        fig.add_scatter(
            x=group.longitude,
            y=group.latitude,
            mode="lines+markers",
            name=f"{route_id} · {kind}",
            line={"color": colors[kind], "width": 2},
            marker={"size": 4},
        )
    selected = latest[latest.vehicle_id.eq(selected_vehicle)]
    fig.add_scatter(
        x=latest.longitude,
        y=latest.latitude,
        mode="markers",
        name="Current synthetic GPS",
        marker={"size": 12, "color": "#F4F7FF", "symbol": "diamond"},
    )
    if len(selected):
        fig.add_scatter(
            x=selected.longitude,
            y=selected.latitude,
            mode="markers+text",
            text=selected.vehicle_id,
            textposition="top center",
            name="Selected vehicle",
            marker={"size": 18, "color": "#F59E0B"},
        )
    fig.update_xaxes(title="Longitude (illustrative local network)")
    fig.update_yaxes(title="Latitude", scaleanchor="x", scaleratio=1)
    fig = plotly_style(fig)
    fig.update_layout(
        legend={
            "orientation": "h",
            "x": 0,
            "xanchor": "left",
            "y": 1.12,
            "yanchor": "bottom",
        },
        margin={"l": 45, "r": 25, "t": 105, "b": 55},
    )
    st.plotly_chart(fig, use_container_width=True)
    row = latest[latest.vehicle_id.eq(selected_vehicle)]
    if len(row):
        r = row.iloc[0]
        st.info(
            f"{r.vehicle_id} · {r.route_id} · {r.speed_mph} mph · Fuel {r.fuel_percent}% · Heading {r.heading}° · Synthetic status: En route"
        )
    st.caption(
        "Self-contained longitude/latitude fallback visualization; no external basemap or paid mapping API. Street geometry is schematic, not a navigation network."
    )
with optimize:
    route_id = st.selectbox("Route to optimize", stops.route_id.unique())
    route_stops = stops[stops.route_id.eq(route_id)]
    optimized, comparison = compare_routes(route_stops)
    c1, c2 = st.columns(2)
    c1.plotly_chart(
        plotly_style(
            px.bar(
                comparison,
                x="scenario",
                y="distance_miles",
                color="scenario",
                title="Baseline vs. optimized distance",
                color_discrete_sequence=["#A9B3C8", "#22C55E"],
            )
        ),
        use_container_width=True,
    )
    c2.plotly_chart(
        plotly_style(
            px.bar(
                comparison,
                x="scenario",
                y=["fuel_gallons", "operating_cost"],
                barmode="group",
                title="Fuel and cost model",
            )
        ),
        use_container_width=True,
    )
    saving = (1 - comparison.loc[1, "fuel_gallons"] / comparison.loc[0, "fuel_gallons"]) * 100
    st.metric("Illustrative fuel reduction", f"{saving:.1f}%")
    st.dataframe(comparison, use_container_width=True, hide_index=True)
    st.dataframe(
        optimized[["stop_id", "baseline_sequence", "optimized_sequence", "demand_tons"]],
        use_container_width=True,
        hide_index=True,
    )
with operations:
    alerts = maintenance_alerts(maintenance)
    c1, c2 = st.columns(2)
    c1.plotly_chart(
        plotly_style(
            px.bar(
                alerts,
                x="vehicle_id",
                y=["brake_health", "engine_health"],
                barmode="group",
                title="Vehicle health indicators",
            )
        ),
        use_container_width=True,
    )
    c2.plotly_chart(
        plotly_style(
            px.histogram(
                safety,
                x="event_type",
                color="severity",
                title="Synthetic safety events",
                color_discrete_sequence=["#22C55E", "#F59E0B", "#EF4444"],
            )
        ),
        use_container_width=True,
    )
    st.dataframe(alerts[alerts.service_due | alerts.health_watch], use_container_width=True, hide_index=True)
with architecture:
    st.image(str(Path(__file__).parent / "assets/diagrams/architecture.svg"), use_container_width=True)
    st.markdown(
        "GPS telemetry → validation → geospatial processing → nearest-neighbor sequencing → operational analytics. Proposed SQL Server persistence is documented separately; this application executes entirely with local synthetic data."
    )
with downloads:
    _, comparison_all = compare_routes(stops[stops.route_id.eq(stops.route_id.iloc[0])])
    report = f"SYNTHETIC FLEET REPORT\nVehicles: {len(fleet)}\nStops: {len(stops)}\nTelemetry events: {len(telemetry)}\nAverage fuel: {snapshot['average_fuel']:.1f}%\nNo actual Waste Pro telemetry or verified outcomes.\n"
    st.download_button(
        "Download GPS telemetry CSV", telemetry.to_csv(index=False), "synthetic_gps_telemetry.csv", "text/csv"
    )
    st.download_button(
        "Download fleet analytical workbook",
        excel_bytes(
            {
                "vehicles": fleet,
                "stops": stops,
                "telemetry": telemetry,
                "maintenance": maintenance_alerts(maintenance),
                "safety": safety,
            }
        ),
        "fleet_route_analysis.xlsx",
    )
    st.download_button("Download fleet report", report, "fleet_route_report.txt", "text/plain")
