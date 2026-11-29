class_name Player
extends CharacterBody2D

const SPEED := 90.0
const JUMP_VELOCITY := -220.0
const COYOTE_TIME := 0.1

var gravity: float = ProjectSettings.get_setting("physics/2d/default_gravity")
var _coyote := 0.0
var _invulnerable := false

@onready var sprite: Sprite2D = $Sprite2D
@onready var hurt_timer: Timer = $HurtTimer
@onready var lantern: PointLight2D = $Lantern


func _physics_process(delta: float) -> void:
	if is_on_floor():
		_coyote = COYOTE_TIME
	else:
		velocity.y += gravity * delta
		_coyote -= delta
	if Input.is_action_just_pressed("ui_accept") and _coyote > 0.0:
		velocity.y = JUMP_VELOCITY
		_coyote = 0.0
		Audio.play_sfx("jump")
	var direction := Input.get_axis("ui_left", "ui_right")
	if direction:
		velocity.x = direction * SPEED
		sprite.flip_h = direction < 0.0
	else:
		velocity.x = move_toward(velocity.x, 0.0, SPEED)
	move_and_slide()
	lantern.energy = lerpf(0.2, 1.0, GameState.lantern_oil / GameState.MAX_OIL)


func hurt(amount: int) -> void:
	if _invulnerable:
		return
	_invulnerable = true
	GameState.damage(amount)
	Audio.play_sfx("hurt")
	sprite.modulate = Color(1, 0.4, 0.4)
	hurt_timer.start()
	await hurt_timer.timeout
	sprite.modulate = Color.WHITE
	_invulnerable = false
	if GameState.health == 0:
		GameState.reset_run()
		get_tree().call_deferred("reload_current_scene")
