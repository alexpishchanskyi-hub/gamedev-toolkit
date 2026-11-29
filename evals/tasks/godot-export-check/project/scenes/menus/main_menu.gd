extends Control

const SETTINGS := preload("res://scenes/menus/settings_menu.tscn")

@onready var continue_button: Button = $Buttons/Continue


func _ready() -> void:
	continue_button.disabled = not SaveSystem.has_save()
	$Buttons/NewGame.pressed.connect(_on_new_game_pressed)
	continue_button.pressed.connect(_on_continue_pressed)
	$Buttons/Settings.pressed.connect(_on_settings_pressed)
	$Buttons/Quit.pressed.connect(get_tree().quit)
	Audio.play_music("forest")


func _on_new_game_pressed() -> void:
	GameState.current_level = 1
	GameState.reset_run()
	get_tree().change_scene_to_file("res://scenes/levels/level_01.tscn")


func _on_continue_pressed() -> void:
	SaveSystem.load_game()
	get_tree().change_scene_to_file("res://scenes/levels/level_%02d.tscn" % GameState.unlocked_levels)


func _on_settings_pressed() -> void:
	add_child(SETTINGS.instantiate())
