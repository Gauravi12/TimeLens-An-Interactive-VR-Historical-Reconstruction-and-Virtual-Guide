"""Unit and API route tests for the TimeLens Python backend."""
from __future__ import annotations

import os
import sys

import pytest
from fastapi import HTTPException

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from backend.python import server  # noqa: E402
from backend.python.taj_analytics import compute_solar_lighting  # noqa: E402
from backend.python.taj_data import TOUR_STOPS, unity_to_godot  # noqa: E402


def test_health():
    data = server.health()
    assert data["status"] == "ok"
    assert data["stops"] == 9


def test_get_all_stops_and_coords():
    data = server.get_all_stops()
    assert data["count"] == 9
    assert data["total_path_m"] > 200.0
    assert data["estimated_total_tour_s"] > 260.0
    first = data["stops"][0]
    assert first["eye_godot"] == unity_to_godot(TOUR_STOPS[0]["eye_unity"])
    assert first["look_godot"] == unity_to_godot(TOUR_STOPS[0]["look_unity"])


def test_get_single_stop_and_404():
    data = server.get_stop(7)
    assert "Jali Screen" in data["title"]
    assert data["sightline_distance_m"] > 5.0

    with pytest.raises(HTTPException) as exc:
        server.get_stop(99)
    assert exc.value.status_code == 404


def test_architecture_and_solar():
    arch = server.get_architecture()
    assert arch["dome_height_m"] == 26.3

    noon = compute_solar_lighting(12.0, 80)
    sunset = compute_solar_lighting(18.0, 80)
    assert noon["altitude_deg"] > sunset["altitude_deg"]
    assert noon["sun_intensity"] > sunset["sun_intensity"]

    sun = server.get_sun_lighting(10.5, 80)
    assert sun["is_daylight"] is True


def test_telemetry_roundtrip():
    ev = server.TelemetryEvent(
        mode="Tour", stop_id=3, vr_active=False, position_godot=[0.0, 3.5, 138.0]
    )
    payload = server.post_telemetry(ev)
    assert payload["recorded"] is True
    assert 3 in payload["visited_stops"]
    summary = server.get_telemetry()
    assert summary["total_events"] >= 1
