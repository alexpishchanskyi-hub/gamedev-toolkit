extends Area2D

@export_multiline var text := ""

var _player_near := false


func _ready() -> void:
	body_entered.connect(_on_body_entered)
	body_exited.connect(_on_body_exited)


func _on_body_entered(body: Node2D) -> void:
	if body is Player:
		_player_near = true


func _on_body_exited(body: Node2D) -> void:
	if body is Player:
		_player_near = false


func _unhandled_input(event: InputEvent) -> void:
	if _player_near and event.is_action_pressed("ui_up"):
		get_tree().call_group("dialog", "show_text", text)
