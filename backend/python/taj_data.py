"""
Canonical tour stop catalog and Taj Mahal architectural constants.
Converted from Unity's GuideContent.cs and TajLayout.cs with exact
Unity (x, y, z) -> Godot (x, y, -z) coordinate mapping.
"""
from __future__ import annotations

import math
from typing import Any

MOVE_DURATION_S = 2.6
WAIT_AFTER_CLIP_S = 1.1

LAYOUT: dict[str, Any] = {
    "monument": "Taj Mahal",
    "location": "Agra, Uttar Pradesh, India",
    "latitude_deg": 27.1751,
    "longitude_deg": 78.0421,
    "construction_years": "1632–1653",
    "plinth_half_m": 50.0,
    "plinth_top_m": 2.0,
    "facade_half_m": 28.0,
    "facade_width_m": 32.0,
    "wall_height_m": 32.0,
    "chamfer_width_m": 16.97,
    "hall_radius_m": 14.5,
    "hall_apothem_m": 14.5 * math.cos(math.pi / 8.0),
    "hall_height_m": 22.0,
    "gallery_height_m": 7.0,
    "roof_y_m": 34.5,
    "dome_height_m": 26.3,
    "finial_top_y_m": 77.2,
    "gate_z_unity_m": -190.0,
    "player_spawn_godot": [0.0, 0.05, 226.0],
    "orbit_target_godot": [0.0, 26.0, 0.0],
}

TOUR_STOPS: list[dict[str, Any]] = [
    {
        "id": 1,
        "title": "1. Arrival at the Great Gate",
        "line": "Welcome to the Taj Mahal. You are standing south of the great gateway. The complex was built between 1632 and 1653, on the orders of the Mughal emperor Shah Jahan, as a tomb for his wife, Mumtaz Mahal.",
        "audio_file": "guide_01.wav",
        "audio_duration_s": 28.19,
        "eye_unity": [0.0, 3.4, -216.0],
        "look_unity": [0.0, 15.0, -190.0],
    },
    {
        "id": 2,
        "title": "2. The Gate and the Garden",
        "line": "You are passing through the Great Gate, the Darwaza-i-Rauza. Its red sandstone is dressed with white marble. The gate is tall and deeply shadowed on purpose: the mausoleum appears suddenly, framed in the archway, as a reward for stepping through.",
        "audio_file": "guide_02.wav",
        "audio_duration_s": 26.38,
        "eye_unity": [0.0, 3.3, -183.0],
        "look_unity": [0.0, 9.0, -120.0],
    },
    {
        "id": 3,
        "title": "3. The Charbagh",
        "line": "This is a charbagh, a four-part garden, the Mughal image of paradise on earth. Two paths cross in the middle; each quarter is a raised lawn. The long channel mirrors the mausoleum, and cypress, a symbol of eternity, lines the axis.",
        "audio_file": "guide_03.wav",
        "audio_duration_s": 32.22,
        "eye_unity": [0.0, 3.5, -138.0],
        "look_unity": [0.0, 12.0, -50.0],
    },
    {
        "id": 4,
        "title": "4. The Plinth and the Minarets",
        "line": "Ahead, the mausoleum stands on a white marble plinth above the river terrace. Four minarets frame the tomb. They lean very slightly outward — commonly said to be a safeguard, so that if one fell it would fall away from the dome.",
        "audio_file": "guide_04.wav",
        "audio_duration_s": 30.44,
        "eye_unity": [0.0, 3.9, -72.0],
        "look_unity": [0.0, 24.0, -10.0],
    },
    {
        "id": 5,
        "title": "5. The Marble Facade",
        "line": "The walls are faced in white marble inlaid with semi-precious stones — jasper, jade, lapis lazuli, coral, carnelian — cut into flowers and arabesques: pietra dura. At the corners the marble is chamfered, so the building reads as an octagon.",
        "audio_file": "guide_05.wav",
        "audio_duration_s": 33.52,
        "eye_unity": [0.0, 3.8, -46.0],
        "look_unity": [0.0, 18.0, -26.0],
    },
    {
        "id": 6,
        "title": "6. The Octagonal Hall",
        "line": "Step through the great south arch. A short passage opens into an octagonal hall. Daylight enters through the tall arches on every side, filtering a soft white glow across the marble. The space gathers inward toward the dome above.",
        "audio_file": "guide_06.wav",
        "audio_duration_s": 24.24,
        "eye_unity": [0.0, 4.0, -12.5],
        "look_unity": [0.0, 9.0, 0.0],
    },
    {
        "id": 7,
        "title": "7. The Jali Screen and Cenotaphs",
        "line": "A marble screen, carved through with a fine lattice, surrounds two cenotaphs. The one at the centre is Mumtaz Mahal's; the slightly larger one beside it was added later for Shah Jahan. These are memorial cenotaphs; the graves lie in a crypt below.",
        "audio_file": "guide_07.wav",
        "audio_duration_s": 31.86,
        "eye_unity": [0.3, 3.9, -8.4],
        "look_unity": [-0.6, 3.2, 0.2],
    },
    {
        "id": 8,
        "title": "8. The Double Dome",
        "line": "Above the hall rises the great dome. It is a double dome: a tall outer shell for height, a lower inner vault for proportion. The whole is crowned by a gilded finial, said to combine a crescent with the kalash, a pot finial of Indian tradition.",
        "audio_file": "guide_08.wav",
        "audio_duration_s": 27.72,
        "eye_unity": [0.0, 4.1, -6.4],
        "look_unity": [0.0, 36.0, 0.0],
    },
    {
        "id": 9,
        "title": "9. The Riverfront",
        "line": "Beyond the mausoleum, the ground drops away to the river Yamuna. The northern face of the Taj was designed to be seen from the water. Garden, gate and tomb sit on a single axis: earth below, water around, marble reaching into the sky.",
        "audio_file": "guide_09.wav",
        "audio_duration_s": 29.20,
        "eye_unity": [0.0, 3.9, 28.0],
        "look_unity": [0.0, 8.0, 78.0],
    },
]


def unity_to_godot(vec: list[float]) -> list[float]:
    return [float(vec[0]), float(vec[1]), -float(vec[2])]
