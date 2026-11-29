extends Camera2D

@export var look_ahead := 24.0
@export var smoothing := 6.0

@onready var player: CharacterBody2D = get_parent()


func _process(delta: float) -> void:
	var target_x := signf(player.velocity.x) * look_ahead
	offset.x = lerpf(offset.x, target_x, smoothing * delta)
