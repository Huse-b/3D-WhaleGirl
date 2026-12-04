extends SceneTree

func _initialize() -> void:
	var license_file := FileAccess.open("res://runtime/GODOT-LICENSE.txt", FileAccess.WRITE)
	license_file.store_string(Engine.get_license_text())
	license_file.close()
	var notices := FileAccess.open("res://runtime/GODOT-THIRD-PARTY.json", FileAccess.WRITE)
	notices.store_string(JSON.stringify({"copyright": Engine.get_copyright_info(), "licenses": Engine.get_license_info()}, "\t"))
	notices.close()
	quit()
