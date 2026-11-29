extends Control

@onready var message: Label = $Message


func try_buy(item_key: String, price: int, gold: int) -> bool:
	if gold < price:
		message.text = tr("SHOP_NOT_ENOUGH") % (price - gold)
		return false
	message.text = tr("SHOP_BOUGHT").format({"item": tr("ITEM_%s_NAME" % item_key)})
	return true


func describe(item_key: String, value: int) -> String:
	return "%s\n%s" % [tr("ITEM_%s_NAME" % item_key), tr("SHOP_PRICE") % value]
