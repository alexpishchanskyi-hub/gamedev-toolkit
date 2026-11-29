extends CanvasLayer

@onready var resume: Button = $Panel/Resume
@onready var restart: Button = $Panel/Restart
@onready var quit: Button = $Panel/Quit


func _ready() -> void:
	resume.text = tr("MENU_RESUME")
	restart.text = tr("MENU_RESTART")
	quit.text = tr("MENU_MAIN")
