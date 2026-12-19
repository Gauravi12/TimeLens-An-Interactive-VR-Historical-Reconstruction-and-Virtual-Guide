class_name OrbitController
extends RefCounted

## Spherical architectural orbit controller matching Unity's TajGuide Orbit mode.
## Orbits around (0, 26, 0) at distance [70, 260] m with 2.5 s idle auto-rotation.

const ORBIT_TARGET := Vector3(0.0, 26.0, 0.0)
const MIN_DIST := 70.0
const MAX_DIST := 260.0
const MIN_PITCH := 8.0
const MAX_PITCH := 70.0
const AUTO_YAW_RATE := 7.0
const IDLE_DELAY := 2.5

var orbit_yaw: float = 205.0
var orbit_pitch: float = 22.0
var orbit_dist: float = 150.0
var last_input_time: float = 0.0

var saved_walk_pos: Vector3 = Vector3(0.0, 0.05, 226.0)
var saved_walk_yaw: float = 0.0


func enter_orbit(rig: PlayerRig) -> void:
	saved_walk_pos = rig.global_position
	saved_walk_yaw = rig.yaw

	var to_cam := rig.get_eye_world_position() - ORBIT_TARGET
	orbit_dist = clampf(to_cam.length(), MIN_DIST, MAX_DIST)
	orbit_yaw = rad_to_deg(atan2(to_cam.x, to_cam.z))
	orbit_pitch = clampf(rad_to_deg(asin(clampf(to_cam.y / maxf(1.0, to_cam.length()), 0.0, 1.0))), MIN_PITCH, MAX_PITCH)
	last_input_time = Time.get_ticks_msec() / 1000.0
	apply_orbit(rig)


func exit_orbit(rig: PlayerRig) -> void:
	rig.global_position = saved_walk_pos + Vector3(0.0, 0.05, 0.0)
	rig.velocity = Vector3.ZERO
	rig.yaw = saved_walk_yaw
	rig.pitch = deg_to_rad(-4.0)
	rig.apply_walk_pose()


func handle_drag(relative: Vector2) -> void:
	orbit_yaw -= relative.x * 0.32
	orbit_pitch = clampf(orbit_pitch + relative.y * 0.22, MIN_PITCH, MAX_PITCH)
	last_input_time = Time.get_ticks_msec() / 1000.0


func adjust_zoom(delta_steps: float) -> void:
	orbit_dist = clampf(orbit_dist - delta_steps * 12.0, MIN_DIST, MAX_DIST)
	last_input_time = Time.get_ticks_msec() / 1000.0


func step(delta: float, rig: PlayerRig) -> void:
	var now := Time.get_ticks_msec() / 1000.0
	if rig.vr_active:
		var stick: Vector2 = rig.right_controller.get_vector2(&"turn")
		if stick.length() > 0.15:
			orbit_yaw += stick.x * 45.0 * delta
			orbit_pitch = clampf(orbit_pitch - stick.y * 28.0 * delta, MIN_PITCH, MAX_PITCH)
			last_input_time = now
		var move_stick: Vector2 = rig.left_controller.get_vector2(&"move")
		if absf(move_stick.y) > 0.15:
			orbit_dist = clampf(orbit_dist - move_stick.y * 40.0 * delta, MIN_DIST, MAX_DIST)
			last_input_time = now

	if now - last_input_time > IDLE_DELAY:
		orbit_yaw += AUTO_YAW_RATE * delta
	apply_orbit(rig)


func apply_orbit(rig: PlayerRig) -> void:
	var yr := deg_to_rad(orbit_yaw)
	var pr := deg_to_rad(orbit_pitch)
	var offset := Vector3(
		sin(yr) * cos(pr),
		sin(pr),
		cos(yr) * cos(pr)
	) * orbit_dist
	var pos := ORBIT_TARGET + offset
	rig.set_camera_world_pose(pos, ORBIT_TARGET)
