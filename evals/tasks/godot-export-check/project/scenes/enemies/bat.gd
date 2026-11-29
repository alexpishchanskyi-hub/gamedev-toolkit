extends EnemyBase

@export var amplitude := 12.0
@export var frequency := 2.0

var _time := 0.0
var _direction := -1.0


func _physics_process(delta: float) -> void:
	_time += delta
	velocity.x = _direction * stats.speed
	velocity.y = cos(_time * frequency) * amplitude * frequency
	move_and_slide()
	if is_on_wall():
		_direction = -_direction
		sprite.flip_h = _direction > 0.0
