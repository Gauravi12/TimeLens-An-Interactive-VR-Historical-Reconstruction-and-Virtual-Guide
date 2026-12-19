class_name BackendClient
extends Node

## Asynchronous HTTP JSON client for the TimeLens Python FastAPI backend.
## All queries are optional and fail silently into offline fallback mode.

signal stops_loaded(stops: Array[Dictionary], meta: Dictionary)
signal sun_updated(sun_data: Dictionary)

@export var base_url: String = "http://127.0.0.1:8765"

var online: bool = false
var _stops_req: HTTPRequest
var _sun_req: HTTPRequest
var _telemetry_req: HTTPRequest


func _ready() -> void:
	_stops_req = _make_request("StopsReq", 2.0)
	_stops_req.request_completed.connect(_on_stops_completed)

	_sun_req = _make_request("SunReq", 2.0)
	_sun_req.request_completed.connect(_on_sun_completed)

	_telemetry_req = _make_request("TelemetryReq", 1.5)


func _make_request(node_name: String, timeout_s: float) -> HTTPRequest:
	var req := HTTPRequest.new()
	req.name = node_name
	req.timeout = timeout_s
	add_child(req)
	return req


func fetch_stops() -> void:
	if _stops_req.get_http_client_status() != HTTPClient.STATUS_DISCONNECTED:
		return
	_stops_req.request(base_url + "/api/stops")


func fetch_sun(hour: float) -> void:
	if _sun_req.get_http_client_status() != HTTPClient.STATUS_DISCONNECTED:
		return
	_sun_req.request("%s/api/sun?hour=%.2f" % [base_url, clampf(hour, 0.0, 24.0)])


func post_telemetry(mode_name: String, stop_id: Variant, vr_active: bool, pos: Vector3) -> void:
	if not online:
		return
	if _telemetry_req.get_http_client_status() != HTTPClient.STATUS_DISCONNECTED:
		return
	var payload := {
		"mode": mode_name,
		"vr_active": vr_active,
		"position_godot": [snappedf(pos.x, 0.01), snappedf(pos.y, 0.01), snappedf(pos.z, 0.01)],
	}
	if stop_id != null:
		payload["stop_id"] = int(stop_id)
	var headers := PackedStringArray(["Content-Type: application/json"])
	_telemetry_req.request(base_url + "/api/telemetry", headers, HTTPClient.METHOD_POST, JSON.stringify(payload))


func _on_stops_completed(result: int, response_code: int, _headers: PackedStringArray, body: PackedByteArray) -> void:
	if result != HTTPRequest.RESULT_SUCCESS or response_code != 200:
		online = false
		return
	var parsed: Variant = JSON.parse_string(body.get_string_from_utf8())
	if typeof(parsed) != TYPE_DICTIONARY or not parsed.has("stops"):
		return
	online = true
	var converted: Array[Dictionary] = []
	for item in parsed["stops"]:
		var eg: Array = item.get("eye_godot", [0.0, 3.4, 216.0])
		var lg: Array = item.get("look_godot", [0.0, 15.0, 190.0])
		converted.append({
			"id": int(item.get("id", converted.size() + 1)),
			"title": str(item.get("title", "")),
			"line": str(item.get("line", "")),
			"audio_file": str(item.get("audio_file", "")),
			"eye": Vector3(float(eg[0]), float(eg[1]), float(eg[2])),
			"look": Vector3(float(lg[0]), float(lg[1]), float(lg[2])),
			"sightline_distance_m": float(item.get("sightline_distance_m", 0.0)),
		})
	stops_loaded.emit(converted, parsed)


func _on_sun_completed(result: int, response_code: int, _headers: PackedStringArray, body: PackedByteArray) -> void:
	if result != HTTPRequest.RESULT_SUCCESS or response_code != 200:
		return
	var parsed: Variant = JSON.parse_string(body.get_string_from_utf8())
	if typeof(parsed) == TYPE_DICTIONARY and parsed.has("godot_pitch_deg"):
		online = true
		sun_updated.emit(parsed)
