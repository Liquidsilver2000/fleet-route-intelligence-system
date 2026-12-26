import pandas as pd

from src.analytics import (
    compare_routes,
    fleet_snapshot,
    haversine_miles,
    maintenance_alerts,
)
from src.data import generate_fleet


def test_generation_reproducible():
    a = generate_fleet(8, 6, 10)
    b = generate_fleet(8, 6, 10)
    for left, right in zip(a, b):
        pd.testing.assert_frame_equal(left, right)
    assert len(a[0]) == 6
    assert len(a[2]) == 60


def test_haversine_zero_and_known_distance():
    assert haversine_miles(29.21, -81.02, 29.21, -81.02) == 0
    assert 54 < haversine_miles(29.21, -81.02, 30.0, -81.02) < 56


def test_optimization_returns_all_stops_and_metrics():
    stops = generate_fleet(4, 6, 12)[2]
    one = stops[stops.route_id.eq("RT-001")]
    optimized, comparison = compare_routes(one)
    assert len(optimized) == len(one)
    assert set(optimized.stop_id) == set(one.stop_id)
    assert comparison.distance_miles.iloc[1] <= comparison.distance_miles.iloc[0] + 0.01
    assert (comparison.operating_cost > 0).all()


def test_snapshot_and_maintenance():
    fleet, _, _, telemetry, maintenance, _ = generate_fleet(2, 6, 8)
    snapshot = fleet_snapshot(telemetry)
    assert snapshot["active_vehicles"] == 6
    assert snapshot["idle_minutes"] >= 0
    alerts = maintenance_alerts(maintenance)
    assert {"service_due", "health_watch"}.issubset(alerts.columns)
