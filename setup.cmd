@echo off
setlocal
cd /d "%~dp0"
if not exist "runtime\Godot_v4.7.2-stable_win64_console.exe" (
  echo Missing runtime. Run: git lfs pull
  exit /b 1
)
"runtime\Godot_v4.7.2-stable_win64_console.exe" --headless --path "%~dp0." --editor --import --quit
if errorlevel 1 exit /b 1
echo Model import complete. Start launch.cmd.
