extends Control

@onready var new_game: Button = %NewGame
@onready var continue_button: Button = %Continue
@onready var settings: Button = %Settings
@onready var quit: Button = %Quit


func _ready() -> void:
	new_game.text = tr("New Game")
	continue_button.text = tr("Continue")
	settings.text = tr("Settings")
	quit.text = tr("Quit")
	continue_button.disabled = not SaveGame.has_save()
	new_game.pressed.connect(func(): get_tree().change_scene_to_file("res://world/village.tscn"))
	continue_button.pressed.connect(SaveGame.load_and_continue)
	settings.pressed.connect(func(): get_tree().change_scene_to_file("res://scenes/settings.tscn"))
	quit.pressed.connect(get_tree().quit)
