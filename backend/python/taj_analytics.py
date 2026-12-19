"""
NumPy-backed numerical analytics and solar simulation calculations for TimeLens.
"""
from __future__ import annotations

import math
from typing import Any
import numpy as np

from .taj_data import LAYOUT, MOVE_DURATION_S, TOUR_STOPS, WAIT_AFTER_CLIP_S, unity_to_godot


def compute_stop_metrics(stop: dict[str, Any], prev_eye_godot: np.ndarray | None = None) -> dict[str, Any]:
    eye_g = np.array(unity_to_godot(stop["eye_unity"]), dtype=np.float64)
    look_g = np.array(unity_to_godot(stop["look_unity"]), dtype=np.float64)
    sight = look_g - eye_g
    sight_dist = float(np.linalg.norm(sight))
    horiz_dist = float(np.hypot(sight[0], sight[2]))
    pitch_deg = float(np.degrees(np.arctan2(sight[1], max(1e-6, horiz_dist))))
    dist_prev = float(np.linalg.norm(eye_g - prev_eye_godot)) if prev_eye_godot is not None else 0.0

    return {
        **stop,
        "eye_godot": eye_g.round(4).tolist(),
        "look_godot": look_g.round(4).tolist(),
        "sightline_distance_m": round(sight_dist, 2),
        "sightline_pitch_deg": round(pitch_deg, 2),
        "distance_from_prev_m": round(dist_prev, 2),
    }


def compute_all_stops() -> dict[str, Any]:
    enriched: list[dict[str, Any]] = []
    prev_eye: np.ndarray | None = None
    total_path_m = 0.0
    total_audio_s = 0.0

    for stop in TOUR_STOPS:
        item = compute_stop_metrics(stop, prev_eye)
        total_path_m += item["distance_from_prev_m"]
        total_audio_s += item["audio_duration_s"]
        prev_eye = np.array(item["eye_godot"], dtype=np.float64)
        enriched.append(item)

    total_tour_s = total_audio_s + len(enriched) * (MOVE_DURATION_S + WAIT_AFTER_CLIP_S)
    return {
        "count": len(enriched),
        "move_duration_s": MOVE_DURATION_S,
        "wait_after_clip_s": WAIT_AFTER_CLIP_S,
        "total_path_m": round(total_path_m, 2),
        "total_audio_s": round(total_audio_s, 2),
        "estimated_total_tour_s": round(total_tour_s, 2),
        "stops": enriched,
    }


def compute_solar_lighting(hour: float, day_of_year: int = 80) -> dict[str, Any]:
    """
    Computes sun altitude, azimuth, directional light pitch/yaw (Godot degrees),
    and warm-to-golden sunlight color for Agra (27.1751 N) at local solar hour.
    Default day_of_year=80 (~March 21 equinox).
    """
    h = float(np.clip(hour, 0.0, 24.0))
    lat_rad = math.radians(LAYOUT["latitude_deg"])
    decl_rad = math.radians(23.44 * math.sin(2.0 * math.pi * (day_of_year - 81) / 365.0))
    hour_angle = math.radians(15.0 * (h - 12.0))

    sin_alt = (
        math.sin(lat_rad) * math.sin(decl_rad)
        + math.cos(lat_rad) * math.cos(decl_rad) * math.cos(hour_angle)
    )
    alt_rad = math.asin(float(np.clip(sin_alt, -1.0, 1.0)))
    alt_deg = math.degrees(alt_rad)

    cos_az = (
        (math.sin(decl_rad) - math.sin(lat_rad) * math.sin(alt_rad))
        / max(1e-5, math.cos(lat_rad) * math.cos(alt_rad))
    )
    az_deg = math.degrees(math.acos(float(np.clip(cos_az, -1.0, 1.0))))
    if h > 12.0:
        az_deg = 360.0 - az_deg

    # Atmospheric warmth curve: cooler/brighter at noon, amber near sunrise/sunset
    day_factor = float(np.clip(math.sin(max(0.0, alt_rad)), 0.0, 1.0))
    sun_intensity = round(0.15 + 0.90 * (day_factor ** 0.65), 3) if alt_deg > 0.0 else 0.05
    sun_color = [
        round(1.0, 3),
        round(0.72 + 0.25 * day_factor, 3),
        round(0.45 + 0.45 * day_factor, 3),
    ]

    return {
        "hour": round(h, 2),
        "day_of_year": day_of_year,
        "altitude_deg": round(alt_deg, 2),
        "azimuth_deg": round(az_deg, 2),
        "godot_pitch_deg": round(-max(4.0, alt_deg), 2),
        "godot_yaw_deg": round(180.0 - az_deg, 2),
        "sun_intensity": sun_intensity,
        "sun_color_rgb": sun_color,
        "is_daylight": alt_deg > 0.0,
    }
