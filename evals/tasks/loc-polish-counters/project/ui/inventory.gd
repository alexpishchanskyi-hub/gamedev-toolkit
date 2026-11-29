extends PanelContainer

@onready var title: Label = %Title
@onready var list: ItemList = %Items
@onready var equip: Button = %Equip
@onready var drop: Button = %Drop
@onready var ammo: Label = %Ammo
@onready var potions: Label = %Potions


func _ready() -> void:
	title.text = tr("Inventory")
	equip.text = tr("Equip")
	drop.text = tr("Drop")
	equip.pressed.connect(_on_equip)
	drop.pressed.connect(_on_drop)
	Game.inventory_changed.connect(refresh)
	refresh()


func refresh() -> void:
	list.clear()
	for item in Game.inventory:
		list.add_item(tr(item.display_name), item.icon)
	ammo.text = tr_n("%d arrow", "%d arrows", Game.arrows) % Game.arrows
	potions.text = tr_n("%d potion", "%d potions", Game.potions) % Game.potions


func _on_equip() -> void:
	for i in list.get_selected_items():
		Game.equip(Game.inventory[i])


func _on_drop() -> void:
	for i in list.get_selected_items():
		Game.drop(Game.inventory[i])
