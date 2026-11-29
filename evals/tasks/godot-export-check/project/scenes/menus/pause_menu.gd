extends CanvasLayer

const MAIN_MENU := "res://scenes/menus/main_menu.tscn"


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	hide()
	$Panel/Box/Resume.pressed.connect(_toggle)
	$Panel/Box/Quit.pressed.connect(_on_quit_pressed)


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("ui_cancel"):
		_toggle()


func _toggle() -> void:
	visible = not visible
	get_tree().paused = visible


func _on_quit_pressed() -> void:
	get_tree().paused = false
	get_tree().change_scene_to_file(MAIN_MENU)
