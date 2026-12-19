class_name TourManager
extends Node

## Core application state machine matching Unity's TajGuide.cs:
## Manages ViewMode (WALK / ORBIT / TOUR), 9-stop narrated tour with cubic smoothstep
## camera transitions, audio playback, mute, reset, and raycast ground-snap exit.

signal state_changed

enum ViewMode { WALK, ORBIT, TOUR }
enum TourPhase { MOVING, TALKING, WAITING }

var mode: ViewMode = ViewMode.WALK
var muted: bool = false
var stop_index: int = 0
var stop_title: String = ""
var stop_line: String = ""
var tour_status_source: String = "Offline Catalog"

var stops: Array[Dictionary] = []
var _clips: Array[AudioStream] = []

var _phase: TourPhase = TourPhase.MOVING
var _phase_time: float = 0.0
var _move_from: Vector3 = Vector3.ZERO
var _move_to: Vector3 = Vector3.ZERO
var _look_from: Vector3 = Vector3.ZERO
var _look_to: Vector3 = Vector3.ZERO
var _tour_progress: float = 0.0
var _tour_yaw_offset: float = 0.0
var _tour_pitch_offset: float = 0.0
var _tour_snap_ready: bool = true
var _dragging_orbit: bool = false
var _dragging_look: bool = false
var _sun_hour: float = 10.5

@export var player_rig: PlayerRig
@export var world_manager: Node
@export var backend_client: BackendClient

var _audio: AudioStreamPlayer


func _ready() -> void:
	_audio = AudioStreamPlayer.new()
	_audio.name = "NarrationAudio"
	add_child(_audio)

	stops = GuideCatalog.get_default_stops()
	_preload_clips()

	if player_rig:
		player_rig.action_toggle_tour.connect(_on_toggle_tour)
		player_rig.action_next_stop.connect(skip_or_advance)
		player_rig.action_toggle_orbit.connect(_on_toggle_orbit)
		player_rig.action_toggle_mute.connect(toggle_mute)
		player_rig.travel_mode_changed.connect(_on_travel_mode_changed)
		player_rig.lock_cursor(true)

	if backend_client:
		backend_client.stops_loaded.connect(_on_backend_stops)
		backend_client.sun_updated.connect(_on_backend_sun)
		backend_client.fetch_stops()

	state_changed.emit()


func _preload_clips() -> void:
	_clips.clear()
	for s in stops:
		_clips.append(GuideCatalog.load_audio_clip(s["audio_file"]))


func _on_backend_stops(remote_stops: Array[Dictionary], _meta: Dictionary) -> void:
	if remote_stops.size() == stops.size():
		stops = remote_stops
		tour_status_source = "Python FastAPI"
		state_changed.emit()


func _on_backend_sun(sun_data: Dictionary) -> void:
	if world_manager and world_manager.has_method("apply_solar_data"):
		world_manager.apply_solar_data(sun_data)


func _on_travel_mode_changed(_flying: bool) -> void:
	state_changed.emit()


var _orbit := OrbitController.new()


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("mute_audio"):
		toggle_mute()
	elif event.is_action_pressed("toggle_orbit"):
		_on_toggle_orbit()
	elif event.is_action_pressed("toggle_tour"):
		_on_toggle_tour()
	elif event.is_action_pressed("next_stop") and mode == ViewMode.TOUR:
		skip_or_advance()
	elif event.is_action_pressed("reset_player"):
		reset_experience()
	elif event is InputEventKey and event.pressed and not event.echo:
		if event.keycode == KEY_F and mode == ViewMode.WALK and player_rig:
			player_rig.toggle_free_fly()
		elif event.keycode == KEY_ESCAPE:
			if player_rig:
				player_rig.lock_cursor(false)
		elif event.keycode == KEY_BRACKETLEFT:
			_sun_hour = clampf(_sun_hour - 1.0, 6.0, 18.0)
			if backend_client:
				backend_client.fetch_sun(_sun_hour)
		elif event.keycode == KEY_BRACKETRIGHT:
			_sun_hour = clampf(_sun_hour + 1.0, 6.0, 18.0)
			if backend_client:
				backend_client.fetch_sun(_sun_hour)

	if event is InputEventMouseButton:
		var mb := event as InputEventMouseButton
		if mode == ViewMode.WALK:
			if mb.button_index == MOUSE_BUTTON_LEFT and mb.pressed:
				if player_rig and not player_rig.is_cursor_locked():
					player_rig.lock_cursor(true)
			elif mb.button_index == MOUSE_BUTTON_RIGHT:
				_dragging_look = mb.pressed
		elif mode == ViewMode.TOUR:
			if mb.button_index == MOUSE_BUTTON_LEFT or mb.button_index == MOUSE_BUTTON_RIGHT:
				_dragging_look = mb.pressed
		elif mode == ViewMode.ORBIT:
			if mb.button_index == MOUSE_BUTTON_LEFT or mb.button_index == MOUSE_BUTTON_RIGHT:
				_dragging_orbit = mb.pressed
			elif mb.pressed and mb.button_index == MOUSE_BUTTON_WHEEL_UP:
				_orbit.adjust_zoom(1.0)
			elif mb.pressed and mb.button_index == MOUSE_BUTTON_WHEEL_DOWN:
				_orbit.adjust_zoom(-1.0)

	if event is InputEventMouseMotion:
		var mm := event as InputEventMouseMotion
		if mode == ViewMode.WALK and player_rig:
			player_rig.handle_mouse_motion(mm.relative, _dragging_look)
		elif mode == ViewMode.ORBIT and _dragging_orbit:
			_orbit.handle_drag(mm.relative)
		elif mode == ViewMode.TOUR and player_rig:
			if player_rig.is_cursor_locked() or _dragging_look:
				_tour_yaw_offset -= mm.relative.x * PlayerRig.LOOK_SENSITIVITY
				_tour_pitch_offset = clampf(_tour_pitch_offset - mm.relative.y * PlayerRig.LOOK_SENSITIVITY, deg_to_rad(-80.0), deg_to_rad(80.0))
				_apply_tour_pose(_tour_progress)


func _physics_process(delta: float) -> void:
	if player_rig == null:
		return
	match mode:
		ViewMode.WALK:
			player_rig.step_walk(delta)
		ViewMode.ORBIT:
			player_rig.poll_vr_global_buttons()
			_orbit.step(delta, player_rig)
		ViewMode.TOUR:
			player_rig.poll_vr_global_buttons()
			_step_tour(delta)


func toggle_mute() -> void:
	muted = not muted
	_audio.volume_db = -80.0 if muted else 0.0
	state_changed.emit()


func _on_toggle_orbit() -> void:
	if mode == ViewMode.ORBIT:
		exit_orbit()
	elif mode == ViewMode.WALK:
		enter_orbit()


func _on_toggle_tour() -> void:
	if mode == ViewMode.TOUR:
		stop_tour(true)
	else:
		start_tour()


func enter_orbit() -> void:
	if player_rig == null:
		return
	mode = ViewMode.ORBIT
	_dragging_orbit = false
	_dragging_look = false
	player_rig.lock_cursor(false)
	_orbit.enter_orbit(player_rig)
	_send_telemetry("Orbit", null)
	state_changed.emit()


func exit_orbit() -> void:
	if player_rig == null:
		return
	mode = ViewMode.WALK
	_dragging_orbit = false
	_dragging_look = false
	_orbit.exit_orbit(player_rig)
	player_rig.lock_cursor(true)
	_send_telemetry("Walk", null)
	state_changed.emit()


func start_tour() -> void:
	if player_rig == null or stops.is_empty():
		return
	mode = ViewMode.TOUR
	_dragging_orbit = false
	_dragging_look = false
	_tour_yaw_offset = 0.0
	_tour_pitch_offset = 0.0
	_tour_snap_ready = true
	player_rig.lock_cursor(true)
	stop_index = 0
	_begin_move(0)
	_send_telemetry("Tour", 1)


func _begin_move(index: int) -> void:
	stop_index = index
	_phase = TourPhase.MOVING
	_phase_time = 0.0
	_tour_progress = 0.0
	_tour_yaw_offset = 0.0
	_tour_pitch_offset = 0.0
	stop_title = stops[index]["title"]
	stop_line = ""

	var eye_now := player_rig.get_eye_world_position()
	var fwd_now := player_rig.get_eye_forward()
	_move_from = eye_now
	_look_from = eye_now + fwd_now * 10.0
	_move_to = stops[index]["eye"]
	_look_to = stops[index]["look"]
	_apply_tour_pose(0.0)
	state_changed.emit()


func _apply_tour_pose(t: float) -> void:
	var e := t * t * (3.0 - 2.0 * t)
	var pos := _move_from.lerp(_move_to, e)
	var look := _look_from.lerp(_look_to, e)
	player_rig.set_camera_world_pose(pos, look, _tour_yaw_offset, _tour_pitch_offset)


func _step_tour_look(delta: float) -> void:
	if player_rig == null:
		return
	var turn_in := player_rig.read_keyboard_turn_input(true)
	if absf(turn_in.x) > 0.0 or absf(turn_in.y) > 0.0:
		_tour_yaw_offset += turn_in.x * PlayerRig.KEY_TURN_SPEED * delta
		_tour_pitch_offset = clampf(_tour_pitch_offset + turn_in.y * PlayerRig.KEY_TURN_SPEED * 0.75 * delta, deg_to_rad(-80.0), deg_to_rad(80.0))
	if player_rig.vr_active and player_rig.right_controller:
		var turn_vec: Vector2 = player_rig.right_controller.get_vector2(&"turn")
		if absf(turn_vec.x) > 0.65 and _tour_snap_ready:
			_tour_yaw_offset -= signf(turn_vec.x) * deg_to_rad(PlayerRig.SNAP_TURN_DEG)
			_tour_snap_ready = false
		elif absf(turn_vec.x) < 0.25:
			_tour_snap_ready = true


func _step_tour(delta: float) -> void:
	_step_tour_look(delta)
	_phase_time += delta
	match _phase:
		TourPhase.MOVING:
			var t := clampf(_phase_time / GuideCatalog.MOVE_DURATION, 0.0, 1.0)
			_tour_progress = t
			_apply_tour_pose(t)
			if t >= 1.0:
				_phase = TourPhase.TALKING
				_phase_time = 0.0
				_tour_progress = 1.0
				stop_line = stops[stop_index]["line"]
				_play_stop(stop_index)
				player_rig.trigger_haptic(0.28, 0.06)
				_send_telemetry("Tour", stop_index + 1)
				state_changed.emit()
		TourPhase.TALKING:
			_tour_progress = 1.0
			_apply_tour_pose(1.0)
			if not _audio.playing:
				_phase = TourPhase.WAITING
				_phase_time = 0.0
		TourPhase.WAITING:
			_tour_progress = 1.0
			_apply_tour_pose(1.0)
			if _phase_time >= GuideCatalog.WAIT_AFTER_CLIP:
				if stop_index + 1 < stops.size():
					_begin_move(stop_index + 1)
				else:
					stop_tour(false)


func skip_or_advance() -> void:
	if mode != ViewMode.TOUR:
		return
	_audio.stop()
	if _phase == TourPhase.MOVING:
		_apply_tour_pose(1.0)
	if stop_index + 1 < stops.size():
		_begin_move(stop_index + 1)
	else:
		stop_tour(false)


func _play_stop(index: int) -> void:
	_audio.stop()
	if index < _clips.size() and _clips[index] != null:
		_audio.stream = _clips[index]
		_audio.volume_db = -80.0 if muted else 0.0
		_audio.play()


func stop_tour(leave_at_stop: bool) -> void:
	_audio.stop()
	mode = ViewMode.WALK
	_dragging_look = false
	if player_rig == null:
		return
	player_rig.set_free_fly(false)
	if leave_at_stop:
		var feet := player_rig.global_position - Vector3(0.0, PlayerRig.EYE_HEIGHT, 0.0)
		var space := player_rig.get_world_3d().direct_space_state
		var q := PhysicsRayQueryParameters3D.create(
			feet + Vector3(0.0, 80.0, 0.0),
			feet + Vector3(0.0, -320.0, 0.0)
		)
		q.exclude = [player_rig.get_rid()]
		var hit := space.intersect_ray(q)
		if not hit.is_empty():
			feet.y = hit["position"].y + 0.05
		player_rig.global_position = feet
		player_rig.velocity = Vector3.ZERO
		player_rig.yaw = player_rig.rotation.y
		player_rig.pitch = clampf(player_rig.rotation.x, deg_to_rad(-80.0), deg_to_rad(80.0))
		player_rig.apply_walk_pose()
	else:
		player_rig.reset_to_spawn()
		stop_title = ""
		stop_line = ""
	player_rig.lock_cursor(true)
	_send_telemetry("Walk", null)
	state_changed.emit()


func reset_experience() -> void:
	_audio.stop()
	mode = ViewMode.WALK
	stop_title = ""
	stop_line = ""
	if player_rig:
		player_rig.reset_to_spawn()
		player_rig.lock_cursor(true)
	_send_telemetry("Walk", null)
	state_changed.emit()


func _send_telemetry(mode_name: String, sid: Variant) -> void:
	if backend_client and player_rig:
		backend_client.post_telemetry(mode_name, sid, player_rig.vr_active, player_rig.global_position)
