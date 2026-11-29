extends CanvasLayer

const HEART_FULL := preload("res://art/ui/heart_full.png")
const HEART_EMPTY := preload("res://art/ui/heart_empty.png")

@onready var hearts: HBoxContainer = $Frame/Hearts
@onready var coins_label: Label = $Frame/Coins
@onready var key_icon: TextureRect = $Frame/KeyIcon
@onready var oil_bar: ProgressBar = $Frame/OilBar


func _ready() -> void:
	GameState.coins_changed.connect(_on_coins_changed)
	GameState.health_changed.connect(_on_health_changed)
	_on_coins_changed(GameState.coins)
	_on_health_changed(GameState.health, GameState.MAX_HEALTH)


func _process(_delta: float) -> void:
	key_icon.visible = GameState.has_key
	oil_bar.value = GameState.lantern_oil


func _on_coins_changed(total: int) -> void:
	coins_label.text = "x %d" % total


func _on_health_changed(current: int, maximum: int) -> void:
	for i in hearts.get_child_count():
		var heart: TextureRect = hearts.get_child(i)
		heart.texture = HEART_FULL if i < current else HEART_EMPTY
		heart.visible = i < maximum
