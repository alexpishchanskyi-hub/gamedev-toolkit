extends Node

signal coins_changed(count: int)
signal lives_changed(count: int)
signal level_changed(n: int)
signal health_changed(current: int, max_health: int)
signal inventory_changed
signal quest_completed(quest)

var gold := 0:
	set(value):
		gold = value
		coins_changed.emit(gold)
var lives := 3:
	set(value):
		lives = value
		lives_changed.emit(lives)
var arrows := 0
var potions := 0
var chests_opened := 0
var play_time := 0.0
var inventory: Array = []
var active_quests: Array = []


func _process(delta: float) -> void:
	if not get_tree().paused:
		play_time += delta


func add_item(item) -> void:
	inventory.append(item)
	inventory_changed.emit()


func drop(item) -> void:
	inventory.erase(item)
	inventory_changed.emit()


func equip(item) -> void:
	pass


func sell(item) -> void:
	if item in inventory:
		inventory.erase(item)
		gold += item.price / 2
		inventory_changed.emit()


func toast(text: String) -> void:
	print(text)
