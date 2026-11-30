extends Node3D

@export var open_seconds := 12

@onready var countdown: Label3D = $Countdown
@onready var door: AnimationPlayer = $AnimationPlayer
@onready var timer: Timer = $Timer

var left := 0


func open() -> void:
	left = open_seconds
	door.play("open")
	timer.start(1.0)
	timer.timeout.connect(_tick)
	_show()


func _tick() -> void:
	left -= 1
	if left <= 0:
		timer.stop()
		door.play("close")
		countdown.text = ""
		return
	_show()


func _show() -> void:
	countdown.text = tr_n("%d second left", "%d seconds left", left) % left
