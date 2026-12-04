extends SceneTree

var failures := 0

func check(value: bool, message: String) -> void:
	if not value:
		failures += 1
		printerr("FAIL: " + message)

func packet(seq: int = 1) -> Dictionary:
	return {"v": 1, "token": "test-session", "seq": seq, "left": 1, "right": 0,
		"space": 0, "enter": 0, "quiet_left": 0, "quiet_right": 0,
		"left_held": false, "right_held": false, "command": "", "hook": true}

func _initialize() -> void:
	if not FileAccess.file_exists("res://scripts/input_state.gd"):
		printerr("FAIL: input-state feature missing")
		quit(1)
		return
	var script: Script = load("res://scripts/input_state.gd")
	var s = script.new("test-session")
	check(s.apply_packet(packet(), 0.0), "valid packet accepted")
	check(s.left_active and not s.right_active, "left feedback is distinct")
	check(not s.apply_packet(packet(), 0.1), "duplicate rejected")
	var invalids: Array = [{"token": "other"}, {"v": 2}, {"left": -1},
		{"left": 129}, {"left": "1"}, {"left_held": 1}, {"command": "execute"},
		{"seq": 2.5}, {"right": INF}, {"hook": "true"}]
	for change in invalids:
		var bad := packet(2)
		bad.merge(change, true)
		check(not s.apply_packet(bad, 0.1), "reject invalid: " + str(change))
	var missing := packet(2)
	missing.erase("space")
	check(not s.apply_packet(missing, 0.1), "missing field rejected")
	check(s.last_seq == 1, "invalid packets do not consume sequence")
	s.advance(0.3)
	check(not s.left_active, "feedback expires")
	var paused := packet(2)
	paused.command = "pause"
	check(s.apply_packet(paused, 0.4), "pause accepted")
	check(s.paused and not s.left_active, "pause clears input")
	check(s.apply_packet(packet(3), 0.5) and not s.left_active, "paused input ignored")
	paused.seq = 4
	check(s.apply_packet(paused, 0.6), "resume accepted")
	check(not s.paused and not s.left_active, "resume does not replay")
	var held := packet(5)
	held.left = 0
	held.right_held = true
	check(s.apply_packet(held, 0.7) and s.right_active, "held key feedback")
	s.advance(2.0)
	check(not s.right_active and not s.connected, "lost bridge clears held state")
	print("STATE_TESTS failures=", failures)
	quit(0 if failures == 0 else 1)
