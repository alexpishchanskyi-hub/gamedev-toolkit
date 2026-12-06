# Loads a saved scene independently of build_scene.gd and prints every node with its class,
# script and owner-relative path as JSON between CHECK_JSON_BEGIN and CHECK_JSON_END.
#   godot --headless --path <project> --script check_scene.gd -- res://scene.tscn
extends SceneTree


func _initialize() -> void:
	var path: String = OS.get_cmdline_user_args()[0]
	var report := {"ok": false, "nodes": {}, "groups": {}}
	var ps := ResourceLoader.load(path, "PackedScene", ResourceLoader.CACHE_MODE_IGNORE) as PackedScene
	if ps != null:
		var inst := ps.instantiate()
		if inst != null:
			report["ok"] = true
			_walk(inst, inst, ".", report)
			inst.free()
	print("CHECK_JSON_BEGIN")
	print(JSON.stringify(report))
	print("CHECK_JSON_END")
	quit()


func _walk(n: Node, root: Node, path: String, report: Dictionary) -> void:
	var s = n.get_script()
	report["nodes"][path] = {"type": n.get_class(), "script": s.resource_path if s != null else ""}
	var groups: Array = []
	for g in n.get_groups():
		groups.append(String(g))
	report["groups"][path] = groups
	for c in n.get_children():
		_walk(c, root, String(c.name) if path == "." else path + "/" + String(c.name), report)
