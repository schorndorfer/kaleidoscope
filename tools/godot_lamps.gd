# Runs the walkable scene at noon and at night and prints its lamps, as JSON, for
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
		print("PL lamps ", JSON.stringify(seen))
		print("PL sways ", JSON.stringify(_swaying()))
		print("PL lampzones ", JSON.stringify(scene.lamps.zones.map(func(z: Vector4) -> Array: return [z.x, z.y, z.z, z.w])))
		quit()
	return false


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
	return scene.find_children("*", "OmniLight3D", true, false).map(func(l: OmniLight3D) -> Dictionary:
		var p := l.global_position
		return {"at": [p.x, p.y, p.z], "on": l.visible, "energy": l.light_energy})
