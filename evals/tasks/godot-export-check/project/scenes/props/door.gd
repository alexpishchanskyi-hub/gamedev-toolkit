extends StaticBody2D

@onready var sprite: Sprite2D = $Sprite2D
@onready var trigger: Area2D = $Trigger


func _ready() -> void:
	trigger.body_entered.connect(_on_trigger_body_entered)


func _on_trigger_body_entered(body: Node2D) -> void:
	if body is Player and GameState.has_key:
		GameState.has_key = false
		Audio.play_sfx("door")
		$CollisionShape2D.set_deferred("disabled", true)
		sprite.frame = 1
