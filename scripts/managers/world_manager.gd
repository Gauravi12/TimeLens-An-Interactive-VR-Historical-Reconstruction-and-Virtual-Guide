class_name WorldManager
extends Node3D

## Builds the Taj Mahal Godot world from Blender-exported GLB modules,
## configures instanced Minarets, Mosque/Jawab, Cypress & Fruit Trees,
## custom water shader, Jali alpha-scissor materials, interior lighting, and sky/fog.

const MODEL_ROOT := "res://assets/models/"

var _sun: DirectionalLight3D
var _water_mat: ShaderMaterial


func _ready() -> void:
	_prepare_water_material()
	_setup_environment()
	_instantiate_complex()
	_build_interior_lights()


func _prepare_water_material() -> void:
	var shader := load("res://assets/materials/water_pool.gdshader") as Shader
	if shader != null:
		_water_mat = ShaderMaterial.new()
		_water_mat.shader = shader
		var wtex := load("res://assets/textures/WaterNormal.png") as Texture2D
		if wtex != null:
			_water_mat.set_shader_parameter("normal_tex", wtex)


func _setup_environment() -> void:
	_sun = DirectionalLight3D.new()
	_sun.name = "Sun"
	_sun.light_color = Color(1.0, 0.96, 0.88)
	_sun.light_energy = 0.95
	_sun.shadow_enabled = true
	_sun.directional_shadow_max_distance = 250.0
	_sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS
	_sun.rotation_degrees = Vector3(-42.0, 20.0, 0.0)
	add_child(_sun)

	var sky_mat := ProceduralSkyMaterial.new()
	sky_mat.sky_top_color = Color(0.24, 0.43, 0.72)
	sky_mat.sky_horizon_color = Color(0.68, 0.76, 0.86)
	sky_mat.ground_bottom_color = Color(0.32, 0.28, 0.23)
	sky_mat.ground_horizon_color = Color(0.55, 0.50, 0.42)
	sky_mat.sun_angle_max = 12.0

	var sky := Sky.new()
	sky.sky_material = sky_mat

	var env := Environment.new()
	env.background_mode = Environment.BG_SKY
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.ambient_light_sky_contribution = 0.55
	env.fog_enabled = true
	env.fog_mode = Environment.FOG_MODE_EXPONENTIAL
	env.fog_density = 0.0011
	env.fog_light_color = Color(0.74, 0.81, 0.90)
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC

	var we := WorldEnvironment.new()
	we.name = "WorldEnvironment"
	we.environment = env
	add_child(we)


func apply_solar_data(sun_data: Dictionary) -> void:
	if _sun == null:
		return
	var pitch_deg := float(sun_data.get("godot_pitch_deg", -42.0))
	var yaw_deg := float(sun_data.get("godot_yaw_deg", 20.0))
	_sun.rotation_degrees = Vector3(pitch_deg, yaw_deg, 0.0)
	_sun.light_energy = float(sun_data.get("sun_intensity", 0.95))
	var col: Array = sun_data.get("sun_color_rgb", [1.0, 0.96, 0.88])
	_sun.light_color = Color(float(col[0]), float(col[1]), float(col[2]))


func _spawn_glb(filename: String, node_name: String, pos := Vector3.ZERO, rot_deg := Vector3.ZERO, scale_v := Vector3.ONE) -> Node3D:
	var path := MODEL_ROOT + filename
	var scene := load(path) as PackedScene
	if scene == null:
		push_warning("Missing GLB: " + path)
		return null
	var inst := scene.instantiate() as Node3D
	inst.name = node_name
	inst.position = pos
	inst.rotation_degrees = rot_deg
	inst.scale = scale_v
	add_child(inst)
	_patch_materials(inst)
	return inst


func _patch_materials(node: Node) -> void:
	if node is MeshInstance3D:
		var mi := node as MeshInstance3D
		if mi.mesh:
			for s in range(mi.mesh.get_surface_count()):
				var mat := mi.get_active_material(s)
				if mat == null:
					continue
				var mname := mat.resource_name
				if mname == "Reflecting Pool" and _water_mat != null:
					mi.set_surface_override_material(s, _water_mat)
				elif mname == "Jali Screen" and mat is BaseMaterial3D:
					var bm := (mat as BaseMaterial3D).duplicate() as BaseMaterial3D
					bm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
					bm.alpha_scissor_threshold = 0.4
					bm.cull_mode = BaseMaterial3D.CULL_DISABLED
					mi.set_surface_override_material(s, bm)
				elif mname == "Lantern Brass" and mat is BaseMaterial3D:
					var bm := (mat as BaseMaterial3D).duplicate() as BaseMaterial3D
					bm.emission_enabled = true
					bm.emission = Color(1.0, 0.55, 0.18)
					bm.emission_energy_multiplier = 1.6
					mi.set_surface_override_material(s, bm)
				elif mname == "Warm Glow" and mat is BaseMaterial3D:
					var bm := (mat as BaseMaterial3D).duplicate() as BaseMaterial3D
					bm.emission_enabled = true
					bm.emission = Color(1.0, 0.78, 0.50)
					bm.emission_energy_multiplier = 1.4
					mi.set_surface_override_material(s, bm)
	for c in node.get_children():
		_patch_materials(c)


func _instantiate_complex() -> void:
	_spawn_glb("taj_grounds.glb", "Grounds")
	_spawn_glb("taj_garden_walls.glb", "GardenAndWalls")
	_spawn_glb("taj_gate.glb", "GreatGate")
	_spawn_glb("taj_mausoleum_exterior.glb", "MausoleumExterior")
	_spawn_glb("taj_mausoleum_interior.glb", "MausoleumInterior")

	# 4 Minarets with 1.8 deg outward tilt and Capsule collider
	for sx in [-1, 1]:
		for sz in [-1, 1]:
			var m := _spawn_glb(
				"taj_minaret.glb",
				"Minaret_%d_%d" % [sx, sz],
				Vector3(43.0 * sx, 2.0, -43.0 * sz),
				Vector3(-1.8 * sz, 0.0, -1.8 * sx)
			)
			if m:
				var sb := StaticBody3D.new()
				var cs := CollisionShape3D.new()
				var cap := CapsuleShape3D.new()
				cap.radius = 2.7
				cap.height = 36.0
				cs.shape = cap
				cs.position = Vector3(0.0, 18.0, 0.0)
				sb.add_child(cs)
				m.add_child(sb)

	# Mosque (West x=-86, facing East -90) and Jawab (East x=+86, facing West +90)
	_spawn_glb("taj_mosque.glb", "Mosque", Vector3(-86.0, 0.0, 22.0), Vector3(0.0, -90.0, 0.0))
	_spawn_glb("taj_mosque.glb", "Jawab", Vector3(86.0, 0.0, 22.0), Vector3(0.0, 90.0, 0.0))

	# 22 Cypress trees along central reflecting channel + 16 along cross path
	var lawn_y := 0.17
	for i in range(11):
		var z_g := 166.0 - i * 9.6
		_spawn_glb("taj_cypress.glb", "Cypress_ChW_%d" % i, Vector3(-11.8, lawn_y, z_g))
		_spawn_glb("taj_cypress.glb", "Cypress_ChE_%d" % i, Vector3(11.8, lawn_y, z_g))
	for i in range(9):
		if i == 4:
			continue
		var x := -46.0 + i * 11.5
		_spawn_glb("taj_cypress.glb", "Cypress_CrS_%d" % i, Vector3(x, lawn_y, 110.0))
		_spawn_glb("taj_cypress.glb", "Cypress_CrN_%d" % i, Vector3(x, lawn_y, 130.0))

	# 36 Fruit trees across the 4 charbagh quadrants
	var xs := [17.0, 30.0, 42.0]
	var zs_s := [-168.0, -154.0, -140.0]
	var zs_n := [-108.0, -94.0, -80.0]
	for s in range(4):
		var sx := -1.0 if (s & 1) == 0 else 1.0
		var sz := -1.0 if (s & 2) == 0 else 1.0
		for a in range(xs.size()):
			for b in range(3):
				var zu: float = zs_s[b] if sz < 0.0 else zs_n[b]
				var seed_val := s * 7 + a * 3 + b
				var sc := 0.85 + 0.35 * ((seed_val * 37) % 7) / 7.0
				_spawn_glb("taj_fruit_tree.glb", "FruitTree_%d_%d_%d" % [s, a, b], Vector3(sx * xs[a], lawn_y, -zu), Vector3.ZERO, Vector3(sc, sc, sc))


func _build_interior_lights() -> void:
	var lights_root := Node3D.new()
	lights_root.name = "InteriorLights"
	add_child(lights_root)

	var lamp := OmniLight3D.new()
	lamp.name = "LampLight"
	lamp.position = Vector3(0.0, 16.0, 0.0)
	lamp.light_color = Color(1.0, 0.79, 0.56)
	lamp.light_energy = 2.6
	lamp.omni_range = 34.0
	lights_root.add_child(lamp)

	var diag_dirs := [
		Vector3(1.0, 0.0, 1.0).normalized(),
		Vector3(1.0, 0.0, -1.0).normalized(),
		Vector3(-1.0, 0.0, -1.0).normalized(),
		Vector3(-1.0, 0.0, 1.0).normalized(),
	]
	for i in range(diag_dirs.size()):
		var d: Vector3 = diag_dirs[i]
		var fill := OmniLight3D.new()
		fill.name = "WarmFill_%d" % i
		fill.position = Vector3(d.x * 8.5, 7.5, d.z * 8.5)
		fill.light_color = Color(1.0, 0.90, 0.78)
		fill.light_energy = 1.0
		fill.omni_range = 16.0
		lights_root.add_child(fill)

	var spot := SpotLight3D.new()
	spot.name = "DaylightFromSouthIwan"
	spot.position = Vector3(0.0, 8.2, 12.2)
	spot.look_at_from_position(Vector3(0.0, 8.2, 12.2), Vector3(0.0, 6.8, 0.0), Vector3.UP)
	spot.light_color = Color(0.82, 0.90, 1.0)
	spot.light_energy = 2.0
	spot.spot_range = 36.0
	spot.spot_angle = 31.0
	lights_root.add_child(spot)
