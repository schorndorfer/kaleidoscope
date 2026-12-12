# Runs the walkable scene at noon and at night, turned up and down, and prints its lamps, as JSON, for
# tests/test_lamps.py (the scene's own arguments after the --):
#   Godot --headless --fixed-fps 30 --path godot --script ../tools/godot_lamps.gd -- <arguments>
extends SceneTree

var scene: Node
var count := 0
var seen := []


func _initialize() -> void:
	scene = (load("res://main.tscn") as PackedScene).instantiate()
	root.add_child(scene)


func _process(_delta: float) -> bool:
	count += 1
	if count == 2:
		scene.hour = 12.0
	elif count == 5:
		seen.append(_lamps())
		scene.hour = 23.0
	elif count == 8:
		seen.append(_lamps())
		for i in range(3):  # turned up three steps by the player (pl-co2)
			_press(KEY_EQUAL)
	elif count == 11:
		seen.append(_lamps())
		for i in range(30):  # and down past out
			_press(KEY_MINUS)
	elif count == 14:
		seen.append(_lamps())
		print("PL lamps ", JSON.stringify(seen))
		print("PL level ", JSON.stringify(scene.lamps.night_level(scene.lamps.night_of(scene.day, scene.hour))))
		print("PL sways ", JSON.stringify(_swaying()))
		print("PL lampzones ", JSON.stringify(scene.lamps.zones.map(func(z: Vector4) -> Array: return [z.x, z.y, z.z, z.w])))
		quit()
	return false


func _press(key: Key) -> void:
	for pressed in [true, false]:
		var e := InputEventKey.new()
		e.keycode = key
		e.pressed = pressed
		Input.parse_input_event(e)


# The nodes whose shader moves them: near a lamp, they'd have its shadows redrawn every frame.
func _swaying() -> Array:
	var out := []
	for m in scene.find_children("*", "MeshInstance3D", true, false):
		for s in range(m.mesh.get_surface_count() if m.mesh else 0):
			var mat := m.get_surface_override_material(s) as ShaderMaterial
			if mat and mat.shader.resource_path.contains("swaying"):
				out.append(String(m.name))
	return out


func _lamps() -> Array:
	# The rooms' lamps (lamps.gd), not the drafting table's lantern (lantern.gd), lit day and night.
	return scene.lamps.lights.map(func(l: OmniLight3D) -> Dictionary:
		var p := l.global_position
		return {"at": [p.x, p.y, p.z], "on": l.visible, "energy": l.light_energy})
