extends Area2D

enum Kind { COIN, HEART, OIL, KEY }

@export var kind := Kind.COIN
@export var value := 1


func _ready() -> void:
	body_entered.connect(_on_body_entered)


func _on_body_entered(body: Node2D) -> void:
	if not body is Player:
		return
	match kind:
		Kind.COIN:
			GameState.add_coins(value)
			Audio.play_sfx("coin")
		Kind.HEART:
			GameState.heal(value)
		Kind.OIL:
			GameState.refill_lantern(value)
		Kind.KEY:
			GameState.has_key = true
			Audio.play_sfx("key")
	queue_free()
