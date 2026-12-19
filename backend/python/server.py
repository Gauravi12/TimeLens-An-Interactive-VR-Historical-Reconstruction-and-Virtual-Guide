"""
FastAPI backend service for TimeLens VR (Godot 4 + OpenXR).
Provides historical tour stop metadata, NumPy sightline & solar lighting calculations,
and exploration telemetry tracking over HTTP JSON.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

from .taj_analytics import compute_all_stops, compute_solar_lighting, compute_stop_metrics
from .taj_data import LAYOUT, TOUR_STOPS

app = FastAPI(
    title="TimeLens Taj Mahal VR Backend",
    version="1.0.0",
    description="Historical tour guide metadata, NumPy solar/sightline analytics, and session telemetry.",
)


class TelemetryEvent(BaseModel):
    mode: Literal["Walk", "Orbit", "Tour", "VR"]
    stop_id: int | None = Field(default=None, ge=1, le=9)
    vr_active: bool = False
    position_godot: list[float] = Field(default_factory=lambda: [0.0, 0.05, 226.0], min_length=3, max_length=3)
    note: str | None = None


_TELEMETRY_LOG: list[dict] = []


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "service": "timelens-backend",
        "stops": len(TOUR_STOPS),
        "telemetry_events": len(_TELEMETRY_LOG),
    }


@app.get("/api/stops")
def get_all_stops() -> dict:
    return compute_all_stops()


@app.get("/api/stops/{stop_id}")
def get_stop(stop_id: int) -> dict:
    if stop_id < 1 or stop_id > len(TOUR_STOPS):
        raise HTTPException(status_code=404, detail=f"Stop {stop_id} not found (valid range 1..{len(TOUR_STOPS)})")
    import numpy as np
    from .taj_data import unity_to_godot

    idx = stop_id - 1
    prev_eye = np.array(unity_to_godot(TOUR_STOPS[idx - 1]["eye_unity"]), dtype=np.float64) if idx > 0 else None
    return compute_stop_metrics(TOUR_STOPS[idx], prev_eye)


@app.get("/api/architecture")
def get_architecture() -> dict:
    return LAYOUT


@app.get("/api/sun")
def get_sun_lighting(
    hour: float = Query(default=10.5, ge=0.0, le=24.0),
    day_of_year: int = Query(default=80, ge=1, le=365),
) -> dict:
    return compute_solar_lighting(hour=hour, day_of_year=day_of_year)


@app.post("/api/telemetry")
def post_telemetry(event: TelemetryEvent) -> dict:
    entry = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        **event.model_dump(),
    }
    _TELEMETRY_LOG.append(entry)
    visited = sorted({e["stop_id"] for e in _TELEMETRY_LOG if e["stop_id"] is not None})
    return {
        "recorded": True,
        "total_events": len(_TELEMETRY_LOG),
        "visited_stops": visited,
    }


@app.get("/api/telemetry")
def get_telemetry() -> dict:
    visited = sorted({e["stop_id"] for e in _TELEMETRY_LOG if e["stop_id"] is not None})
    return {
        "total_events": len(_TELEMETRY_LOG),
        "visited_stops": visited,
        "events": _TELEMETRY_LOG[-50:],
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("backend.python.server:app", host="127.0.0.1", port=8765, reload=False)
