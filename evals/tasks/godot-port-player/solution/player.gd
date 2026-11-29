extends CharacterBody2D

@export var speed: float = 200.0
@export var jump_velocity: float = -400.0
@onready var sprite: Sprite2D = $Sprite

func _physics_process(delta: float) -> void:
	velocity.y += 980 * delta
	if Input.is_action_just_pressed("ui_accept") and is_on_floor():
		velocity.y = jump_velocity
	velocity.x = Input.get_axis("ui_left", "ui_right") * speed
	move_and_slide()

func hurt() -> void:
	sprite.modulate = Color.RED
	await get_tree().create_timer(0.2).timeout
	sprite.modulate = Color.WHITE
