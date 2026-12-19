class_name HUDController
extends CanvasLayer

## Synchronizes both the 2D Desktop CanvasLayer HUD and the 3D VR SubViewport HUD
## with TourManager state.

@export var tour_manager: TourManager

@onready var mode_label: Label = %ModeLabel
@onready var subtitle_panel: PanelContainer = %SubtitlePanel
@onready var stop_title_label: Label = %StopTitleLabel
@onready var stop_line_label: Label = %StopLineLabel
@onready var prompt_label: Label = %PromptLabel
@onready var crosshair: ColorRect = %Crosshair
@onready var backend_label: Label = %BackendLabel

var _vr_stop_label: Label
var _vr_line_label: Label


func _ready() -> void:
	if tour_manager:
		tour_manager.state_changed.connect(_refresh)
		if tour_manager.player_rig:
			_vr_stop_label = tour_manager.player_rig.get_node_or_null("XROrigin3D/XRCamera3D/VRHudPivot/SubViewport/Panel/VBox/VRTitle")
			_vr_line_label = tour_manager.player_rig.get_node_or_null("XROrigin3D/XRCamera3D/VRHudPivot/SubViewport/Panel/VBox/VRLine")
	_refresh()


func _process(_delta: float) -> void:
	if crosshair and tour_manager and tour_manager.player_rig:
		crosshair.visible = (tour_manager.mode == TourManager.ViewMode.WALK) and tour_manager.player_rig.is_cursor_locked()


func _refresh() -> void:
	if tour_manager == null:
		return
	var mode_str := "FREE FLY" if (tour_manager.player_rig and tour_manager.player_rig.free_fly) else "WALKING"
	match tour_manager.mode:
		TourManager.ViewMode.ORBIT:
			mode_str = "ORBIT VIEW"
		TourManager.ViewMode.TOUR:
			mode_str = "GUIDED TOUR"
	if tour_manager.player_rig and tour_manager.player_rig.vr_active:
		mode_str = "VR · " + mode_str
	if tour_manager.muted:
		mode_str += "   ·   MUTED"

	if mode_label:
		mode_label.text = mode_str
	if backend_label:
		backend_label.text = "Guide Data: " + tour_manager.tour_status_source + "   ·   [ / ] Sun Time"

	var has_line := not tour_manager.stop_line.is_empty()
	if subtitle_panel:
		subtitle_panel.visible = has_line
	if stop_title_label:
		stop_title_label.text = tour_manager.stop_title
	if stop_line_label:
		stop_line_label.text = tour_manager.stop_line
	if prompt_label:
		prompt_label.visible = (not has_line) and (tour_manager.mode != TourManager.ViewMode.TOUR)

	if _vr_stop_label:
		_vr_stop_label.text = tour_manager.stop_title if not tour_manager.stop_title.is_empty() else mode_str
	if _vr_line_label:
		_vr_line_label.text = tour_manager.stop_line if has_line else "A/T: Tour · B/N: Next · Stick: Walk · Trigger: Teleport"
