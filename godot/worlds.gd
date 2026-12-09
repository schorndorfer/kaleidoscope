# The worlds the core built, from the manifest (core/world.py): each one's place, year and
# start, and its files. Scripts ask here, so none of them names a world (pl-8xw.5).
extends RefCounted


# The folder that holds manifest.json, with a slash at its end: the web viewer's, or --assets
# <folder> (a build elsewhere: tests/plain_world.py's).
static func assets_dir() -> String:
	var argv := OS.get_cmdline_user_args()
	var at := argv.find("--assets")
	if at >= 0 and at + 1 < argv.size():
		return argv[at + 1].trim_suffix("/") + "/"
	return ProjectSettings.globalize_path("res://").path_join("../web/public/assets").simplify_path() + "/"


static func manifest(assets: String) -> Dictionary:
	return JSON.parse_string(FileAccess.get_file_as_string(assets + "manifest.json"))


# A world by id, or the first one for "". Empty, with an error naming the choices, if there's none.
static func find(assets: String, id: String = "") -> Dictionary:
	var ids := []
	for w in manifest(assets)["worlds"]:
		if id == "" or w["id"] == id:
			return w
		ids.append(w["id"])
	push_error("no world \"%s\"; worlds: %s" % [id, ", ".join(ids)])
	return {}


# The manifest's entries a world may use: its own, and those every world shares.
static func entries(assets: String, world_id: String) -> Array:
	return manifest(assets)["assets"].filter(
		func(a: Dictionary) -> bool: return a["world"] == world_id or a["world"] == "shared")


# One asset's file, or "" if the world hasn't got it.
static func path(assets: String, world_id: String, kind: String, id: String) -> String:
	for a in entries(assets, world_id):
		if a["kind"] == kind and a["id"] == id:
			return assets + String(a["path"])
	return ""


# The meshes in a loaded space that the layout says are roofs; `cutaway_only`: those the
# bird's-eye view takes off. (Godot writes a glTF node's "/" as "_".)
static func roofs(scene: Node3D, layout: Dictionary, cutaway_only: bool = false) -> Array[MeshInstance3D]:
	var names := {}
	for r in layout["roofs"]:
		if r["cutaway"] or not cutaway_only:
			names[String(r["node"]).validate_node_name()] = true
	var out: Array[MeshInstance3D] = []
	for m in scene.find_children("*", "MeshInstance3D", true, false):
		if names.has(String(m.name)):
			out.append(m)
	return out
