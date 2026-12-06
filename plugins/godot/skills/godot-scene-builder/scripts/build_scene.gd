# Builds a Godot scene from a JSON spec through Godot itself and saves it with ResourceSaver,
# so the file is valid for this Godot version and every type, property, script and res://
# path is checked. Collects every problem first and saves nothing if there is one.
#
#   godot --headless --path . --script build_scene.gd -- spec.json res://scenes/level.tscn
#
# Options after the two paths: --force (overwrite an existing file), --check (validate and
# build in memory, save nothing), --json (also print a report between SCENE_JSON_BEGIN and
# SCENE_JSON_END). Relative paths are relative to the project folder: --path changes into it.
# Exit codes: 0 saved (or valid with --check), 1 problems in the spec, 2 wrong arguments.
extends SceneTree

const NODE_KEYS := ["name", "type", "scene", "script", "properties", "groups", "children"]
const RESOURCE_KEYS := ["type", "properties"]
const RESERVED_NODE_PROPS := ["script", "name", "owner", "scene_file_path"]
const RESERVED_RESOURCE_PROPS := ["script", "resource_path"]
# ClassDB.APIType values, compared by number because Godot 4.3 has no class_get_api_type.
const API_EDITOR := 1
const API_EDITOR_EXTENSION := 3
const USAGE_SKIP := PROPERTY_USAGE_CATEGORY | PROPERTY_USAGE_GROUP | PROPERTY_USAGE_SUBGROUP
const USAGE_SAVED := PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR

var errors: Array = []
var global_classes := {}  # class_name -> script path
var owned_nodes: Array = []  # every node the spec creates except the root
var node_refs: Array = []  # [node, property, path, wanted type, label], set once the tree exists


func _initialize() -> void:
	quit(_main())


func _main() -> int:
	var force := false
	var check_only := false
	var as_json := false
	var positional: Array = []
	for a in OS.get_cmdline_user_args():
		if a == "--force":
			force = true
		elif a == "--check":
			check_only = true
		elif a == "--json":
			as_json = true
		elif a.begins_with("--"):
			return _usage("unknown option " + a)
		else:
			positional.append(a)
	if positional.size() != 2:
		return _usage("expected a spec file and an output path")
	var spec_path: String = positional[0]
	var out_path := _to_res_path(positional[1])
	if out_path == "":
		return _usage("the output path must be inside the project, like res://scenes/level.tscn")
	if not (out_path.ends_with(".tscn") or out_path.ends_with(".scn")):
		return _usage("the output path must end in .tscn or .scn")
	if FileAccess.file_exists(out_path) and not force and not check_only:
		return _usage(out_path + " already exists; pass --force to overwrite it")

	var text := FileAccess.get_file_as_string(spec_path)
	if text == "" and FileAccess.get_open_error() != OK:
		return _usage("cannot read " + spec_path)
	var json := JSON.new()
	if json.parse(text) != OK:
		return _usage("%s line %d: %s" % [spec_path, json.get_error_line(), json.get_error_message()])
	var spec = json.data
	if typeof(spec) != TYPE_DICTIONARY or not spec.has("root"):
		return _usage('the spec must be a JSON object with a "root" node')

	for c in ProjectSettings.get_global_class_list():
		global_classes[String(c["class"])] = String(c["path"])

	_check_keys(spec, ["root"], "spec", "")
	var root := _build_node(spec["root"], "")
	var nodes: Array = []
	var saved := false
	if root != null:
		for n in owned_nodes:
			if is_instance_valid(n) and root.is_ancestor_of(n):
				n.owner = root
		_resolve_node_refs()
	if root != null and errors.is_empty():
		var packed := PackedScene.new()
		var err := packed.pack(root)
		if err != OK:
			_error(String(root.name), "save-failed", "Godot could not pack the scene (error %d)" % err)
		elif check_only:
			_collect(root, root, ".", nodes)
		else:
			var dir := out_path.get_base_dir()
			if not DirAccess.dir_exists_absolute(dir):
				DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(dir))
			err = ResourceSaver.save(packed, out_path)
			if err != OK:
				_error(String(root.name), "save-failed", "could not save %s (error %d)" % [out_path, err])
			else:
				saved = true
				nodes = _verify(out_path)
	if root != null:
		root.free()
	_report(out_path, saved, check_only, nodes, as_json)
	return 0 if errors.is_empty() else 1


# ---------------------------------------------------------------- nodes

func _build_node(spec, parent_path: String) -> Node:
	var label := parent_path if parent_path != "" else "root"
	if typeof(spec) != TYPE_DICTIONARY:
		_error(label, "bad-spec", "a node must be a JSON object, got " + JSON.stringify(spec))
		return null
	var node_name = spec.get("name")
	if typeof(node_name) != TYPE_STRING or node_name == "":
		_error(label, "bad-name", 'every node needs a "name"')
		return null
	var path: String = node_name if parent_path == "" else parent_path + "/" + node_name
	_check_keys(spec, NODE_KEYS, path, '; node properties go under "properties"')
	var valid_name: String = node_name.validate_node_name()
	if valid_name != node_name:
		_error(path, "bad-name", 'node names can\'t contain . : @ / " or %%; try "%s"' % valid_name)
		return null
	if spec.has("type") == spec.has("scene"):
		_error(path, "bad-spec", 'give each node either "type" (a class) or "scene" (a res:// path to instance)')
		return null

	var node: Node = null
	if spec.has("scene"):
		node = _instance_scene(spec["scene"], path)
	else:
		node = _new_node(spec["type"], path, spec.has("script"))
	if node == null:
		return null
	node.name = node_name
	if parent_path != "":
		owned_nodes.append(node)
	if spec.has("script"):
		_apply_script(node, spec["script"], path)
	if spec.has("properties"):
		_apply_properties(node, spec["properties"], path, RESERVED_NODE_PROPS)
	if spec.has("groups"):
		var groups = spec["groups"]
		if typeof(groups) != TYPE_ARRAY:
			_error(path, "bad-spec", '"groups" must be an array of strings')
		else:
			for g in groups:
				if typeof(g) != TYPE_STRING or g == "":
					_error(path, "bad-spec", "group names must be non-empty strings, got " + JSON.stringify(g))
				else:
					node.add_to_group(g, true)
	if spec.has("children"):
		var kids = spec["children"]
		if typeof(kids) != TYPE_ARRAY:
			_error(path, "bad-spec", '"children" must be an array of nodes')
		else:
			for kid_spec in kids:
				var child := _build_node(kid_spec, path)
				if child == null:
					continue
				if node.has_node(NodePath(String(child.name))):
					_error(path + "/" + String(child.name), "duplicate-name",
						"%s already has a child named %s; Godot would silently rename one of them" % [path, child.name])
					child.free()
					continue
				node.add_child(child)
	return node


func _new_node(type_v, path: String, has_script: bool) -> Node:
	if typeof(type_v) != TYPE_STRING or type_v == "":
		_error(path, "bad-spec", '"type" must be a class name like "Sprite2D"')
		return null
	var t: String = type_v
	if ClassDB.class_exists(t):
		if not ClassDB.is_parent_class(t, "Node"):
			var hint := ""
			if ClassDB.is_parent_class(t, "Resource"):
				hint = "; it's a Resource: set it as a property value, like {\"type\": \"%s\", \"properties\": {...}}" % t
			_error(path, "not-a-node", t + " is not a Node type" + hint)
			return null
		if _is_editor_class(t):
			_error(path, "editor-only-type", t + " exists only in the editor; exported games can't load it")
			return null
		if not ClassDB.can_instantiate(t):
			_error(path, "abstract-type", "%s can't be created directly (it's abstract); use a class that extends it" % t)
			return null
		return ClassDB.instantiate(t)
	if global_classes.has(t):
		var scr := _load_script_class(t, path)
		if scr == null:
			return null
		var base := String(scr.get_instance_base_type())
		if not ClassDB.is_parent_class(base, "Node"):
			_error(path, "not-a-node", "%s extends %s, which is not a Node" % [t, base])
			return null
		if has_script:
			_error(path, "bad-spec", '%s already has its script; drop "script" or use the base type' % t)
			return null
		var n: Node = ClassDB.instantiate(base)
		n.set_script(scr)
		return n
	var names: Array = Array(ClassDB.get_inheriters_from_class("Node")) + global_classes.keys()
	_error(path, "unknown-type", "unknown node type %s%s" % [t, _suggest(t, names)])
	return null


func _instance_scene(path_v, path: String) -> Node:
	var res := _load_resource(path_v, path + " scene", "PackedScene")
	if res == null:
		return null
	var inst := (res as PackedScene).instantiate(PackedScene.GEN_EDIT_STATE_INSTANCE)
	if inst == null:
		_error(path, "load-failed", "%s could not be instanced" % path_v)
	return inst


func _apply_script(node: Node, v, path: String) -> void:
	var res := _load_resource(v, path + " script", "Script")
	if res == null:
		return
	var scr := res as Script
	if not scr.can_instantiate():
		_error(path, "script-error", "%s has errors or is abstract; see Godot's messages above" % v)
		return
	var base := String(scr.get_instance_base_type())
	if not node.is_class(base):
		_error(path, "script-mismatch", "%s extends %s, but the node is a %s" % [v, base, node.get_class()])
		return
	node.set_script(scr)


func _resolve_node_refs() -> void:
	for ref in node_refs:
		var node: Node = ref[0]
		var target := node.get_node_or_null(NodePath(ref[2]))
		if target == null:
			_error(ref[4], "bad-value", "no node at %s relative to this node" % ref[2])
		elif ref[3] != "" and not _is_any(target, ref[3]):
			_error(ref[4], "wrong-type", "%s is a %s, but %s takes %s" % [ref[2], target.get_class(), ref[1], ref[3]])
		else:
			node.set(ref[1], target)


# ---------------------------------------------------------------- properties and values

func _apply_properties(obj: Object, props, path: String, reserved: Array) -> void:
	if typeof(props) != TYPE_DICTIONARY:
		_error(path, "bad-spec", '"properties" must be a JSON object')
		return
	var infos := {}
	for p in obj.get_property_list():
		if not (p.usage & USAGE_SKIP):
			infos[p.name] = p
	var saved_names: Array = []
	for k in infos:
		if infos[k].usage & USAGE_SAVED:
			saved_names.append(k)
	for key in props:
		var label := path + "." + String(key)
		if key in reserved:
			var use := '"name"' if key == "name" else '"script"'
			_error(label, "bad-spec", "%s can't be set as a property here; use the %s key" % [key, use])
			continue
		if not infos.has(key):
			_error(label, "unknown-property", "%s has no property %s%s" % [_type_label(obj), key, _suggest(key, saved_names)])
			continue
		var info: Dictionary = infos[key]
		# rotation_degrees isn't stored itself but sets rotation, which is.
		var stored_alias: bool = String(key).ends_with("_degrees") and infos.has(String(key).trim_suffix("_degrees")) \
				and infos[String(key).trim_suffix("_degrees")].usage & PROPERTY_USAGE_STORAGE
		if not (info.usage & USAGE_SAVED) and not stored_alias:
			var why := "it only exists at runtime"
			if info.usage & PROPERTY_USAGE_SCRIPT_VARIABLE:
				why = "a script variable needs @export"
			elif String(key).begins_with("global_") and infos.has(String(key).trim_prefix("global_")):
				why = "set %s instead, relative to the parent" % String(key).trim_prefix("global_")
			_error(label, "not-stored", "%s is not saved in scene files (%s)" % [key, why])
			continue
		var v = props[key]
		if info.type == TYPE_OBJECT and info.hint == PROPERTY_HINT_NODE_TYPE:
			if typeof(v) != TYPE_STRING or v == "" or not (obj is Node):
				_bad(label, v, 'a node path relative to this node, like "../Player"')
			else:
				node_refs.append([obj, key, v, info.hint_string, label])
			continue
		var conv := _convert(v, info, label, obj.get(key))
		if conv[0]:
			obj.set(key, conv[1])


func _convert(v, info: Dictionary, label: String, current) -> Array:
	var t: int = info.type
	var vt := typeof(v)
	match t:
		TYPE_NIL:
			return [true, v]
		TYPE_BOOL:
			if vt == TYPE_BOOL:
				return [true, v]
		TYPE_INT:
			if vt == TYPE_STRING and info.hint == PROPERTY_HINT_ENUM:
				return _enum_value(v, info, label)
			if (vt == TYPE_FLOAT and v == floorf(v)) or vt == TYPE_INT:
				return [true, int(v)]
		TYPE_FLOAT:
			if vt == TYPE_FLOAT or vt == TYPE_INT:
				return [true, float(v)]
		TYPE_STRING:
			if vt == TYPE_STRING:
				return [true, v]
		TYPE_STRING_NAME:
			if vt == TYPE_STRING:
				return [true, StringName(v)]
		TYPE_NODE_PATH:
			if vt == TYPE_STRING:
				return [true, NodePath(v)]
		TYPE_VECTOR2, TYPE_VECTOR3, TYPE_VECTOR4, TYPE_RECT2:
			var n: int = {TYPE_VECTOR2: 2, TYPE_VECTOR3: 3, TYPE_VECTOR4: 4, TYPE_RECT2: 4}[t]
			if _is_numbers(v, n, false):
				return [true, _make_vector(t, v)]
			return _bad(label, v, "an array of %d numbers" % n)
		TYPE_VECTOR2I, TYPE_VECTOR3I, TYPE_VECTOR4I, TYPE_RECT2I:
			var n: int = {TYPE_VECTOR2I: 2, TYPE_VECTOR3I: 3, TYPE_VECTOR4I: 4, TYPE_RECT2I: 4}[t]
			if _is_numbers(v, n, true):
				return [true, _make_vector(t, v)]
			return _bad(label, v, "an array of %d whole numbers" % n)
		TYPE_COLOR:
			return _color_value(v, label)
		TYPE_OBJECT:
			return _object_value(v, info, label)
		TYPE_DICTIONARY:
			if vt == TYPE_DICTIONARY:
				return [true, v]
		TYPE_ARRAY:
			if vt == TYPE_ARRAY:
				return _array_value(v, label, current)
		TYPE_PACKED_STRING_ARRAY:
			if vt == TYPE_ARRAY and v.all(func(x): return typeof(x) == TYPE_STRING):
				return [true, PackedStringArray(v)]
		TYPE_PACKED_INT32_ARRAY, TYPE_PACKED_INT64_ARRAY:
			if vt == TYPE_ARRAY and _is_numbers(v, v.size(), true):
				return [true, PackedInt32Array(v) if t == TYPE_PACKED_INT32_ARRAY else PackedInt64Array(v)]
		TYPE_PACKED_FLOAT32_ARRAY, TYPE_PACKED_FLOAT64_ARRAY:
			if vt == TYPE_ARRAY and _is_numbers(v, v.size(), false):
				return [true, PackedFloat32Array(v) if t == TYPE_PACKED_FLOAT32_ARRAY else PackedFloat64Array(v)]
		TYPE_PACKED_VECTOR2_ARRAY, TYPE_PACKED_VECTOR3_ARRAY:
			var n := 2 if t == TYPE_PACKED_VECTOR2_ARRAY else 3
			if vt == TYPE_ARRAY and v.all(func(x): return _is_numbers(x, n, false)):
				if n == 2:
					var out := PackedVector2Array()
					for x in v:
						out.append(Vector2(x[0], x[1]))
					return [true, out]
				var out3 := PackedVector3Array()
				for x in v:
					out3.append(Vector3(x[0], x[1], x[2]))
				return [true, out3]
			return _bad(label, v, "an array of [%s] points" % ("x, y" if n == 2 else "x, y, z"))
		TYPE_PACKED_COLOR_ARRAY:
			if vt == TYPE_ARRAY:
				var out := PackedColorArray()
				for i in v.size():
					var c := _color_value(v[i], "%s[%d]" % [label, i])
					if not c[0]:
						return [false, null]
					out.append(c[1])
				return [true, out]
		_:
			_error(label, "unsupported-type",
				"%s properties can't be set from a spec; set this one in code or in the editor" % type_string(t))
			return [false, null]
	return _bad(label, v, _expected_name(t))


func _make_vector(t: int, a: Array):
	match t:
		TYPE_VECTOR2: return Vector2(a[0], a[1])
		TYPE_VECTOR2I: return Vector2i(int(a[0]), int(a[1]))
		TYPE_VECTOR3: return Vector3(a[0], a[1], a[2])
		TYPE_VECTOR3I: return Vector3i(int(a[0]), int(a[1]), int(a[2]))
		TYPE_VECTOR4: return Vector4(a[0], a[1], a[2], a[3])
		TYPE_VECTOR4I: return Vector4i(int(a[0]), int(a[1]), int(a[2]), int(a[3]))
		TYPE_RECT2: return Rect2(a[0], a[1], a[2], a[3])
		TYPE_RECT2I: return Rect2i(int(a[0]), int(a[1]), int(a[2]), int(a[3]))
	return null


func _color_value(v, label: String) -> Array:
	if typeof(v) == TYPE_STRING:
		# from_string returns the fallback when it can't parse; two fallbacks tell the cases apart.
		var a := Color.from_string(v, Color(0, 0, 0, 0))
		var b := Color.from_string(v, Color(1, 1, 1, 1))
		if a == b:
			return [true, a]
	elif _is_numbers(v, 3, false) or _is_numbers(v, 4, false):
		return [true, Color(v[0], v[1], v[2], v[3] if v.size() == 4 else 1.0)]
	return _bad(label, v, 'a color: "#rrggbb", a name like "red", or [r, g, b, a] from 0 to 1')


func _object_value(v, info: Dictionary, label: String) -> Array:
	var want: String = info.hint_string if info.hint == PROPERTY_HINT_RESOURCE_TYPE else ""
	var res: Resource = null
	match typeof(v):
		TYPE_NIL:
			return [true, null]
		TYPE_STRING:
			res = _load_resource(v, label, "")
		TYPE_DICTIONARY:
			res = _new_resource(v, label)
		_:
			return _bad(label, v, 'a res:// path or a new resource like {"type": "CircleShape2D", "properties": {...}}')
	if res == null:
		return [false, null]
	if want != "" and not _is_any(res, want):
		_error(label, "wrong-type", "this property takes %s, not %s" % [want, _type_label(res)])
		return [false, null]
	return [true, res]


func _new_resource(d: Dictionary, label: String) -> Resource:
	_check_keys(d, RESOURCE_KEYS, label, "; resource properties go under \"properties\"")
	var t = d.get("type")
	if typeof(t) != TYPE_STRING or t == "":
		_error(label, "bad-spec", 'a new resource needs "type", like {"type": "RectangleShape2D", "properties": {"size": [32, 32]}}')
		return null
	var res: Resource = null
	if ClassDB.class_exists(t):
		if not ClassDB.is_parent_class(t, "Resource"):
			_error(label, "not-a-resource", "%s is not a Resource type" % t)
		elif _is_editor_class(t) or not ClassDB.can_instantiate(t):
			_error(label, "abstract-type", "%s can't be created here (abstract or editor-only); use a class that extends it" % t)
		else:
			res = ClassDB.instantiate(t)
	elif global_classes.has(t):
		var scr := _load_script_class(t, label)
		if scr != null:
			var base := String(scr.get_instance_base_type())
			if not ClassDB.is_parent_class(base, "Resource"):
				_error(label, "not-a-resource", "%s extends %s, which is not a Resource" % [t, base])
			else:
				res = ClassDB.instantiate(base)
				res.set_script(scr)
	else:
		var names: Array = Array(ClassDB.get_inheriters_from_class("Resource")) + global_classes.keys()
		_error(label, "unknown-type", "unknown resource type %s%s" % [t, _suggest(t, names)])
	if res != null and d.has("properties"):
		_apply_properties(res, d["properties"], label, RESERVED_RESOURCE_PROPS)
	return res


func _array_value(v: Array, label: String, current) -> Array:
	if typeof(current) != TYPE_ARRAY or not current.is_typed():
		return [true, v]
	var bt: int = current.get_typed_builtin()
	var cn: StringName = current.get_typed_class_name()
	var sc = current.get_typed_script()
	if bt == TYPE_OBJECT and ClassDB.is_parent_class(cn, "Node"):
		_error(label, "unsupported-type", "arrays of nodes can't be set from a spec; set this one in the editor")
		return [false, null]
	var hint_string := String(cn)
	if sc != null:
		for k in global_classes:
			if global_classes[k] == sc.resource_path:
				hint_string = k
	var el_info := {"type": bt, "hint": PROPERTY_HINT_RESOURCE_TYPE if bt == TYPE_OBJECT else PROPERTY_HINT_NONE,
		"hint_string": hint_string, "usage": PROPERTY_USAGE_STORAGE}
	var out: Array = []
	var ok := true
	for i in v.size():
		var r := _convert(v[i], el_info, "%s[%d]" % [label, i], null)
		ok = ok and r[0]
		out.append(r[1])
	if not ok:
		return [false, null]
	return [true, Array(out, bt, cn, sc)]


func _enum_value(v: String, info: Dictionary, label: String) -> Array:
	var names := PackedStringArray()
	var values: Array = []
	var next := 0
	for part in String(info.hint_string).split(","):
		var bits := part.split(":")
		var value := next
		if bits.size() > 1:
			value = bits[1].to_int()
		names.append(bits[0].strip_edges())
		values.append(value)
		next = value + 1
	var key := _norm(v)
	for i in names.size():
		if _norm(names[i]) == key:
			return [true, values[i]]
	# Constant names work too: "PROCESS_MODE_ALWAYS" ends with "Always".
	var hits: Array = []
	for i in names.size():
		var n := _norm(names[i])
		if n != "" and key.ends_with(n):
			hits.append(i)
	if hits.size() == 1:
		return [true, values[hits[0]]]
	_error(label, "bad-value", "%s is not one of: %s (or use the number)" % [JSON.stringify(v), ", ".join(names)])
	return [false, null]


# ---------------------------------------------------------------- loading

func _load_resource(v, label: String, expected: String) -> Resource:
	if typeof(v) != TYPE_STRING or not (v.begins_with("res://") or v.begins_with("uid://")):
		_bad(label, v, "a res:// path")
		return null
	if not ResourceLoader.exists(v):
		if FileAccess.file_exists(v):
			_error(label, "load-failed", "%s exists but Godot can't load it; import the project first: godot --headless --path . --import" % v)
		else:
			_error(label, "missing-resource", "%s does not exist" % v)
		return null
	var res := ResourceLoader.load(v)
	if res == null:
		_error(label, "load-failed", "%s could not be loaded; see Godot's messages above" % v)
		return null
	if expected != "" and not res.is_class(expected):
		_error(label, "wrong-type", "%s is a %s, not a %s" % [v, res.get_class(), expected])
		return null
	return res


func _load_script_class(class_name_: String, label: String) -> Script:
	var scr := load(global_classes[class_name_]) as Script
	if scr == null or not scr.can_instantiate():
		_error(label, "script-error", "%s (%s) has errors or is abstract" % [class_name_, global_classes[class_name_]])
		return null
	return scr


# ---------------------------------------------------------------- checks after saving

func _verify(out_path: String) -> Array:
	var ps := ResourceLoader.load(out_path, "PackedScene", ResourceLoader.CACHE_MODE_IGNORE) as PackedScene
	if ps == null:
		_error(out_path, "load-failed", "the saved scene does not load")
		return []
	var inst := ps.instantiate()
	if inst == null:
		_error(out_path, "load-failed", "the saved scene loads but can't be instanced")
		return []
	var out: Array = []
	_collect(inst, inst, ".", out)
	inst.free()
	return out


func _collect(n: Node, scene_root: Node, path: String, out: Array) -> void:
	var entry := {"path": path, "type": n.get_class()}
	if n != scene_root and n.scene_file_path != "":
		entry["instance"] = n.scene_file_path
	var s = n.get_script()
	if s != null:
		entry["script"] = s.resource_path
	out.append(entry)
	for c in n.get_children():
		if c.owner == scene_root:
			_collect(c, scene_root, String(c.name) if path == "." else path + "/" + String(c.name), out)


# ---------------------------------------------------------------- helpers

func _is_a(obj: Object, cls: String) -> bool:
	if obj.is_class(cls):
		return true
	var want: String = global_classes.get(cls, "")
	if want == "":
		return false
	var s = obj.get_script()
	while s != null:
		if s.resource_path == want:
			return true
		s = s.get_base_script()
	return false


func _is_any(obj: Object, classes: String) -> bool:
	for cls in classes.split(","):
		if _is_a(obj, cls.strip_edges()):
			return true
	return false


func _is_editor_class(t: String) -> bool:
	if not ClassDB.has_method("class_get_api_type"):
		return false
	var api = ClassDB.call("class_get_api_type", t)
	return api == API_EDITOR or api == API_EDITOR_EXTENSION


func _is_numbers(v, n: int, whole: bool) -> bool:
	if typeof(v) != TYPE_ARRAY or v.size() != n:
		return false
	for x in v:
		if typeof(x) == TYPE_INT:
			continue
		if typeof(x) != TYPE_FLOAT or (whole and x != floorf(x)):
			return false
	return true


func _type_label(obj: Object) -> String:
	var s = obj.get_script()
	if s != null:
		for k in global_classes:
			if global_classes[k] == s.resource_path:
				return k
	return obj.get_class()


func _expected_name(t: int) -> String:
	match t:
		TYPE_BOOL: return "true or false"
		TYPE_INT: return "a whole number"
		TYPE_FLOAT: return "a number"
		TYPE_STRING, TYPE_STRING_NAME: return "a string"
		TYPE_NODE_PATH: return "a node path string"
		TYPE_DICTIONARY: return "a JSON object"
		TYPE_ARRAY: return "an array"
		TYPE_PACKED_STRING_ARRAY: return "an array of strings"
		TYPE_PACKED_INT32_ARRAY, TYPE_PACKED_INT64_ARRAY: return "an array of whole numbers"
		TYPE_PACKED_FLOAT32_ARRAY, TYPE_PACKED_FLOAT64_ARRAY: return "an array of numbers"
		TYPE_PACKED_COLOR_ARRAY: return "an array of colors"
	return type_string(t)


func _norm(s: String) -> String:
	var out := ""
	for ch in s.to_lower():
		if (ch >= "a" and ch <= "z") or (ch >= "0" and ch <= "9"):
			out += ch
	return out


func _suggest(word: String, candidates: Array) -> String:
	var best := ""
	var best_score := 0.0
	var w := word.to_lower()
	for c in candidates:
		var score := w.similarity(String(c).to_lower())
		if score > best_score:
			best_score = score
			best = String(c)
	return " (did you mean %s?)" % best if best_score >= 0.5 else ""


func _check_keys(d: Dictionary, allowed: Array, label: String, fallback: String) -> void:
	for k in d:
		if not k in allowed:
			var hint := _suggest(String(k), allowed)
			_error(label, "unknown-key", "unknown key \"%s\"%s" % [k, hint if hint != "" else fallback])


func _bad(label: String, v, expected: String) -> Array:
	_error(label, "bad-value", "expected %s, got %s" % [expected, JSON.stringify(v)])
	return [false, null]


func _to_res_path(p: String) -> String:
	p = p.replace("\\", "/")
	if p.begins_with("res://"):
		return p.simplify_path()
	if p.is_absolute_path():
		var local := ProjectSettings.localize_path(p)
		return local if local.begins_with("res://") else ""
	return ("res://" + p).simplify_path()


func _error(where: String, code: String, message: String) -> void:
	errors.append({"where": where, "code": code, "message": message})


func _usage(message: String) -> int:
	print("build_scene: " + message)
	print("usage: godot --headless --path <project> --script build_scene.gd -- <spec.json> <res://out.tscn> [--force] [--check] [--json]")
	return 2


func _report(out_path: String, saved: bool, check_only: bool, nodes: Array, as_json: bool) -> void:
	for e in errors:
		print("ERROR %s: %s [%s]" % [e["where"], e["message"], e["code"]])
	if not errors.is_empty():
		print("%d problem(s) in the spec; nothing was saved" % errors.size())
	else:
		print(("The spec is valid (--check, nothing saved): %d nodes" if check_only else "Saved " + out_path + ": %d nodes") % nodes.size())
		for n in nodes:
			var extra := ""
			if n.has("instance"):
				extra = " instance of " + n["instance"]
			elif n.has("script"):
				extra = " with " + n["script"]
			print("  %s (%s)%s" % [n["path"], n["type"], extra])
	if as_json:
		print("SCENE_JSON_BEGIN")
		print(JSON.stringify({"ok": errors.is_empty(), "saved": saved, "output": out_path, "errors": errors, "nodes": nodes}, "  "))
		print("SCENE_JSON_END")
