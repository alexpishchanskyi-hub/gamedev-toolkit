extends CharacterBody2D

const GRAVITY := 300.0

@onready var hitbox: Area2D = $Hitbox


func _ready() -> void:
	hitbox.body_entered.connect(_on_hitbox_body_entered)
	get_tree().create_timer(3.0).timeout.connect(queue_free)


func _physics_process(delta: float) -> void:
	velocity.y += GRAVITY * delta
	rotation += 10.0 * delta
	if move_and_collide(velocity * delta):
		queue_free()


func _on_hitbox_body_entered(body: Node2D) -> void:
	if body is Player:
		body.hurt(1)
		queue_free()
