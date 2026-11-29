extends Node2D

@export var level_id := 1
@export var level_name := ""
@export_file("*.tscn") var next_level := ""
@export var music := "forest"
@export var dark := false
@export var oil_per_second := 2.5

@onready var exit_area: Area2D = $Exit


func _ready() -> void:
	GameState.current_level = level_id
	Audio.play_music(music)
	exit_area.body_entered.connect(_on_exit_body_entered)


func _process(delta: float) -> void:
	if dark:
		GameState.burn_oil(oil_per_second * delta)


func _on_exit_body_entered(body: Node2D) -> void:
	if not body is Player:
		return
	GameState.complete_level()
	if next_level.is_empty():
		get_tree().change_scene_to_file("res://scenes/menus/credits.tscn")
	else:
		get_tree().change_scene_to_file(next_level)
