extends PanelContainer

@onready var music_slider: HSlider = $Box/Music
@onready var sfx_slider: HSlider = $Box/Sfx
@onready var fullscreen: CheckBox = $Box/Fullscreen


func _ready() -> void:
	music_slider.value = db_to_linear(AudioServer.get_bus_volume_db(AudioServer.get_bus_index("Music")))
	sfx_slider.value = db_to_linear(AudioServer.get_bus_volume_db(AudioServer.get_bus_index("SFX")))
	fullscreen.button_pressed = DisplayServer.window_get_mode() == DisplayServer.WINDOW_MODE_FULLSCREEN
	music_slider.value_changed.connect(_set_bus_volume.bind("Music"))
	sfx_slider.value_changed.connect(_set_bus_volume.bind("SFX"))
	fullscreen.toggled.connect(_on_fullscreen_toggled)
	$Box/Back.pressed.connect(queue_free)


func _set_bus_volume(value: float, bus: String) -> void:
	AudioServer.set_bus_volume_db(AudioServer.get_bus_index(bus), linear_to_db(value))


func _on_fullscreen_toggled(on: bool) -> void:
	var mode := DisplayServer.WINDOW_MODE_FULLSCREEN if on else DisplayServer.WINDOW_MODE_WINDOWED
	DisplayServer.window_set_mode(mode)
