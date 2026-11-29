extends Node

signal coins_changed(total: int)
signal health_changed(current: int, maximum: int)
signal level_completed(level_id: int)

const MAX_HEALTH := 5
const MAX_OIL := 100.0
const LEVEL_COUNT := 8

var coins := 0
var health := MAX_HEALTH
var lantern_oil := MAX_OIL
var current_level := 1
var unlocked_levels := 1
var has_key := false


func add_coins(amount: int) -> void:
	coins += amount
	coins_changed.emit(coins)


func damage(amount: int) -> void:
	health = max(health - amount, 0)
	health_changed.emit(health, MAX_HEALTH)


func heal(amount: int) -> void:
	health = min(health + amount, MAX_HEALTH)
	health_changed.emit(health, MAX_HEALTH)


func refill_lantern(amount: float) -> void:
	lantern_oil = minf(lantern_oil + amount, MAX_OIL)


func burn_oil(amount: float) -> void:
	lantern_oil = maxf(lantern_oil - amount, 0.0)


func complete_level() -> void:
	unlocked_levels = mini(max(unlocked_levels, current_level + 1), LEVEL_COUNT)
	level_completed.emit(current_level)
	SaveSystem.save_game()


func reset_run() -> void:
	health = MAX_HEALTH
	lantern_oil = MAX_OIL
	has_key = false
	health_changed.emit(health, MAX_HEALTH)
