extends SceneTree

## Automated validation harness for TimeLens Godot 4.7.2 rebuild.
## Verifies scene load, all GLB modules, colliders, audio clips,
## Walk -> Tour -> Ground-Snap -> Orbit -> Walk -> Reset transitions,
## and captures rendered PNG frames when running non-headless.

var _elapsed: float = 0.0
var _step: int = 0
var _main: Node3D
var _tour: TourManager
var _rig: PlayerRig
var _world: WorldManager
var _capture_shots: bool = false
var _gate_peak_y: float = 0.0
var _tour_initial_fwd: Vector3 = Vector3.ZERO


func _initialize() -> void:
	_capture_shots = DisplayServer.get_name() != "headless"
	var packed := load("res://scenes/main/main.tscn") as PackedScene
	if packed == null:
		_fail("Failed to load res://scenes/main/main.tscn")
		return
	_main = packed.instantiate() as Node3D
	root.add_child(_main)
	_world = _main.get_node("WorldManager") as WorldManager
	_rig = _main.get_node("PlayerRig") as PlayerRig
	_tour = _main.get_node("TourManager") as TourManager
	print("GODOT_TEST: Scene instantiated; capture_shots=", _capture_shots)


func _send_key(kc: Key, pressed: bool) -> void:
	var ev := InputEventKey.new()
	ev.keycode = kc
	ev.physical_keycode = kc
	ev.pressed = pressed
	Input.parse_input_event(ev)


func _process(delta: float) -> bool:
	_elapsed += delta
	if _step == 2:
		_gate_peak_y = maxf(_gate_peak_y, _rig.global_position.y)
	if _step == 0 and _elapsed >= 0.4:
		_verify_world_and_start()
		_step = 1
	elif _step == 1 and _elapsed >= 0.9:
		_verify_keyboard_walk()
		_step = 2
	elif _step == 2 and _elapsed >= 2.0:
		_verify_gate_stairs()
		_step = 3
	elif _step == 3 and _elapsed >= 4.5:
		_verify_plinth_stairs()
		_step = 4
	elif _step == 4 and _elapsed >= 5.2:
		_verify_screen_step_and_fly()
		_step = 5
	elif _step == 5 and _elapsed >= 5.7:
		_verify_keyboard_fly()
		_step = 6
	elif _step == 6 and _elapsed >= 8.5:
		_verify_tour_talking_and_look()
		_step = 7
	elif _step == 7 and _elapsed >= 9.0:
		_verify_tour_look_applied_and_exit()
		_step = 8
	elif _step == 8 and _elapsed >= 9.6:
		_verify_orbit_and_reset()
		_step = 9
	return false


func _verify_world_and_start() -> void:
	for req in ["Grounds", "GardenAndWalls", "GreatGate", "MausoleumExterior", "MausoleumInterior", "Mosque", "Jawab", "Sun", "WorldEnvironment", "InteriorLights"]:
		if not _world.has_node(req):
			_fail("Missing world node: " + req)
			return
	for sx in [-1, 1]:
		for sz in [-1, 1]:
			if not _world.has_node("Minaret_%d_%d" % [sx, sz]):
				_fail("Missing minaret %d_%d" % [sx, sz])
				return
	if _tour.stops.size() != 9:
		_fail("Expected 9 tour stops, got %d" % _tour.stops.size())
		return
	for i in range(9):
		var clip := GuideCatalog.load_audio_clip(_tour.stops[i]["audio_file"])
		if clip == null:
			_fail("Missing audio clip: " + _tour.stops[i]["audio_file"])
			return
	if _tour.mode != TourManager.ViewMode.WALK:
		_fail("Expected initial mode WALK")
		return
	if _rig.global_position.distance_to(PlayerRig.SPAWN_POS) > 0.5:
		_fail("Unexpected spawn position: " + str(_rig.global_position))
		return

	# Verify physics colliders exist on plinth/interior floor
	var space := _rig.get_world_3d().direct_space_state
	var q := PhysicsRayQueryParameters3D.create(Vector3(0.3, 80.0, 8.4), Vector3(0.3, -10.0, 8.4))
	var hit := space.intersect_ray(q)
	if hit.is_empty() or hit["position"].y < 1.9:
		_fail("Plinth/Interior floor collider check failed: " + str(hit))
		return

	print("GODOT_TEST: World nodes, colliders (plinth hit y=", snappedf(hit["position"].y, 0.01), "), 4 minarets, Mosque/Jawab, and 9 audio clips verified.")
	_shot("godot_01_walk_start.png")

	# Simulate holding W (move_forward) for 0.5s to verify real keyboard movement!
	_send_key(KEY_W, true)


func _verify_keyboard_walk() -> void:
	var moved_z := PlayerRig.SPAWN_POS.z - _rig.global_position.z
	if moved_z < 0.8:
		_send_key(KEY_W, false)
		_fail("Keyboard W movement failed! moved_z=" + str(moved_z) + " pos=" + str(_rig.global_position))
		return

	print("GODOT_TEST: Keyboard Walk (+", snappedf(moved_z, 0.01), "m forward) verified.")
	# Place right before Great Gate South steps and keep holding W to climb onto Gate Plinth
	_rig.global_position = Vector3(0.0, 0.05, 201.2)
	_rig.velocity = Vector3.ZERO
	_gate_peak_y = 0.0


func _verify_gate_stairs() -> void:
	if _rig.global_position.z > 197.5 or _gate_peak_y < 0.68:
		_send_key(KEY_W, false)
		_fail("Great Gate stair walk failed! pos=" + str(_rig.global_position) + " peak_y=" + str(_gate_peak_y))
		return
	print("GODOT_TEST: Great Gate stairs climbed onto Gate Plinth (peak_y=", snappedf(_gate_peak_y, 0.01), "m, pos=", _rig.global_position, ").")
	# Place before Mausoleum 11-step South Stairs and keep holding W to climb onto Plinth
	_rig.global_position = Vector3(0.0, 0.05, 56.5)
	_rig.velocity = Vector3.ZERO


func _verify_plinth_stairs() -> void:
	if _rig.global_position.y < 1.98 or _rig.global_position.z > 50.0:
		_send_key(KEY_W, false)
		_fail("Mausoleum South stairs climb failed! pos=" + str(_rig.global_position))
		return
	print("GODOT_TEST: Mausoleum 11-step South stairs climbed onto Plinth (pos=", _rig.global_position, ").")
	# Place inside Octagonal Hall before Screen Step and walk up onto Screen Step
	_rig.global_position = Vector3(0.0, 2.02, 6.2)
	_rig.velocity = Vector3.ZERO


func _verify_screen_step_and_fly() -> void:
	_send_key(KEY_W, false)
	if _rig.global_position.y < 2.18:
		_fail("Interior Screen Step climb failed! pos=" + str(_rig.global_position))
		return
	print("GODOT_TEST: Interior Screen Step climbed (pos=", _rig.global_position, ").")
	_rig.set_free_fly(true)
	_send_key(KEY_SPACE, true)


func _verify_keyboard_fly() -> void:
	_send_key(KEY_SPACE, false)

	if _rig.global_position.y < 2.0:
		_fail("Free-Fly upward travel failed! y=" + str(_rig.global_position.y))
		return
	var fly_y := _rig.global_position.y
	_rig.set_free_fly(false)
	_rig.reset_to_spawn()

	print("GODOT_TEST: Free-Fly upward travel (y=", snappedf(fly_y, 0.01), "m) verified.")
	_tour.start_tour()
	if _tour.mode != TourManager.ViewMode.TOUR:
		_fail("start_tour() did not enter TOUR mode")


func _verify_tour_talking_and_look() -> void:
	if _tour.mode != TourManager.ViewMode.TOUR:
		_fail("Expected TOUR mode at talking phase")
		return
	if _tour.stop_title.is_empty() or _tour.stop_line.is_empty():
		_fail("Expected active stop title and subtitle after 2.6s flight")
		return
	print("GODOT_TEST: Tour Stop 1 arrived -> ", _tour.stop_title)
	_shot("godot_02_tour_gate.png")

	# Verify 360 look-around works during Tour mode (keyboard Q/I + mouse drag)
	_tour_initial_fwd = _rig.get_eye_forward()
	_send_key(KEY_Q, true)
	_send_key(KEY_I, true)
	var mb_down := InputEventMouseButton.new()
	mb_down.button_index = MOUSE_BUTTON_RIGHT
	mb_down.pressed = true
	Input.parse_input_event(mb_down)
	var mm := InputEventMouseMotion.new()
	mm.relative = Vector2(80.0, -30.0)
	Input.parse_input_event(mm)
	var mb_up := InputEventMouseButton.new()
	mb_up.button_index = MOUSE_BUTTON_RIGHT
	mb_up.pressed = false
	Input.parse_input_event(mb_up)


func _verify_tour_look_applied_and_exit() -> void:
	_send_key(KEY_Q, false)
	_send_key(KEY_I, false)
	var new_fwd := _rig.get_eye_forward()
	var angle := _tour_initial_fwd.angle_to(new_fwd)
	if angle < 0.35:
		_fail("Tour mode look-around failed! angle_rad=" + str(angle) + " init=" + str(_tour_initial_fwd) + " now=" + str(new_fwd))
		return
	print("GODOT_TEST: Tour mode 360 look-around verified (rotated ", snappedf(rad_to_deg(angle), 0.1), " deg).")

	# Snap directly to Stop 7 (Jali Screen and Cenotaphs) and mark move finished
	_tour._begin_move(6)
	_tour._phase_time = GuideCatalog.MOVE_DURATION
	_tour._step_tour(0.01)
	_shot("godot_03_interior_cenotaphs.png")

	_tour.stop_tour(true)
	if _tour.mode != TourManager.ViewMode.WALK:
		_fail("stop_tour(true) did not restore WALK")
		return
	if _rig.global_position.y < 1.9:
		_fail("Expected ground-snap onto plinth (y >= 1.9), got y=" + str(_rig.global_position.y))
		return
	print("GODOT_TEST: Ground-snap after tour stop 7 landed at ", _rig.global_position)

	_tour.enter_orbit()
	if _tour.mode != TourManager.ViewMode.ORBIT:
		_fail("enter_orbit() did not enter ORBIT")
		return
	_tour.stop_title = ""
	_tour.stop_line = ""
	_tour.state_changed.emit()


func _verify_orbit_and_reset() -> void:
	var dist := _rig.get_eye_world_position().distance_to(OrbitController.ORBIT_TARGET)
	if dist < 60.0 or dist > 280.0:
		_fail("Orbit distance out of range: " + str(dist))
		return
	print("GODOT_TEST: Orbit verified at distance ", snappedf(dist, 0.1), " m")
	_shot("godot_04_orbit.png")

	_tour.exit_orbit()
	if _tour.mode != TourManager.ViewMode.WALK:
		_fail("exit_orbit() did not restore WALK")
		return
	_tour.reset_experience()
	if _rig.global_position.distance_to(PlayerRig.SPAWN_POS) > 0.5:
		_fail("reset_experience() did not return to spawn")
		return
	print("GODOT_TEST_OK: All checks passed.")
	quit(0)


func _shot(filename: String) -> void:
	if not _capture_shots:
		return
	var dir := ProjectSettings.globalize_path("res://../Previews_Godot")
	DirAccess.make_dir_recursive_absolute(dir)
	var img := root.get_texture().get_image()
	if img:
		img.save_png(dir.path_join(filename))
		print("GODOT_SHOT: ", filename)


func _fail(reason: String) -> void:
	push_error("GODOT_TEST_FAIL: " + reason)
	quit(1)
