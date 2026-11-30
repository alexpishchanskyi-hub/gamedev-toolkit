extends CanvasLayer

@onready var resume: Button = %Resume
@onready var save: Button = %Save
@onready var quit: Button = %Quit
@onready var toast: Label = %Toast


func _ready() -> void:
	visible = false
	resume.text = tr("Resume")
	resume.pressed.connect(toggle)
	save.pressed.connect(_on_save)
	quit.pressed.connect(_on_quit)


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("pause"):
		toggle()


func toggle() -> void:
	visible = not visible
	get_tree().paused = visible


func _on_save() -> void:
	SaveGame.save()
	toast.text = tr("Game saved.")


func _on_quit() -> void:
	var dialog := ConfirmationDialog.new()
	dialog.dialog_text = tr("Are you sure?")
	dialog.confirmed.connect(func(): get_tree().change_scene_to_file("res://scenes/main_menu.tscn"))
	add_child(dialog)
	dialog.popup_centered()
