extends SceneTree

func _initialize() -> void:
	call_deferred("_run")

func _run() -> void:
	var scene: PackedScene = load("res://main.tscn")
	var app = scene.instantiate()
	root.add_child(app)
	app.set_process(false)
	app.frame_times.clear()
	app.diagnostic = false
	app.elapsed = 3.0
	for i in range(60):
		app._process(1.0 / 30.0)
	var failed: bool = not app.frame_times.is_empty()
	if failed:
		printerr("FAIL: normal runtime retains diagnostic frame samples")
	else:
		app.diagnostic = true
		app.report_path = ProjectSettings.globalize_path("res://artifacts/metrics-test.json")
		app._process(1.0 / 30.0)
		failed = app.frame_times.size() != 1
		if failed:
			printerr("FAIL: diagnostic mode must retain its frame sample")
	print("METRICS_TESTS failures=", int(failed))
	app.queue_free()
	await process_frame
	quit(1 if failed else 0)
