extends SceneTree

var _step: int = 0
var _elapsed: float = 0.0
var _main: Node3D
var _tour: TourManager
var _rig: PlayerRig
var _world: WorldManager
var _out_dir := "e:/taj mahal/FINAL_PROJECT_REPORT/Project_Screenshots"


func _initialize() -> void:
	DirAccess.make_dir_recursive_absolute(_out_dir)
	var packed := load("res://scenes/main/main.tscn") as PackedScene
	_main = packed.instantiate() as Node3D
	root.add_child(_main)
	_world = _main.get_node("WorldManager") as WorldManager
	_rig = _main.get_node("PlayerRig") as PlayerRig
	_tour = _main.get_node("TourManager") as TourManager


func _process(delta: float) -> bool:
	_elapsed += delta
	if _step == 0 and _elapsed >= 0.4:
		_shot("godot_01_south_gate_walk.png")
		_tour.start_tour()
		_jump_stop(0)
		_step = 1
	elif _step >= 1 and _step <= 9:
		var idx := _step - 1
		var names := [
			"godot_01_stop1_gate.png",
			"godot_02_gate_arch_framing.png",
			"godot_03_charbagh_garden.png",
			"godot_04_plinth_minarets.png",
			"godot_05_marble_facade.png",
			"godot_06_octagonal_hall.png",
			"godot_07_jali_cenotaphs.png",
			"godot_08_double_dome_lamp.png",
			"godot_09_riverfront_yamuna.png",
		]
		if _elapsed >= 0.65 + idx * 0.25:
			_shot(names[idx])
			if _step < 9:
				_jump_stop(_step)
			else:
				_tour.stop_tour(false)
				_tour.enter_orbit()
			_step += 1
	elif _step == 10 and _elapsed >= 3.2:
		_shot("godot_10_orbit_aerial.png")
		_tour.exit_orbit()
		_rig.set_free_fly(true)
		_rig.set_camera_world_pose(Vector3(75.0, 52.0, 145.0), Vector3(0.0, 18.0, 0.0))
		_tour.stop_title = ""
		_tour.stop_line = ""
		_tour.state_changed.emit()
		_step = 11
	elif _step == 11 and _elapsed >= 3.5:
		_shot("godot_11_free_fly_mode.png")
		_world.apply_solar_data({
			"godot_pitch_deg": -6.48,
			"godot_yaw_deg": -86.2,
			"sun_intensity": 0.42,
			"sun_color_rgb": [1.0, 0.748, 0.501],
		})
		_rig.set_camera_world_pose(Vector3(46.0, 14.0, 96.0), Vector3(0.0, 26.0, 0.0))
		_step = 12
	elif _step == 12 and _elapsed >= 3.8:
		_shot("godot_12_sunset_lighting.png")
		print("REPORT_SHOTS_OK")
		quit(0)
	return false


func _jump_stop(idx: int) -> void:
	_tour._begin_move(idx)
	_tour._phase_time = GuideCatalog.MOVE_DURATION
	_tour._step_tour(0.01)


func _shot(fname: String) -> void:
	var img := root.get_texture().get_image()
	if img:
		img.save_png(_out_dir.path_join(fname))
		print("SAVED_SHOT:", fname)
