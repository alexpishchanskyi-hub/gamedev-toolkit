extends CanvasLayer

@onready var health_label: Label = %HealthLabel
@onready var health_bar: ProgressBar = %HealthBar
@onready var coins: Label = %Coins
@onready var lives: Label = %Lives
@onready var level: Label = %Level
@onready var prompt: Label = %Prompt


func _ready() -> void:
	health_label.text = tr("Health")
	prompt.visible = false
	Game.coins_changed.connect(_on_coins)
	Game.lives_changed.connect(_on_lives)
	Game.level_changed.connect(_on_level)
	Game.health_changed.connect(func(current, max_health): health_bar.value = 100.0 * current / max_health)


func _on_coins(count: int) -> void:
	coins.text = tr_n("%d coin", "%d coins", count) % count


func _on_lives(count: int) -> void:
	lives.text = tr_n("%d life left", "%d lives left", count) % count


func _on_level(n: int) -> void:
	level.text = tr("Level %d") % n


func show_prompt(action: String) -> void:
	var key := InputMap.action_get_events(action)[0].as_text()
	prompt.text = tr("Press %s to interact") % key
	prompt.visible = true


func hide_prompt() -> void:
	prompt.visible = false
