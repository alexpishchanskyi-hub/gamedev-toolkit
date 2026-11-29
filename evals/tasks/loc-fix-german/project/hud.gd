extends Control

func show_status(player_name: String, score: int) -> void:
	$Greeting.text = tr("GREETING").format({"name": player_name})
	$Score.text = tr("SCORE") % score
