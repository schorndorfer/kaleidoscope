# Presses keys and moves the mouse while the walkable scene runs, then says where that left it,
# as JSON, for tests/test_godot_tours.py (the scene's own arguments after the --):
#   Godot --headless --fixed-fps 60 --path godot --script ../tools/godot_tour_input.gd -- <arguments>
extends SceneTree

const FRAMES := 60
var scene: Node
var count := 0


func _initialize() -> void:
	scene = (load("res://main.tscn") as PackedScene).instantiate()
	root.add_child(scene)


func _process(_delta: float) -> bool:
	count += 1
	if count == 5:
		for key in [KEY_W, KEY_BRACKETRIGHT, KEY_PERIOD, KEY_E, KEY_V]:
			var press := InputEventKey.new()
			press.keycode = key
			press.pressed = true
			Input.parse_input_event(press)
		for button in [MOUSE_BUTTON_LEFT, MOUSE_BUTTON_WHEEL_UP]:
			var click := InputEventMouseButton.new()
			click.button_index = button
			click.pressed = true
			Input.parse_input_event(click)
	elif count > 5 and count < FRAMES:
		var move := InputEventMouseMotion.new()
		move.relative = Vector2(5, 3)
		move.button_mask = MOUSE_BUTTON_MASK_LEFT
		Input.parse_input_event(move)
	elif count == FRAMES:
		var aerial: Camera3D = scene.aerial
		print("PL left ", JSON.stringify({
			"feet": [scene.walker.feet.x, scene.walker.feet.z],
			"walker": [scene.walker.yaw, scene.walker.pitch],
			"aerial": [aerial.center.x, aerial.center.z, aerial.yaw, aerial.pitch, aerial.distance],
			"aloft": scene.aloft, "hour": scene.hour, "day": scene.day,
			"held": Input.is_key_pressed(KEY_W),
		}))
		quit()
	return false
