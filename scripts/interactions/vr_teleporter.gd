class_name VRTeleporter
extends Node3D

## Parabolic arc raycaster for comfortable OpenXR VR teleportation.

const ARC_STEPS := 18
const STEP_TIME := 0.075
const LAUNCH_SPEED := 13.5
const GRAVITY := 12.0

var controller: XRController3D
var player_body: CharacterBody3D
var _aim_line: MeshInstance3D
var _ring: MeshInstance3D
var _mat_valid: StandardMaterial3D
var _mat_invalid: StandardMaterial3D
var _has_target: bool = false
var _target_pos: Vector3 = Vector3.ZERO
var _was_pressed: bool = false


func setup(ctrl: XRController3D, body: CharacterBody3D) -> void:
	controller = ctrl
	player_body = body

	_mat_valid = StandardMaterial3D.new()
	_mat_valid.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_mat_valid.albedo_color = Color(0.32, 0.88, 0.96, 0.9)
	_mat_valid.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA

	_mat_invalid = StandardMaterial3D.new()
	_mat_invalid.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_mat_invalid.albedo_color = Color(0.95, 0.30, 0.25, 0.85)
	_mat_invalid.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA

	_aim_line = MeshInstance3D.new()
	_aim_line.top_level = true
	_aim_line.visible = false
	add_child(_aim_line)

	_ring = MeshInstance3D.new()
	_ring.top_level = true
	_ring.visible = false
	var torus := TorusMesh.new()
	torus.inner_radius = 0.28
	torus.outer_radius = 0.38
	_ring.mesh = torus
	add_child(_ring)


func update_teleport(enabled: bool) -> void:
	if controller == null or player_body == null:
		return
	if not enabled:
		_hide_visuals()
		_was_pressed = false
		return

	var pressed := controller.is_button_pressed(&"teleport")
	if pressed:
		_trace_arc()
	elif _was_pressed and _has_target:
		player_body.global_position = _target_pos + Vector3(0.0, 0.05, 0.0)
		player_body.velocity = Vector3.ZERO
		controller.trigger_haptic_pulse(&"haptic", 120.0, 0.35, 0.08, 0.0)
		_hide_visuals()
	else:
		_hide_visuals()
	_was_pressed = pressed


func _trace_arc() -> void:
	var origin := controller.global_position
	var fwd := -controller.global_transform.basis.z.normalized()
	var vel := fwd * LAUNCH_SPEED
	var pts: PackedVector3Array = [origin]
	var space := get_world_3d().direct_space_state

	_has_target = false
	var prev := origin
	for i in range(1, ARC_STEPS + 1):
		var t := i * STEP_TIME
		var nxt := origin + vel * t + Vector3(0.0, -0.5 * GRAVITY * t * t, 0.0)
		var q := PhysicsRayQueryParameters3D.create(prev, nxt)
		q.exclude = [player_body.get_rid()]
		var hit := space.intersect_ray(q)
		if not hit.is_empty():
			var hp: Vector3 = hit["position"]
			var hn: Vector3 = hit["normal"]
			pts.append(hp)
			_has_target = hn.y >= 0.70
			_target_pos = hp
			break
		pts.append(nxt)
		prev = nxt

	var im := ImmediateMesh.new()
	im.surface_begin(Mesh.PRIMITIVE_LINE_STRIP, _mat_valid if _has_target else _mat_invalid)
	for p in pts:
		im.surface_add_vertex(p)
	im.surface_end()
	_aim_line.mesh = im
	_aim_line.visible = true

	if _has_target:
		_ring.global_position = _target_pos + Vector3(0.0, 0.04, 0.0)
		_ring.material_override = _mat_valid
		_ring.visible = true
	else:
		_ring.visible = false


func _hide_visuals() -> void:
	if _aim_line:
		_aim_line.visible = false
	if _ring:
		_ring.visible = false
