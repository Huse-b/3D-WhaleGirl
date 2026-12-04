extends Node3D

var model: Node3D
var pivot: Node3D
var camera: Camera3D
var state
var udp := PacketPeerUDP.new()
var token := ""
var bridge_pid := -1
var bridge_address_port := 0
var caption: Label
var left_indicator: ColorRect
var right_indicator: ColorRect
var pause_button: Button
var pass_button: Button
var drag_window := false
var rotate_model := false
var drag_offset := Vector2i.ZERO
var zoom := 2.75
var frame_times: Array[float] = []
var elapsed := 0.0
var report_path := ""
var capture_path := ""
var finish_after := 0.0
var view_angle := 0.0
var skip_bridge := false
var diagnostic := false
var first_bridge_ms := -1
var rejected_packets := 0
var last_sent := 0.0
var observed_left := 0
var observed_right := 0
var last_live := 0.0
var observed_commands: Array[String] = []

func _ready() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--report="):
			report_path = arg.trim_prefix("--report=")
			diagnostic = true
		elif arg.begins_with("--capture="):
			capture_path = arg.trim_prefix("--capture=")
		elif arg.begins_with("--seconds="):
			finish_after = float(arg.trim_prefix("--seconds="))
		elif arg.begins_with("--angle="):
			view_angle = float(arg.trim_prefix("--angle="))
		elif arg == "--no-bridge":
			skip_bridge = true
	Engine.max_fps = 30
	get_window().title = "WhaleGirl3D Prototype"
	get_viewport().transparent_bg = true
	DisplayServer.window_set_flag(DisplayServer.WINDOW_FLAG_TRANSPARENT, true)
	DisplayServer.window_set_flag(DisplayServer.WINDOW_FLAG_BORDERLESS, true)
	DisplayServer.window_set_flag(DisplayServer.WINDOW_FLAG_ALWAYS_ON_TOP, true)
	DisplayServer.window_set_flag(DisplayServer.WINDOW_FLAG_NO_FOCUS, true)
	var screen_rect := DisplayServer.screen_get_usable_rect()
	DisplayServer.window_set_position(screen_rect.position + screen_rect.size - Vector2i(470, 570))
	token = Crypto.new().generate_random_bytes(16).hex_encode()
	state = load("res://scripts/input_state.gd").new(token)
	var err := udp.bind(0, "127.0.0.1")
	if err != OK:
		push_error("Cannot bind local input bridge: " + str(err))
		get_tree().quit(2)
		return
	_build_scene()
	_build_controls()
	if not skip_bridge and DisplayServer.get_name() != "headless":
		_start_bridge()
	if not capture_path.is_empty() and finish_after <= 0.0:
		finish_after = 4.0

func _build_scene() -> void:
	var world := WorldEnvironment.new()
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color(0, 0, 0, 0)
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.84, 0.88, 1.0)
	env.ambient_light_energy = 0.75
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	world.environment = env
	add_child(world)
	var light := DirectionalLight3D.new()
	light.rotation_degrees = Vector3(-32, -28, 0)
	light.light_energy = 1.8
	add_child(light)
	var fill := DirectionalLight3D.new()
	fill.rotation_degrees = Vector3(-15, 145, 0)
	fill.light_energy = 0.7
	add_child(fill)
	pivot = Node3D.new()
	add_child(pivot)
	var packed: PackedScene = load("res://assets/whale.glb")
	if packed == null:
		push_error("Runtime GLB is unavailable")
		get_tree().quit(3)
		return
	model = packed.instantiate()
	pivot.add_child(model)
	pivot.rotation_degrees.y = view_angle
	camera = Camera3D.new()
	camera.projection = Camera3D.PROJECTION_ORTHOGONAL
	camera.size = zoom
	camera.position = Vector3(0, 0.03, 3.5)
	add_child(camera)
	camera.look_at(Vector3(0, -0.10, 0))
	camera.current = true

func _button(text: String, action: Callable) -> Button:
	var button := Button.new()
	button.text = text
	button.custom_minimum_size = Vector2(72, 30)
	button.pressed.connect(action)
	return button

func _build_controls() -> void:
	var layer := CanvasLayer.new()
	add_child(layer)
	var panel := PanelContainer.new()
	panel.position = Vector2(12, 445)
	panel.size = Vector2(416, 88)
	var style := StyleBoxFlat.new()
	style.bg_color = Color(0.035, 0.055, 0.09, 0.88)
	style.set_corner_radius_all(10)
	style.content_margin_left = 9
	style.content_margin_right = 9
	style.content_margin_top = 7
	style.content_margin_bottom = 7
	panel.add_theme_stylebox_override("panel", style)
	var theme := Theme.new()
	var font := SystemFont.new()
	font.font_names = PackedStringArray(["Microsoft YaHei UI", "Segoe UI"])
	theme.default_font = font
	theme.default_font_size = 12
	panel.theme = theme
	layer.add_child(panel)
	var box := VBoxContainer.new()
	box.add_theme_constant_override("separation", 6)
	panel.add_child(box)
	var row := HBoxContainer.new()
	box.add_child(row)
	left_indicator = ColorRect.new()
	right_indicator = ColorRect.new()
	for indicator in [left_indicator, right_indicator]:
		indicator.custom_minimum_size = Vector2(8, 16)
	row.add_child(left_indicator)
	row.add_child(right_indicator)
	caption = Label.new()
	caption.text = "实时3D原型 · 输入助手启动中"
	row.add_child(caption)
	var buttons := HBoxContainer.new()
	buttons.add_theme_constant_override("separation", 7)
	box.add_child(buttons)
	buttons.add_child(_button("左侧", func(): pivot.rotation_degrees.y = -65))
	buttons.add_child(_button("正面", func(): pivot.rotation_degrees.y = 0))
	buttons.add_child(_button("右侧", func(): pivot.rotation_degrees.y = 65))
	pause_button = _button("暂停", _toggle_pause)
	buttons.add_child(pause_button)
	pass_button = _button("穿透", _toggle_passthrough)
	buttons.add_child(pass_button)

func _start_bridge() -> void:
	var path := ProjectSettings.globalize_path("res://bin/InputBridge.exe")
	if not FileAccess.file_exists(path):
		push_warning("Input bridge executable is missing")
		return
	bridge_pid = OS.create_process(path, PackedStringArray([str(OS.get_process_id()), str(udp.get_local_port()), token]), false)

func _toggle_pause() -> void:
	state.paused = not state.paused
	state.clear_feedback()
	_publish_state()

func _toggle_passthrough() -> void:
	if not state.connected:
		caption.text = "输入助手未连接，暂不能启用穿透"
		return
	state.pass_through = not state.pass_through
	_apply_window_state()
	_publish_state()

func _apply_window_state() -> void:
	DisplayServer.window_set_flag(DisplayServer.WINDOW_FLAG_MOUSE_PASSTHROUGH, state.pass_through)

func _publish_state() -> void:
	if bridge_address_port <= 0:
		return
	udp.set_dest_address("127.0.0.1", bridge_address_port)
	var reply := "STATE|%s|%d|%d" % [token, int(state.paused), int(state.pass_through)]
	udp.put_packet(reply.to_utf8_buffer())

func _process(delta: float) -> void:
	if state == null:
		return
	elapsed += delta
	if elapsed > 2.0:
		frame_times.append(delta * 1000)
	while udp.get_available_packet_count() > 0:
		var bytes := udp.get_packet()
		if udp.get_packet_ip() != "127.0.0.1" or bytes.size() > 2048:
			rejected_packets += 1
			continue
		var data: Variant = JSON.parse_string(bytes.get_string_from_utf8())
		if not data is Dictionary or not state.apply_packet(data, elapsed):
			rejected_packets += 1
			continue
		bridge_address_port = udp.get_packet_port()
		if diagnostic and not state.last_command.is_empty():
			observed_commands.append(state.last_command)
		if diagnostic and not state.paused:
			observed_left += int(data.left)
			observed_right += int(data.right)
		if first_bridge_ms < 0:
			first_bridge_ms = int(elapsed * 1000)
		if state.last_command == "restore":
			DisplayServer.window_set_position(DisplayServer.screen_get_usable_rect().position + Vector2i(40, 40))
			pivot.rotation_degrees.y = 0
		elif state.last_command == "quit":
			get_tree().quit()
		_apply_window_state()
		_publish_state()
	state.advance(elapsed)
	if not state.connected and state.pass_through:
		state.pass_through = false
		_apply_window_state()
	if elapsed - last_sent > 0.2:
		last_sent = elapsed
		_publish_state()
	left_indicator.color = Color("#61d2f2") if state.left_active else Color("#263b50")
	right_indicator.color = Color("#bdadff") if state.right_active else Color("#263b50")
	pause_button.text = "恢复" if state.paused else "暂停"
	pass_button.text = "可点击" if state.pass_through else "穿透"
	if state.paused:
		caption.text = "已暂停输入反馈 · 真实网格，骨骼动作待制作"
	elif state.connected and state.hook_ok:
		caption.text = "实时3D · 左右输入灯已连接 · 托盘可恢复"
	else:
		caption.text = "实时3D · 输入助手未连接（可继续查看模型）"
	if diagnostic and elapsed - last_live > 0.1:
		last_live = elapsed
		var live := FileAccess.open(report_path + ".live.json", FileAccess.WRITE)
		if live:
			live.store_string(JSON.stringify({"bridge_pid": bridge_pid, "bridge_connected": state.connected, "paused": state.paused, "observed_left": observed_left, "observed_right": observed_right, "pass_through": state.pass_through, "window_pass_flag": DisplayServer.window_get_flag(DisplayServer.WINDOW_FLAG_MOUSE_PASSTHROUGH), "commands": observed_commands}))
	if finish_after > 0.0 and elapsed >= finish_after:
		finish_after = 0.0
		_finish_diagnostic()

func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseButton:
		if event.button_index == MOUSE_BUTTON_LEFT:
			drag_window = event.pressed
			drag_offset = DisplayServer.mouse_get_position() - DisplayServer.window_get_position()
		elif event.button_index == MOUSE_BUTTON_RIGHT:
			rotate_model = event.pressed
		elif event.pressed and event.button_index in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN]:
			zoom = clampf(zoom + (-0.15 if event.button_index == MOUSE_BUTTON_WHEEL_UP else 0.15), 2.1, 4.2)
			camera.size = zoom
	elif event is InputEventMouseMotion:
		if drag_window:
			DisplayServer.window_set_position(DisplayServer.mouse_get_position() - drag_offset)
		elif rotate_model:
			pivot.rotate_y(event.relative.x * 0.012)

func _finish_diagnostic() -> void:
	if not capture_path.is_empty() and DisplayServer.get_name() != "headless":
		await RenderingServer.frame_post_draw
		var capture := get_viewport().get_texture().get_image()
		capture.save_png(capture_path)
	if not report_path.is_empty():
		var report := {
			"display_server": DisplayServer.get_name(),
			"model_loaded": is_instance_valid(model),
			"transparent_viewport": get_viewport().transparent_bg,
			"transparent_window": DisplayServer.window_get_flag(DisplayServer.WINDOW_FLAG_TRANSPARENT),
			"always_on_top": DisplayServer.window_get_flag(DisplayServer.WINDOW_FLAG_ALWAYS_ON_TOP),
			"no_focus": DisplayServer.window_get_flag(DisplayServer.WINDOW_FLAG_NO_FOCUS),
			"bridge_pid": bridge_pid,
			"bridge_connected": state.connected,
			"keyboard_hook": state.hook_ok,
			"bridge_first_packet_ms": first_bridge_ms,
			"rejected_packets": rejected_packets,
			"observed_left": observed_left,
			"observed_right": observed_right,
			"sample_frames": frame_times.size(),
			"frame_ms_mean": _mean_frame(),
			"frame_ms_max": frame_times.max() if not frame_times.is_empty() else 0,
			"renderer_objects": Performance.get_monitor(Performance.RENDER_TOTAL_OBJECTS_IN_FRAME),
			"renderer_primitives": Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME),
			"process_static_memory_mb": Performance.get_monitor(Performance.MEMORY_STATIC) / 1048576.0,
			"elapsed_seconds": elapsed
		}
		var file := FileAccess.open(report_path, FileAccess.WRITE)
		if file:
			file.store_string(JSON.stringify(report, "\t"))
	get_tree().quit()

func _mean_frame() -> float:
	if frame_times.is_empty():
		return 0.0
	var total := 0.0
	for value in frame_times:
		total += value
	return total / frame_times.size()

func _exit_tree() -> void:
	udp.close()
