extends Area3D

@export var item: Resource


func _ready() -> void:
	body_entered.connect(_on_body_entered)


func _on_body_entered(body: Node3D) -> void:
	if body.is_in_group("player"):
		Game.add_item(item)
		Game.toast(tr("You found the lantern!"))
		queue_free()
