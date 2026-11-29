extends Control


func _ready() -> void:
	$Buttons/Play.text = tr("MENU_PLAY")
	$Buttons/Continue.text = tr("MENU_CONTINUE")
	$Buttons/Settings.text = tr("MENU_SETTINGS")
	$Buttons/Credits.text = tr("MENU_CREDITS")
	$Buttons/Quit.text = tr("MENU_QUIT")
