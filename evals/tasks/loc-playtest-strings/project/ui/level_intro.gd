extends CanvasLayer

@onready var title: Label = $Title
@onready var subtitle: Label = $Subtitle


func play(level: int) -> void:
	title.text = tr("LEVEL_%02d_NAME" % level)
	subtitle.text = tr("LEVEL_%02d_INTRO" % level)
	$AnimationPlayer.play("intro")
