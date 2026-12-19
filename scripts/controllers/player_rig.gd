class_name PlayerRig
extends CharacterBody3D

## Unified OpenXR VR + Desktop FPS & Free-Travel controller.
## Keyboard travel (WASD / Arrow keys / Q-E turn / Space jump or fly up / C down / F fly toggle)
## works at all times in both Desktop mode and OpenXR VR mode.

signal action_toggle_tour
signal action_next_stop
signal action_toggle_orbit
signal action_toggle_mute
signal travel_mode_changed(flying: bool)

const EYE_HEIGHT := 1.62
const WALK_SPEED := 4.5
const RUN_SPEED := 11.0
const FLY_SPEED := 12.0
const FLY_FAST_SPEED := 28.0
const GRAVITY := 20.0
const JUMP_SPEED := 6.5
const MAX_STEP_HEIGHT := 0.30
const CAPSULE_RADIUS := 0.35
const LOOK_SENSITIVITY := 0.0042
const KEY_TURN_SPEED := 1.8
const SNAP_TURN_DEG := 30.0
const SPAWN_POS := Vector3(0.0, 0.05, 226.0)

var vr_active: bool = false
var free_fly: bool = false
var yaw: float = 0.0
var pitch: float = deg_to_rad(-2.0)

@onready var collision_shape: CollisionShape3D = $CollisionShape3D
@onready var desktop_camera: Camera3D = $DesktopCamera
@onready var xr_origin: XROrigin3D = $XROrigin3D
@onready var xr_camera: XRCamera3D = $XROrigin3D/XRCamera3D
@onready var left_controller: XRController3D = $XROrigin3D/LeftController
@onready var right_controller: XRController3D = $XROrigin3D/RightController
@onready var teleporter: VRTeleporter = $XROrigin3D/RightController/VRTeleporter
@onready var vr_hud_pivot: Node3D = $XROrigin3D/XRCamera3D/VRHudPivot

var _prev_tour_btn: bool = false
var _prev_next_btn: bool = false
var _prev_orbit_btn: bool = false
var _prev_mute_btn: bool = false
var _snap_ready: bool = true


func _ready() -> void:
	floor_max_angle = deg_to_rad(46.0)
	floor_snap_length = 0.45
	_ensure_input_actions()
	_init_xr()
	reset_to_spawn()


func _ensure_input_actions() -> void:
	var bindings := {
		"move_forward": [KEY_W, KEY_UP],
		"move_back": [KEY_S, KEY_DOWN],
		"move_left": [KEY_A, KEY_LEFT],
		"move_right": [KEY_D, KEY_RIGHT],
		"sprint": [KEY_SHIFT],
		"jump_up": [KEY_SPACE],
		"crouch_down": [KEY_C],
		"turn_left": [KEY_Q],
		"turn_right": [KEY_E],
		"toggle_fly": [KEY_F],
		"toggle_orbit": [KEY_TAB],
		"toggle_tour": [KEY_T],
		"next_stop": [KEY_N],
		"mute_audio": [KEY_M],
		"reset_player": [KEY_R],
	}
	for action_name in bindings:
		if not InputMap.has_action(action_name):
			InputMap.add_action(action_name)
		if InputMap.action_get_events(action_name).is_empty():
			for kc in bindings[action_name]:
				var ev := InputEventKey.new()
				ev.keycode = kc
				ev.physical_keycode = kc
				InputMap.action_add_event(action_name, ev)


func _init_xr() -> void:
	var force_desktop := "--desktop" in OS.get_cmdline_args() or DisplayServer.get_name() == "headless"
	var xr := XRServer.find_interface("OpenXR")
	if not force_desktop and xr != null and xr.initialize():
		vr_active = true
		get_viewport().use_xr = true
		DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
		desktop_camera.current = false
		xr_camera.current = true
		if vr_hud_pivot:
			vr_hud_pivot.visible = true
		if teleporter:
			teleporter.setup(right_controller, self)
		print("TIMELENS_XR: OpenXR initialized successfully.")
	else:
		vr_active = false
		get_viewport().use_xr = false
		xr_camera.current = false
		desktop_camera.current = true
		if vr_hud_pivot:
			vr_hud_pivot.visible = false
		print("TIMELENS_XR: Running in Desktop mode (OpenXR inactive or headless).")


func reset_to_spawn() -> void:
	global_position = SPAWN_POS
	velocity = Vector3.ZERO
	yaw = 0.0
	pitch = deg_to_rad(-2.0)
	set_free_fly(false)
	apply_walk_pose()


func set_free_fly(enabled: bool) -> void:
	free_fly = enabled
	if collision_shape:
		collision_shape.disabled = enabled
	velocity = Vector3.ZERO
	travel_mode_changed.emit(free_fly)


func toggle_free_fly() -> void:
	set_free_fly(not free_fly)


func apply_walk_pose() -> void:
	rotation = Vector3(0.0, yaw, 0.0)
	if desktop_camera:
		desktop_camera.position = Vector3(0.0, EYE_HEIGHT, 0.0)
		desktop_camera.rotation = Vector3(pitch, 0.0, 0.0)
	if xr_origin:
		xr_origin.position = Vector3.ZERO
		xr_origin.rotation = Vector3.ZERO


func get_active_camera() -> Camera3D:
	return xr_camera if vr_active else desktop_camera


func get_eye_world_position() -> Vector3:
	return get_active_camera().global_position


func get_eye_forward() -> Vector3:
	return -get_active_camera().global_transform.basis.z


func set_camera_world_pose(eye_pos: Vector3, look_target: Vector3, yaw_offset: float = 0.0, pitch_offset: float = 0.0) -> void:
	var dir := look_target - eye_pos
	if vr_active:
		var flat := Vector3(dir.x, 0.0, dir.z)
		var base_yaw := atan2(-flat.x, -flat.z) if flat.length_squared() > 0.0001 else yaw
		var target_yaw := base_yaw + yaw_offset
		global_position = eye_pos - Vector3(0.0, EYE_HEIGHT, 0.0)
		rotation = Vector3(0.0, target_yaw, 0.0)
		yaw = target_yaw
		xr_origin.position = Vector3.ZERO
		xr_origin.rotation = Vector3.ZERO
	else:
		global_position = eye_pos
		if dir.length_squared() > 0.0001:
			look_at(look_target, Vector3.UP)
		if absf(yaw_offset) > 0.0001 or absf(pitch_offset) > 0.0001:
			var base_euler := rotation
			var final_pitch := clampf(base_euler.x + pitch_offset, deg_to_rad(-80.0), deg_to_rad(80.0))
			rotation = Vector3(final_pitch, base_euler.y + yaw_offset, 0.0)
		desktop_camera.position = Vector3.ZERO
		desktop_camera.rotation = Vector3.ZERO


func lock_cursor(locked: bool) -> void:
	if vr_active or DisplayServer.get_name() == "headless":
		return
	Input.mouse_mode = Input.MOUSE_MODE_CAPTURED if locked else Input.MOUSE_MODE_VISIBLE


func is_cursor_locked() -> bool:
	return (not vr_active) and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED


func handle_mouse_motion(relative: Vector2, allow_drag: bool = false) -> void:
	if vr_active or (not is_cursor_locked() and not allow_drag):
		return
	yaw -= relative.x * LOOK_SENSITIVITY
	pitch = clampf(pitch - relative.y * LOOK_SENSITIVITY, deg_to_rad(-80.0), deg_to_rad(80.0))
	apply_walk_pose()


func _read_keyboard_move_2d() -> Vector2:
	var x := 0.0
	var y := 0.0
	if Input.is_key_pressed(KEY_D) or Input.is_key_pressed(KEY_RIGHT) or Input.is_action_pressed("move_right"):
		x += 1.0
	if Input.is_key_pressed(KEY_A) or Input.is_key_pressed(KEY_LEFT) or Input.is_action_pressed("move_left"):
		x -= 1.0
	if Input.is_key_pressed(KEY_W) or Input.is_key_pressed(KEY_UP) or Input.is_action_pressed("move_forward"):
		y += 1.0
	if Input.is_key_pressed(KEY_S) or Input.is_key_pressed(KEY_DOWN) or Input.is_action_pressed("move_back"):
		y -= 1.0
	var v := Vector2(x, y)
	if v.length_squared() > 1.0:
		v = v.normalized()
	return v


func read_keyboard_turn_input(include_arrows: bool = false) -> Vector2:
	var turn := 0.0
	if Input.is_key_pressed(KEY_Q) or (include_arrows and Input.is_key_pressed(KEY_LEFT)):
		turn += 1.0
	if Input.is_key_pressed(KEY_E) or (include_arrows and Input.is_key_pressed(KEY_RIGHT)):
		turn -= 1.0
	var pitch_delta := 0.0
	if Input.is_key_pressed(KEY_I) or (include_arrows and Input.is_key_pressed(KEY_UP)):
		pitch_delta += 1.0
	if Input.is_key_pressed(KEY_K) or (include_arrows and Input.is_key_pressed(KEY_DOWN)):
		pitch_delta -= 1.0
	return Vector2(turn, pitch_delta)


func _apply_keyboard_turn(delta: float) -> void:
	var turn_in := read_keyboard_turn_input(false)
	if absf(turn_in.x) > 0.0 or absf(turn_in.y) > 0.0:
		yaw += turn_in.x * KEY_TURN_SPEED * delta
		pitch = clampf(pitch + turn_in.y * KEY_TURN_SPEED * 0.75 * delta, deg_to_rad(-80.0), deg_to_rad(80.0))
		apply_walk_pose()


func step_walk(delta: float) -> void:
	_apply_keyboard_turn(delta)

	if vr_active:
		_poll_vr_buttons()
		if teleporter:
			teleporter.update_teleport(not free_fly)

	var kb_move := _read_keyboard_move_2d()
	var vr_move := Vector2.ZERO
	var sprint_pressed := Input.is_key_pressed(KEY_SHIFT) or Input.is_action_pressed("sprint")

	if vr_active:
		var turn_vec: Vector2 = right_controller.get_vector2(&"turn")
		if absf(turn_vec.x) > 0.65 and _snap_ready:
			yaw -= signf(turn_vec.x) * deg_to_rad(SNAP_TURN_DEG)
			rotation = Vector3(0.0, yaw, 0.0)
			_snap_ready = false
		elif absf(turn_vec.x) < 0.25:
			_snap_ready = true
		vr_move = left_controller.get_vector2(&"move")
		if left_controller.is_button_pressed(&"sprint"):
			sprint_pressed = true

	var move_2d := kb_move if kb_move.length_squared() > 0.001 else vr_move

	if free_fly:
		_step_free_fly(delta, move_2d, sprint_pressed)
		return

	# Grounded Walk mode (relative to active camera / player yaw)
	var cam_basis := get_active_camera().global_transform.basis
	var fwd := -cam_basis.z
	fwd.y = 0.0
	fwd = fwd.normalized() if fwd.length_squared() > 0.0001 else -transform.basis.z
	var right := cam_basis.x
	right.y = 0.0
	right = right.normalized() if right.length_squared() > 0.0001 else transform.basis.x

	var move := right * move_2d.x + fwd * move_2d.y
	if move.length_squared() > 1.0:
		move = move.normalized()

	var speed := RUN_SPEED if sprint_pressed else WALK_SPEED
	velocity.x = move.x * speed
	velocity.z = move.z * speed

	var was_on_floor := is_on_floor()
	var jumping := false
	if was_on_floor:
		if Input.is_key_pressed(KEY_SPACE) or Input.is_action_pressed("jump_up"):
			velocity.y = JUMP_SPEED
			jumping = true
		elif velocity.y < 0.0:
			velocity.y = -2.0
	else:
		velocity.y -= GRAVITY * delta

	var saved_pos := global_position
	var expected_horiz := Vector3(velocity.x, 0.0, velocity.z) * delta
	move_and_slide()

	if not jumping and expected_horiz.length_squared() > 1e-7 and (was_on_floor or is_on_wall() or is_on_floor()):
		var actual_horiz := Vector3(global_position.x - saved_pos.x, 0.0, global_position.z - saved_pos.z)
		if is_on_wall() or actual_horiz.length() < expected_horiz.length() * 0.90:
			_try_step_up_stairs(saved_pos, expected_horiz)


func _try_step_up_stairs(saved_pos: Vector3, expected_horiz: Vector3) -> void:
	## Step-up probe so CharacterBody3D climbs stairs/steps up to MAX_STEP_HEIGHT
	## smoothly at any frame rate while still stopping at real walls and copings.
	var body_rid := get_rid()
	var basis := Basis(Vector3.UP, yaw)
	var params := PhysicsTestMotionParameters3D.new()
	var res := PhysicsTestMotionResult3D.new()

	# 1. Lift straight up to MAX_STEP_HEIGHT (clamped by any ceiling)
	params.from = Transform3D(basis, saved_pos)
	params.motion = Vector3(0.0, MAX_STEP_HEIGHT, 0.0)
	PhysicsServer3D.body_test_motion(body_rid, params, res)
	var lift: float = res.get_travel().y
	if lift < 0.04:
		return

	# 2. Advance horizontally at the elevated height
	var elevated_pos := saved_pos + Vector3(0.0, lift, 0.0)
	params.from = Transform3D(basis, elevated_pos)
	params.motion = expected_horiz
	PhysicsServer3D.body_test_motion(body_rid, params, res)
	var horiz_travel := res.get_travel()
	if horiz_travel.length() < expected_horiz.length() * 0.45:
		return

	# 3. Sweep back down onto the step surface
	var top_pos := elevated_pos + horiz_travel
	params.from = Transform3D(basis, top_pos)
	params.motion = Vector3(0.0, -lift, 0.0)
	var hit_down := PhysicsServer3D.body_test_motion(body_rid, params, res)
	if not hit_down:
		return

	var candidate_pos := top_pos + res.get_travel()
	var step_gain := candidate_pos.y - saved_pos.y
	if step_gain <= 0.005 or step_gain > MAX_STEP_HEIGHT + 0.01:
		return

	# 4. Verify walkable tread (handles high-FPS frames where capsule edge rides the lip)
	var floor_ok := res.get_collision_count() > 0 and res.get_collision_normal().y >= 0.69
	if not floor_ok:
		var dir := expected_horiz.normalized()
		var space := get_world_3d().direct_space_state
		var probe_xz := candidate_pos + dir * (CAPSULE_RADIUS * 0.95)
		var q := PhysicsRayQueryParameters3D.create(
			Vector3(probe_xz.x, saved_pos.y + MAX_STEP_HEIGHT + 0.06, probe_xz.z),
			Vector3(probe_xz.x, saved_pos.y + 0.01, probe_xz.z)
		)
		q.exclude = [body_rid]
		var ray := space.intersect_ray(q)
		if ray.is_empty():
			return
		var rn: Vector3 = ray["normal"]
		var ry: float = ray["position"].y
		if rn.y < 0.70 or ry - saved_pos.y > MAX_STEP_HEIGHT + 0.01:
			return

	global_position = candidate_pos
	velocity.y = 0.0


func _step_free_fly(delta: float, move_2d: Vector2, sprint_pressed: bool) -> void:
	var cam_basis := get_active_camera().global_transform.basis
	var fwd := -cam_basis.z.normalized()
	var right := cam_basis.x.normalized()
	var up_in := 0.0
	if Input.is_key_pressed(KEY_SPACE) or Input.is_action_pressed("jump_up"):
		up_in += 1.0
	if Input.is_key_pressed(KEY_C) or Input.is_action_pressed("crouch_down"):
		up_in -= 1.0

	var dir := right * move_2d.x + fwd * move_2d.y + Vector3.UP * up_in
	if dir.length_squared() > 1.0:
		dir = dir.normalized()
	var speed := FLY_FAST_SPEED if sprint_pressed else FLY_SPEED
	global_position += dir * speed * delta
	velocity = Vector3.ZERO


func poll_vr_global_buttons() -> void:
	if vr_active:
		_poll_vr_buttons()
		if teleporter:
			teleporter.update_teleport(false)


func _poll_vr_buttons() -> void:
	var b_tour := right_controller.is_button_pressed(&"toggle_tour")
	if b_tour and not _prev_tour_btn:
		action_toggle_tour.emit()
	_prev_tour_btn = b_tour

	var b_next := right_controller.is_button_pressed(&"next_stop")
	if b_next and not _prev_next_btn:
		action_next_stop.emit()
	_prev_next_btn = b_next

	var b_orbit := left_controller.is_button_pressed(&"toggle_orbit")
	if b_orbit and not _prev_orbit_btn:
		action_toggle_orbit.emit()
	_prev_orbit_btn = b_orbit

	var b_mute := left_controller.is_button_pressed(&"mute_audio")
	if b_mute and not _prev_mute_btn:
		action_toggle_mute.emit()
	_prev_mute_btn = b_mute


func trigger_haptic(strength: float = 0.35, duration: float = 0.08) -> void:
	if not vr_active:
		return
	if right_controller:
		right_controller.trigger_haptic_pulse(&"haptic", 120.0, strength, duration, 0.0)
