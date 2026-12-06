extends CharacterBody2D

enum Facing { LEFT, RIGHT }

@export var speed := 200.0
@export var jump_velocity := -400.0
@export var facing: Facing = Facing.RIGHT
@export var spawn_point: Marker2D

var coins := 0  # not exported: a spec can't set it


func _physics_process(delta: float) -> void:
	if not is_on_floor():
		velocity += get_gravity() * delta
	if Input.is_action_just_pressed("ui_accept") and is_on_floor():
		velocity.y = jump_velocity
	velocity.x = Input.get_axis("ui_left", "ui_right") * speed
	move_and_slide()
