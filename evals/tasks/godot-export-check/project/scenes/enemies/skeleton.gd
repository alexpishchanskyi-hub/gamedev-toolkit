extends EnemyBase

const BONE := preload("res://scenes/enemies/bone.tscn")

@export var throw_interval := 2.5

var _direction := -1.0

@onready var throw_timer: Timer = $ThrowTimer


func _ready() -> void:
	super()
	throw_timer.wait_time = throw_interval
	throw_timer.timeout.connect(_throw_bone)
	throw_timer.start()


func _physics_process(delta: float) -> void:
	if not is_on_floor():
		velocity.y += gravity * delta
	velocity.x = _direction * stats.speed
	move_and_slide()
	if is_on_wall():
		_direction = -_direction
		sprite.flip_h = _direction > 0.0


func _throw_bone() -> void:
	var bone := BONE.instantiate()
	bone.position = position + Vector2(_direction * 8.0, -8.0)
	bone.velocity = Vector2(_direction * 80.0, -120.0)
	get_parent().add_child(bone)
