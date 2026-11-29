extends StaticBody3D

@export var repaired := false

@onready var blocker: CollisionShape3D = $Blocker
@onready var sign_area: Area3D = $SignArea


func _ready() -> void:
	blocker.disabled = repaired
	sign_area.body_entered.connect(_on_sign)


func _on_sign(body: Node3D) -> void:
	if body.is_in_group("player") and not repaired:
		Game.toast(tr("The bridge is out."))
