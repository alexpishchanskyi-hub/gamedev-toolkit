extends PanelContainer

@export var stock: Array[Resource] = []

@onready var title: Label = %Title
@onready var buy: Button = %Buy
@onready var sell: Button = %Sell
@onready var message: Label = %Message
@onready var list: ItemList = %Stock


func _ready() -> void:
	title.text = tr("Shop")
	buy.text = tr("Buy")
	sell.text = tr("Sell")
	for item in stock:
		list.add_item("%s  %d" % [tr(item.display_name), item.price], item.icon)
	buy.pressed.connect(_on_buy)
	sell.pressed.connect(_on_sell)


func _on_buy() -> void:
	for i in list.get_selected_items():
		var item = stock[i]
		if Game.gold < item.price:
			message.text = tr("Not enough gold.")
			return
		Game.gold -= item.price
		Game.add_item(item)


func _on_sell() -> void:
	for i in list.get_selected_items():
		Game.sell(stock[i])
