# TimeLens — Taj Mahal VR (Godot 4.7.2 + Blender 5.3.0 + OpenXR + Python)

**TimeLens** is an independent, standalone reconstruction of the original Unity VR/3D project (`TimeLens/`), rebuilt using:
- **Blender 5.3.0** (`blender_assets/taj_mahal_master.blend` + modular `.glb` exports)
- **Godot 4.7.2** (Real-time 3D engine, PBR + custom water shader, physics, audio, Desktop & VR HUD)
- **OpenXR** (`openxr_action_map.tres`, `XROrigin3D`, `XRCamera3D`, dual `XRController3D`, thumbstick locomotion, snap turning, arc teleportation, haptics)
- **Python 3.12 + FastAPI + NumPy** (`backend/python/server.py` for tour stop metadata, sightline geometry, Agra solar lighting presets, and session telemetry)

> **Original Unity Project Preserved:** `E:\taj mahal\TimeLens\` remains completely untouched.

---

## 1. Directory Structure

```text
Godot_VR_Rebuilt/
├── project.godot                 # Godot 4.7.2 configuration + OpenXR enabled
├── openxr_action_map.tres        # OpenXR action bindings (Oculus Touch & KHR Simple)
├── blender_assets/
│   ├── taj_mahal_master.blend    # Master Blender 5.3 scene with all collections
│   ├── generate_textures.py      # Deterministic NumPy procedural texture generator
│   ├── taj_layout.py             # Master Taj Mahal dimensions (metres)
│   └── build_taj_assets.py       # Blender bmesh builder & glTF/GLB exporter
├── assets/
│   ├── audio/                    # guide_01.wav .. guide_09.wav (22.05 kHz mono PCM)
│   ├── materials/                # water_pool.gdshader
│   ├── models/                   # 9 exported .glb modules (with -col collision nodes)
│   └── textures/                 # 9 baked PNG maps (Marble, Sandstone, Jali, Floor, etc.)
├── scenes/
│   ├── main/main.tscn            # Entry scene composing world, rig, tour, backend, HUD
│   ├── ui/desktop_hud.tscn       # 2D CanvasLayer HUD + subtitles + crosshair
│   └── vr/player_rig.tscn        # Unified CharacterBody3D + XROrigin3D + 3D VR SubViewport HUD
├── scripts/
│   ├── controllers/              # player_rig.gd, orbit_controller.gd
│   ├── interactions/             # vr_teleporter.gd (parabolic arc teleport)
│   ├── managers/                 # world_manager.gd, tour_manager.gd
│   ├── ui/                       # hud_controller.gd
│   └── utilities/                # guide_catalog.gd, backend_client.gd
├── backend/
│   ├── python/                   # server.py, taj_data.py, taj_analytics.py
│   └── requirements.txt
├── documentation/
│   └── ASSET_MIGRATION_GUIDE.md
└── tests/
    ├── test_backend_api.py       # Pytest suite for FastAPI & NumPy analytics
    └── verify_godot.gd           # Automated Godot SceneTree validation harness
```

---

## 2. Installation & Prerequisites

1. **Godot Engine**: `4.7.2-stable` (`E:\taj mahal\Godot_v4.7.2-stable_win64.exe`).
2. **Blender** *(only needed to regenerate `.blend`/`.glb`)*: `5.3.0` (`E:\taj mahal\blender.exe`).
3. **Python Backend Dependencies**:
   ```powershell
   pip install -r "E:\taj mahal\Godot_VR_Rebuilt\backend\requirements.txt"
   ```
4. **OpenXR Runtime** *(optional, for VR headset play)*:
   - Meta Quest Link / Oculus OpenXR, SteamVR OpenXR, or Windows Mixed Reality set as active system OpenXR runtime.
   - Without an HMD attached, Godot automatically falls back to **Desktop FPS mode**.

---

## 3. Execution Instructions

### Quick Launch (Recommended)
Double-click either launcher inside `Godot_VR_Rebuilt\`:
- **`Run_TimeLens.bat`** — Starts the Python FastAPI backend (`127.0.0.1:8765`), launches Godot 4.7.2 with OpenXR auto-detection (automatically falling back to Desktop mode if no headset is attached), and stops the backend when you close the app.
- **`Run_TimeLens_Desktop.bat`** — Same as above, forcing Desktop FPS mode (`-- --desktop`).

### Manual Launch
#### Step A (Optional): Start the Python Historical & Solar Backend
The Godot app works **offline** out of the box using `GuideCatalog`, or **online** with live Agra solar calculations and telemetry when the FastAPI server is running:
```powershell
cd "E:\taj mahal\Godot_VR_Rebuilt"
python -m uvicorn backend.python.server:app --host 127.0.0.1 --port 8765
```

### Step B: Run the Godot VR / Desktop Application
- **VR (Auto-detected if OpenXR runtime & HMD are active) or Desktop Fallback**:
  ```powershell
  & "E:\taj mahal\Godot_v4.7.2-stable_win64.exe" --path "E:\taj mahal\Godot_VR_Rebuilt"
  ```
- **Force Desktop Mode**:
  ```powershell
  & "E:\taj mahal\Godot_v4.7.2-stable_win64.exe" --path "E:\taj mahal\Godot_VR_Rebuilt" -- --desktop
  ```

### Step C (Optional): Regenerate Textures & Blender GLB Assets
```powershell
python "E:\taj mahal\Godot_VR_Rebuilt\blender_assets\generate_textures.py"
& "E:\taj mahal\blender.exe" --background --python "E:\taj mahal\Godot_VR_Rebuilt\blender_assets\build_taj_assets.py"
```

---

## 4. Controls & Demonstration Guide

### Desktop & Keyboard Travel Controls
| Input | Action |
|---|---|
| `W A S D` or `Arrow Keys` | Move forward / back / strafe anywhere (works in both Desktop & VR!) |
| `Q` / `E` | Turn camera left / right with keyboard |
| `I` / `K` | Look up / down with keyboard |
| `Mouse` | Look around (`Esc` unlocks cursor, Left-Click locks) |
| `Space` / `C` | Jump (Walk mode) or Fly Up / Fly Down (Free-Fly mode) |
| `F` | Toggle **Free-Fly Travel** mode (fly anywhere across the dome, minarets, & river) |
| `Left Shift` | Sprint / Fast Travel (`11 m/s` walk, `28 m/s` fly) |
| `Tab` | Toggle **Orbit View** (drag to orbit, scroll to zoom, `2.5 s` idle auto-rotate) |
| `T` | Start / Exit **9-Stop Guided Tour** (exiting mid-tour snaps safely to ground/plinth) |
| `N` | Skip / Advance to next tour stop |
| `M` | Mute / Unmute narration audio |
| `R` | Reset to south of the Great Gate `(0, 0.05, 226)` |
| `[` / `]` | Cycle Agra solar time of day (`06:00–18:00`, via Python backend) |

### OpenXR VR Controls
| Controller Input | Action |
|---|---|
| HMD 6-DoF | Full head tracking (remains free during Guided Tour for comfort) |
| Left Thumbstick | Head-relative smooth locomotion |
| Left Grip Click | Sprint (`7.0 m/s`) |
| Right Thumbstick X | `30°` comfort snap turn (or yaw/pitch in Orbit mode) |
| Right Trigger (Hold & Release) | Parabolic arc teleportation with haptic confirmation |
| Right `A` / Left `X` | Toggle Guided Tour / Toggle Orbit View |
| Right `B` / Left `Y` | Next Tour Stop / Mute Narration |

---

## 5. Python Backend Endpoints (`http://127.0.0.1:8765`)
- `GET /health` — Service status & stop count.
- `GET /api/stops` — All 9 stops with Godot coordinates, sightline distances, and tour ETA.
- `GET /api/stops/{id}` — Single stop metrics (`1..9`).
- `GET /api/architecture` — Master Taj Mahal dimensions.
- `GET /api/sun?hour=10.5&day_of_year=80` — NumPy Agra (`27.1751° N`) solar lighting vector & color.
- `POST /api/telemetry` & `GET /api/telemetry` — Records visited stops & active modes.

---

## 6. Verification & Test Results

| Check | Scope / Environment | Result |
|---|---|---|
| `python blender_assets/generate_textures.py` | 9 deterministic procedural `.png` textures (`512×512` / `1024×1024` / `256×256`) | **Passed** |
| `blender --background --python build_taj_assets.py` | Master `taj_mahal_master.blend` + 9 modular `.glb` exports | **Passed** |
| `pytest -v tests/test_backend_api.py` | 5 FastAPI route, Pydantic validation, NumPy solar & sightline tests | **5/5 Passed** |
| `Godot --headless --script res://tests/verify_godot.gd` | Scene load, 9 `.glb` modules, 4 minarets, Mosque/Jawab, 9 `.wav` clips, floor collider (`y=2.01`), Walk -> Tour -> Ground-Snap (`y=2.064`) -> Orbit (`70.0 m`) -> Reset | **Passed (Exit 0)** |
| `Godot --script res://tests/verify_godot.gd -- --desktop` | Live Vulkan Forward+ rendering on NVIDIA RTX 2050 (`Previews_Godot/godot_01..04.png`) | **Passed (Exit 0)** |
| OpenXR HMD Runtime Detection | No physical HMD connected on test host; verified graceful fallback to Desktop FPS mode | **Fallback Verified** *(physical HMD pending hardware)* |

## 7. Known Limitations & Future Improvements
- **Physical HMD Validation**: Because no physical OpenXR headset is connected on the test machine, OpenXR falls back to Desktop mode (OpenXR loader probing and fallback are verified; physical stereo HMD tracking and controller haptics require testing with a connected headset or OpenXR simulator).
- **Future Improvements**: Add ambient spatial fountain/river audio emitters, interactive VR laser-pointer UI buttons for stop selection, and interior `ReflectionProbe`s for marble floor reflections.
