"""Reproducible synthetic vehicles, collection stops and GPS telemetry."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ROUTE_TYPES = ["Residential", "Commercial", "Recycling"]


def generate_fleet(seed: int = 42, vehicles: int = 15, stops_per_route: int = 40):
    rng = np.random.default_rng(seed)
    routes = pd.DataFrame(
        {
            "route_id": [f"RT-{i + 1:03d}" for i in range(vehicles)],
            "route_type": [ROUTE_TYPES[i % 3] for i in range(vehicles)],
            "service_area": np.where(np.arange(vehicles) % 2, "Daytona North", "Daytona South"),
        }
    )
    fleet = pd.DataFrame(
        {
            "vehicle_id": [f"WP-{101 + i}" for i in range(vehicles)],
            "route_id": routes.route_id,
            "route_type": routes.route_type,
            "capacity_tons": rng.uniform(8, 16, vehicles).round(1),
            "fuel_capacity_gal": rng.integers(55, 90, vehicles),
            "status": np.where(np.arange(vehicles) < round(vehicles * 0.8), "Active", "Offline"),
        }
    )
    frames = []
    for route_index, route in routes.iterrows():
        lat0 = 29.17 + (route_index % 5) * 0.017
        lon0 = -81.07 + (route_index // 5) * 0.027
        order = np.arange(stops_per_route)
        cols = 5
        lat = lat0 + (order // cols) * 0.006 + rng.normal(0, 0.0005, stops_per_route)
        lon = lon0 + (order % cols) * 0.007 + rng.normal(0, 0.0006, stops_per_route)
        frames.append(
            pd.DataFrame(
                {
                    "stop_id": [f"ST-{route_index + 1:03d}-{i + 1:03d}" for i in range(stops_per_route)],
                    "route_id": route.route_id,
                    "baseline_sequence": order + 1,
                    "latitude": lat,
                    "longitude": lon,
                    "service_minutes": rng.integers(2, 9, stops_per_route),
                    "demand_tons": rng.uniform(0.02, 0.18, stops_per_route).round(3),
                }
            )
        )
    stops = pd.concat(frames, ignore_index=True)
    telemetry = []
    for _, vehicle in fleet.iterrows():
        route_stops = (
            stops[stops.route_id.eq(vehicle.route_id)].sort_values("baseline_sequence").reset_index(drop=True)
        )
        expanded = route_stops.loc[route_stops.index.repeat(4)].reset_index(drop=True)
        count = len(expanded)
        times = pd.date_range("2026-01-05 06:00", periods=count, freq="2min")
        speeds = rng.uniform(8, 32, count).round(1)
        fuel = np.linspace(92, 45, count) + rng.normal(0, 0.3, count)
        telemetry.append(
            pd.DataFrame(
                {
                    "vehicle_id": vehicle.vehicle_id,
                    "route_id": vehicle.route_id,
                    "event_time": times,
                    "latitude": expanded.latitude + rng.normal(0, 0.0001, count),
                    "longitude": expanded.longitude + rng.normal(0, 0.0001, count),
                    "speed_mph": speeds,
                    "heading": rng.integers(0, 360, count),
                    "fuel_percent": fuel.round(1),
                    "idle_minutes": np.where(speeds < 10, rng.integers(1, 6, count), 0),
                }
            )
        )
    maintenance = pd.DataFrame(
        {
            "vehicle_id": fleet.vehicle_id,
            "odometer": rng.integers(24000, 140000, vehicles),
            "next_service_miles": rng.integers(25000, 145000, vehicles),
            "brake_health": rng.uniform(55, 100, vehicles).round(1),
            "engine_health": rng.uniform(60, 100, vehicles).round(1),
        }
    )
    safety = pd.DataFrame(
        {
            "vehicle_id": rng.choice(fleet.vehicle_id, 60),
            "event_time": pd.date_range("2025-12-01", periods=60, freq="12h"),
            "event_type": rng.choice(["Harsh braking", "Rapid acceleration", "Speeding", "Seatbelt"], 60),
            "severity": rng.choice(["Low", "Medium", "High"], 60, p=[0.6, 0.3, 0.1]),
        }
    )
    return fleet, routes, stops, pd.concat(telemetry, ignore_index=True), maintenance, safety


def write_sources(directory: str | Path, seed: int = 42):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    names = ["vehicles", "routes", "collection_stops", "gps_telemetry", "maintenance", "safety_events"]
    for name, frame in zip(names, generate_fleet(seed)):
        frame.to_csv(directory / f"{name}.csv", index=False)
