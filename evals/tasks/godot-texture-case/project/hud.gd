extends CanvasLayer

const HERO_ICON := preload("res://art/hero.png")

func _ready() -> void:
	var icon := TextureRect.new()
	icon.texture = HERO_ICON
	add_child(icon)
