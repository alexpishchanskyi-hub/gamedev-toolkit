extends CanvasLayer

@onready var coins_label: Label = $Coins
@onready var stage_label: Label = $Stage
@onready var toast: Label = $Toast


func set_coins(total: int) -> void:
	coins_label.text = tr("HUD_COINS") % total


func set_stage(number: int) -> void:
	stage_label.text = tr("HUD_LEVEL") % number


func show_toast(key: String) -> void:
	toast.text = tr(key)
	toast.show()
	await get_tree().create_timer(2.0).timeout
	toast.hide()
