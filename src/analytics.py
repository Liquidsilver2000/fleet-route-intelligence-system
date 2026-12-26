"""Transparent geospatial and route optimization calculations."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd


def haversine_miles(lat1, lon1, lat2, lon2):
    radius = 3958.8
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(a))


def nearest_neighbor(stops: pd.DataFrame) -> pd.DataFrame:
    remaining = stops.copy().reset_index(drop=True)
    current = remaining.iloc[0]
    ordered = []
    while len(remaining):
        distances = remaining.apply(
            lambda r: haversine_miles(current.latitude, current.longitude, r.latitude, r.longitude), axis=1
        )
        index = distances.idxmin()
        current = remaining.loc[index]
        ordered.append(current)
        remaining = remaining.drop(index)
    result = pd.DataFrame(ordered).reset_index(drop=True)
    result["optimized_sequence"] = np.arange(1, len(result) + 1)
    return result


def route_metrics(
    stops: pd.DataFrame,
    sequence_column="baseline_sequence",
    average_mph=20,
    fuel_mpg=4.2,
    hourly_cost=72,
    fuel_price=3.8,
):
    ordered = stops.sort_values(sequence_column)
    distance = 0.0
    for a, b in zip(ordered.iloc[:-1].itertuples(), ordered.iloc[1:].itertuples()):
        distance += haversine_miles(a.latitude, a.longitude, b.latitude, b.longitude)
    service = ordered.service_minutes.sum()
    duration = distance / average_mph * 60 + service
    fuel = distance / fuel_mpg
    return {
        "distance_miles": round(distance, 2),
        "duration_minutes": round(duration, 1),
        "fuel_gallons": round(fuel, 2),
        "operating_cost": round(duration / 60 * hourly_cost + fuel * fuel_price, 2),
        "stops": len(ordered),
    }


def compare_routes(stops: pd.DataFrame):
    baseline = route_metrics(stops)
    optimized_stops = nearest_neighbor(stops)
    optimized = route_metrics(optimized_stops, "optimized_sequence")
    comparison = pd.DataFrame([{"scenario": "Baseline", **baseline}, {"scenario": "Optimized", **optimized}])
    return optimized_stops, comparison


def fleet_snapshot(telemetry: pd.DataFrame, at_time=None):
    frame = telemetry.copy()
    frame["event_time"] = pd.to_datetime(frame.event_time)
    if at_time is not None:
        frame = frame[frame.event_time <= pd.Timestamp(at_time)]
    latest = frame.sort_values("event_time").groupby("vehicle_id").tail(1)
    return {
        "active_vehicles": int(latest.vehicle_id.nunique()),
        "average_speed": float(latest.speed_mph.mean()),
        "average_fuel": float(latest.fuel_percent.mean()),
        "idle_minutes": int(frame.idle_minutes.sum()),
    }


def maintenance_alerts(maintenance: pd.DataFrame):
    result = maintenance.copy()
    result["service_due"] = result.odometer >= result.next_service_miles
    result["health_watch"] = (result.brake_health < 70) | (result.engine_health < 70)
    return result
