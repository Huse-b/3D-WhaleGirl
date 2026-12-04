extends RefCounted

var token: String
var last_seq := 0
var paused := false
var pass_through := false
var connected := false
var hook_ok := false
var left_active := false
var right_active := false
var last_command := ""
var _last_seen := -INF
var _left_until := -INF
var _right_until := -INF
var _left_held := false
var _right_held := false

func _init(session_token: String) -> void:
	token = session_token

func _whole(value: Variant, minimum: int, maximum: int) -> bool:
	if typeof(value) != TYPE_INT and typeof(value) != TYPE_FLOAT:
		return false
	return is_finite(float(value)) and floor(float(value)) == float(value) and value >= minimum and value <= maximum

func clear_feedback() -> void:
	_left_until = -INF
	_right_until = -INF
	_left_held = false
	_right_held = false
	left_active = false
	right_active = false

func apply_packet(p: Dictionary, now: float) -> bool:
	if p.get("token") != token or not _whole(p.get("v"), 1, 1):
		return false
	if not _whole(p.get("seq"), 1, 2147483647) or p.seq <= last_seq:
		return false
	for key in ["left", "right", "space", "enter", "quiet_left", "quiet_right"]:
		if not _whole(p.get(key), 0, 128):
			return false
	for key in ["left_held", "right_held", "hook"]:
		if typeof(p.get(key)) != TYPE_BOOL:
			return false
	if typeof(p.get("command")) != TYPE_STRING or p.command not in ["", "pause", "passthrough", "restore", "quit"]:
		return false
	last_seq = int(p.seq)
	_last_seen = now
	connected = true
	hook_ok = p.hook
	last_command = p.command
	if last_command == "pause":
		paused = not paused
		clear_feedback()
	elif last_command == "passthrough":
		pass_through = not pass_through
	elif last_command == "restore":
		pass_through = false
	if paused or not hook_ok or last_command == "pause":
		clear_feedback()
	else:
		_left_held = p.left_held
		_right_held = p.right_held
		if p.left + p.space + p.enter + p.quiet_left > 0:
			_left_until = now + 0.18
		if p.right + p.space + p.enter + p.quiet_right > 0:
			_right_until = now + 0.18
	advance(now)
	return true

func advance(now: float) -> void:
	if now - _last_seen > 1.0:
		connected = false
		hook_ok = false
		clear_feedback()
	left_active = not paused and (_left_held or now < _left_until)
	right_active = not paused and (_right_held or now < _right_until)
