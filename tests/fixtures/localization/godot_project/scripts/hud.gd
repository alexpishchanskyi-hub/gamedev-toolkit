extends Control

func _ready() -> void:
	$Label.text = tr("HELLO").format({"name": "Ada"})
	$Score.text = tr("SCORE") % 10
	$Coins.text = tr_n("You have %d coin", "You have %d coins", 3) % 3
	$Shop.text = tr("Shop", "Main Menu")
	$Oops.text = tr("MISSING_KEY")
	# $Old.text = tr("COMMENTED_OUT")
	$Q.text = tr(&"QUIT")
