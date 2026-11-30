extends Node

const PATH := "user://save.cfg"


func has_save() -> bool:
	return FileAccess.file_exists(PATH)


func save() -> void:
	var cfg := ConfigFile.new()
	cfg.set_value("player", "gold", Game.gold)
	cfg.set_value("player", "lives", Game.lives)
	cfg.set_value("player", "play_time", Game.play_time)
	cfg.save(PATH)


func load_and_continue() -> void:
	var cfg := ConfigFile.new()
	if cfg.load(PATH) != OK:
		return
	Game.gold = cfg.get_value("player", "gold", 0)
	Game.lives = cfg.get_value("player", "lives", 3)
	Game.play_time = cfg.get_value("player", "play_time", 0.0)
	get_tree().change_scene_to_file("res://world/village.tscn")
