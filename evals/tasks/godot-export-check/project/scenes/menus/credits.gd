extends Control

const SCROLL_SPEED := 18.0

@onready var lines: VBoxContainer = $Lines


func _ready() -> void:
	Audio.play_music("forest")


func _process(delta: float) -> void:
	lines.position.y -= SCROLL_SPEED * delta
	if lines.position.y + lines.size.y < 0.0:
		_back_to_menu()


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("ui_cancel") or event.is_action_pressed("ui_accept"):
		_back_to_menu()


func _back_to_menu() -> void:
	get_tree().change_scene_to_file("res://scenes/menus/main_menu.tscn")
