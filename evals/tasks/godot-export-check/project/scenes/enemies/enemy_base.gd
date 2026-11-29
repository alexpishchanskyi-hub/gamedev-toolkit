class_name EnemyBase
extends CharacterBody2D

@export var stats: EnemyStats

var health := 1
var gravity: float = ProjectSettings.get_setting("physics/2d/default_gravity")

@onready var sprite: Sprite2D = $Sprite2D


func _ready() -> void:
	health = stats.max_health
	$Hitbox.body_entered.connect(_on_hitbox_body_entered)


func take_hit(amount: int) -> void:
	health -= amount
	if health <= 0:
		die()


func die() -> void:
	Audio.play_sfx("enemy_die")
	GameState.add_coins(stats.score)
	queue_free()


func _on_hitbox_body_entered(body: Node2D) -> void:
	if not body is Player:
		return
	if body.velocity.y > 0.0 and body.global_position.y < global_position.y - 4.0:
		take_hit(1)
		body.velocity.y = -160.0
	else:
		body.hurt(stats.damage)
