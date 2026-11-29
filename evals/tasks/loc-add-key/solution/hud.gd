extends Control

func _ready() -> void:
	$ScoreLabel.text = tr("SCORE") % 0
	$PauseLabel.text = tr("PAUSED")
	$QuitButton.text = tr("QUIT")
	$QuitButton.pressed.connect(get_tree().quit)
