# Asset Migration Guide — Unity Procedural World to Blender 5.3 + glTF/GLB

## 1. Migration Strategy
Because the original Unity project (`TimeLens`) generated all geometry and textures procedurally at runtime in C# (`MeshKit.cs`, `ProcTex.cs`, `TajMausoleum.cs`, `TajInterior.cs`, `TajComplex.cs`, `TajParts.cs`) and contained binary `.wav` audio files only, our asset migration strategy is:

| Asset Category | Original Source | Migration Decision | Target Artifact |
|---|---|---|---|
| Voice Narration (`guide_01..09.wav`) | `TimeLens/Assets/Resources/Guide/` | **Reuse directly** (copy verbatim) | `Godot_VR_Rebuilt/assets/audio/guide_01..09.wav` |
| Procedural Textures (9 maps) | `ProcTex.cs` | **Convert** to deterministic `.png` files via NumPy | `Godot_VR_Rebuilt/assets/textures/*.png` |
| PBR Materials (18 materials) | `Mats.cs` | **Recreate** as Blender Principled BSDF materials (exported in `.glb`) + Godot `water_pool.gdshader` | Embedded in `.glb` + `assets/materials/water_pool.gdshader` |
| Mausoleum Exterior | `TajMausoleum.cs` | **Recreate in Blender** with exact metres scale, UVs, & `.glb` export | `assets/models/taj_mausoleum_exterior.glb` |
| Minarets (×4) | `TajParts.Minaret` | **Recreate 1 modular asset in Blender**, instance 4× in Godot with `1.8°` outward tilt | `assets/models/taj_minaret.glb` |
| Mausoleum Interior | `TajInterior.cs` | **Recreate in Blender** (hall, chambers, gallery, inner dome, jali screen, cenotaphs, lamp) | `assets/models/taj_mausoleum_interior.glb` |
| Charbagh & Perimeter Walls | `TajComplex.cs` | **Recreate in Blender**, **fixing Bastion `(p.x, p.z)` origin bug** | `assets/models/taj_garden_walls.glb` |
| Great Gate (Darwaza-i-Rauza) | `TajComplex.BuildGate` | **Recreate in Blender**, **fixing Gate Turret `(p.x, p.z)` origin bug** | `assets/models/taj_gate.glb` |
| Mosque & Jawab (×2) | `TajComplex.BuildMosque` | **Recreate 1 modular asset in Blender**, instance 2× (West & East facing inward) | `assets/models/taj_mosque.glb` |
| Cypress & Fruit Trees | `TajComplex.Cypress/FruitTree` | **Recreate 2 modular tree `.glb` assets**, MultiMesh/node-instanced in Godot | `assets/models/taj_cypress.glb`, `taj_fruit_tree.glb` |
| Grounds & Yamuna Riverfront | `TajBootstrap` + `TajComplex.BuildRiverfront` | **Recreate in Blender** | `assets/models/taj_grounds.glb` |

## 2. Blender Modeling & Export Standards
- **Units & Scale**: `1 Blender Unit = 1.0 metre` (matching `TajLayout.cs`).
- **Coordinate Conversion**: Unity `(x, y, z)` → Blender `(x, z, y)` → glTF/Godot `+Y Up` `(x, y, -z)`.
- **Origin & Pivot Placement**:
  - Complex-level modules (`taj_grounds`, `taj_garden_walls`, `taj_gate`, `taj_mausoleum_exterior`, `taj_mausoleum_interior`) use world origin `(0, 0, 0)` aligned to the Taj Mahal center at ground level `y = 0`.
  - Instanced modules (`taj_minaret`, `taj_mosque`, `taj_cypress`, `taj_fruit_tree`) have their local origin at the center base (`y = 0`) of each assembly for clean Godot placement.
- **Mesh Topology & Normals**:
  - Analytical pointed-arch walls (`K = 0.45`) built cleanly with `bmesh` quads/tris (no destructive boolean artifacts).
  - Explicit face winding verification ensures outward normals on solids/outer domes and inward normals on `Inner Dome` and `BarrelVault` ceilings.
- **glTF Export Settings**:
  - Format: Binary glTF 2.0 (`.glb`), `export_yup=True`, `export_texcoords=True`, `export_normals=True`, `export_materials='EXPORT'`, `export_apply=True`.
- **Master `.blend` File**: `Godot_VR_Rebuilt/blender_assets/taj_mahal_master.blend` stores all organized collections (`Grounds`, `GardenWalls`, `GreatGate`, `Mosque`, `MausoleumExterior`, `Minaret`, `MausoleumInterior`, `Cypress`, `FruitTree`) for visual inspection and future edits.
