extends Control

const LOCALES := ["en", "de", "fr", "pl", "ru", "ja"]

@onready var volume_label: Label = %VolumeLabel
@onready var volume: HSlider = %Volume
@onready var language_label: Label = %LanguageLabel
@onready var language: OptionButton = %LanguageOption
@onready var fullscreen: CheckButton = %Fullscreen
@onready var back: Button = %Back


func _ready() -> void:
	_relabel()
	for code in LOCALES:
		language.add_item(TranslationServer.get_locale_name(code))
	language.selected = maxi(LOCALES.find(TranslationServer.get_locale().left(2)), 0)
	language.item_selected.connect(_on_language)
	volume.value = db_to_linear(AudioServer.get_bus_volume_db(0))
	volume.value_changed.connect(func(v): AudioServer.set_bus_volume_db(0, linear_to_db(v)))
	fullscreen.button_pressed = DisplayServer.window_get_mode() == DisplayServer.WINDOW_MODE_FULLSCREEN
	fullscreen.toggled.connect(_on_fullscreen)
	back.pressed.connect(func(): get_tree().change_scene_to_file("res://scenes/main_menu.tscn"))


func _relabel() -> void:
	volume_label.text = tr("Master volume")
	language_label.text = tr("Language")
	fullscreen.text = tr("Fullscreen")
	back.text = tr("Back")


func _on_language(index: int) -> void:
	TranslationServer.set_locale(LOCALES[index])
	_relabel()


func _on_fullscreen(on: bool) -> void:
	DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_FULLSCREEN if on else DisplayServer.WINDOW_MODE_WINDOWED)
