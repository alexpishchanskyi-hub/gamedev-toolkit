extends EnemyBase

@export var drop_distance := 64.0

var _home_y := 0.0
var _dropping := false

@onready var thread: Line2D = $Thread
@onready var sensor: Area2D = $Sensor


func _ready() -> void:
	super()
	_home_y = position.y
	sensor.body_entered.connect(_on_sensor_body_entered)


func _physics_process(delta: float) -> void:
	var target := _home_y + (drop_distance if _dropping else 0.0)
	position.y = move_toward(position.y, target, stats.speed * delta)
	if _dropping and is_equal_approx(position.y, target):
		_dropping = false
	thread.points = PackedVector2Array([Vector2(0, _home_y - position.y), Vector2.ZERO])


func _on_sensor_body_entered(body: Node2D) -> void:
	if body is Player:
		_dropping = true
