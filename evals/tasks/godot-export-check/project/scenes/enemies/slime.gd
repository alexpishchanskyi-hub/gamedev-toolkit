extends EnemyBase

var _direction := -1.0

@onready var edge_check: RayCast2D = $EdgeCheck


func _physics_process(delta: float) -> void:
	if not is_on_floor():
		velocity.y += gravity * delta
	velocity.x = _direction * stats.speed
	move_and_slide()
	if is_on_wall() or (is_on_floor() and not edge_check.is_colliding()):
		_direction = -_direction
		edge_check.position.x = -edge_check.position.x
		sprite.flip_h = _direction > 0.0
