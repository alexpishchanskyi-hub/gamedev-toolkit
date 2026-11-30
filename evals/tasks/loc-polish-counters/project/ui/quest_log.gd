extends PanelContainer

@onready var title: Label = %Title
@onready var entries: VBoxContainer = %Entries
@onready var stats: Label = %Stats
@onready var banner: Label = %Banner


func _ready() -> void:
	title.text = tr("Quest log")
	banner.visible = false
	Game.quest_completed.connect(_on_quest_completed)


func refresh() -> void:
	for child in entries.get_children():
		child.queue_free()
	for quest in Game.active_quests:
		var label := Label.new()
		label.text = tr(quest.title)
		entries.add_child(label)
	var minutes := int(Game.play_time / 60.0)
	stats.text = "%s\n%s" % [
		tr_n("%d chest opened", "%d chests opened", Game.chests_opened) % Game.chests_opened,
		tr_n("%d minute played", "%d minutes played", minutes) % minutes,
	]


func _on_quest_completed(_quest) -> void:
	banner.text = tr("Quest complete!")
	banner.visible = true
	await get_tree().create_timer(2.5).timeout
	banner.visible = false
	refresh()
