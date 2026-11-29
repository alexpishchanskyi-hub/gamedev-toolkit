extends KinematicBody2D

export var speed = 200
export var jump_velocity = -400
onready var sprite = $Sprite

var velocity = Vector2.ZERO

func _physics_process(delta):
	velocity.y += 980 * delta
	if Input.is_action_just_pressed("ui_accept") and is_on_floor():
		velocity.y = jump_velocity
	velocity.x = Input.get_axis("ui_left", "ui_right") * speed
	velocity = move_and_slide(velocity, Vector2.UP)

func hurt():
	sprite.modulate = Color.red
	yield(get_tree().create_timer(0.2), "timeout")
	sprite.modulate = Color.white
