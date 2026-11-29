extends KinematicBody2D

export var speed = 200
onready var sprite = $Sprite
var hp = 3 setget set_hp

# yield(get_tree(), "idle_frame")  <- comment, must not be reported
const DOC = "Spatial and yield( inside a string are fine"

func _ready():
	$Button.connect("pressed", self, "_on_pressed")
	var t = Tween.new()
	var e = preload("res://scenes/enemy.tscn").instance()
	var icon = load("res://Art/hero.png")

func _physics_process(delta):
	velocity = move_and_slide(velocity, Vector2.UP)
	yield(get_tree().create_timer(1.0), "timeout")
	print(rand_range(0, 1), deg2rad(90))
	$Label.rect_position = Vector2.ZERO

func color_examples():
	var legacy_colors = [Color.red, Color.white, Color.palegreen, Color.cornflower]
	var current_colors = [Color.RED, Color.PALE_GREEN, Color.CORNFLOWER_BLUE]
	var color = Color.from_hsv(0.0, 1.0, 1.0)
	var html_color = Color.html("ffffff")
	print(color.r, color.lightened(0.2))
	print("Color.red", "Color.cornflower") # Color.white
	print(Color.redness, palette.Color.red, palette . Color.red, Color.red())
