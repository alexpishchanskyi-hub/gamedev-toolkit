extends CanvasLayer

@onready var hint: Label = $Hint


func _key_for(action: String) -> String:
	var events := InputMap.action_get_events(action)
	return events[0].as_text() if events else "?"


func show_step(step: String) -> void:
	match step:
		"move":
			hint.text = tr("TUTORIAL_MOVE") % [_key_for("ui_left"), _key_for("ui_right")]
		"jump":
			hint.text = tr("TUTORIAL_JUMP") % _key_for("ui_accept")
		"run":
			hint.text = tr("TUTORIAL_RUN") % _key_for("run")
		"sign":
			hint.text = tr("TUTORIAL_SIGN") % _key_for("ui_up")
		_:
			hint.text = tr("TUTORIAL_%s" % step.to_upper())
