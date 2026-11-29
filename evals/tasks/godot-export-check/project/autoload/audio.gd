extends Node

const SFX := {
	"coin": preload("res://audio/sfx/coin.wav"),
	"jump": preload("res://audio/sfx/jump.wav"),
	"hurt": preload("res://audio/sfx/hurt.wav"),
	"key": preload("res://audio/sfx/key.wav"),
	"door": preload("res://audio/sfx/door.wav"),
	"enemy_die": preload("res://audio/sfx/enemy_die.wav"),
}
const MUSIC := {
	"forest": preload("res://audio/music/forest.wav"),
	"cave": preload("res://audio/music/cave.wav"),
}

var _music_player: AudioStreamPlayer
var _sfx_players: Array[AudioStreamPlayer] = []


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_music_player = AudioStreamPlayer.new()
	_music_player.bus = "Music"
	add_child(_music_player)
	for i in 6:
		var player := AudioStreamPlayer.new()
		player.bus = "SFX"
		add_child(player)
		_sfx_players.append(player)


func play_sfx(sound: String) -> void:
	for player in _sfx_players:
		if not player.playing:
			player.stream = SFX[sound]
			player.play()
			return


func play_music(track: String) -> void:
	if _music_player.stream == MUSIC.get(track) and _music_player.playing:
		return
	_music_player.stream = MUSIC[track]
	_music_player.play()
