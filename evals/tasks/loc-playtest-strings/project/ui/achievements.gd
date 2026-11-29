extends Control

const GOALS := {
	"COLLECTOR": {"count": 500},
	"HOARDER": {"count": 1000},
	"STOMPER": {"count": 50},
	"SPEEDRUNNER": {"seconds": 60},
	"ARACHNOPHOBE": {"count": 25},
	"BONE_COLLECTOR": {"count": 30},
	"SHOPAHOLIC": {"count": 10},
	"HERMITS_FRIEND": {"count": 5},
	"CRAFTER": {"count": 40},
}

@onready var list: VBoxContainer = $List


func refresh(unlocked: Array[String]) -> void:
	for child in list.get_children():
		child.queue_free()
	for id in GOALS.keys() + ["FIRST_STEPS", "UNTOUCHED", "NIGHT_OWL", "LOCKSMITH", "CAT_PERSON", "NO_LIGHT",
			"SURVIVOR", "EXPLORER", "PERFECTIONIST", "GATEKEEPER", "COMPLETIONIST"]:
		var row := Label.new()
		var desc := tr("ACH_%s_DESC" % id).format(GOALS.get(id, {}))
		row.text = "%s - %s" % [tr("ACH_%s_TITLE" % id), desc]
		row.modulate.a = 1.0 if id in unlocked else 0.4
		list.add_child(row)
