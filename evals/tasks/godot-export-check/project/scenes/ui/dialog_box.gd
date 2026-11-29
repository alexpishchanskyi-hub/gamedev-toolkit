extends CanvasLayer

const CHARS_PER_SECOND := 40.0

@onready var panel: PanelContainer = $Panel
@onready var label: Label = $Panel/Label


func _ready() -> void:
	add_to_group("dialog")
	panel.hide()


func show_text(text: String) -> void:
	label.text = text
	label.visible_ratio = 0.0
	panel.show()
	var tween := create_tween()
	tween.tween_property(label, "visible_ratio", 1.0, text.length() / CHARS_PER_SECOND)


func _unhandled_input(event: InputEvent) -> void:
	if panel.visible and event.is_action_pressed("ui_accept"):
		panel.hide()
		get_viewport().set_input_as_handled()
