"""Observe the launcher without injecting keyboard or mouse input."""
import ctypes as C
from ctypes import wintypes as W
import json
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "artifacts"
u = C.windll.user32
u.GetForegroundWindow.restype = W.HWND
u.GetWindowThreadProcessId.argtypes = [W.HWND, C.POINTER(W.DWORD)]
u.IsWindow.argtypes = [W.HWND]

def main():
    report = ART/"launcher-game.json"
    live = Path(str(report)+".live.json")
    report.unlink(missing_ok=True)
    live.unlink(missing_ok=True)
    previous = u.GetForegroundWindow()
    proc = subprocess.Popen([str(ROOT/"bin/WhaleGirl3D.exe"), "--seconds=4",
        "--report="+str(report), "--capture="+str(ART/"front.png")], cwd=ROOT,
        creationflags=0x08000000)
    samples = []
    ready_check = None
    game_pid = bridge_pid = 0
    started = time.monotonic()
    while proc.poll() is None and time.monotonic()-started < 65:
        owner = W.DWORD()
        hwnd = u.GetForegroundWindow()
        u.GetWindowThreadProcessId(hwnd, C.byref(owner))
        samples.append((time.monotonic(), owner.value, hwnd))
        try:
            current = json.loads(live.read_text(encoding="utf-8"))
            game_pid = current["game_pid"]
            bridge_pid = current["bridge_pid"]
            if current["bridge_connected"] and ready_check is None:
                ready_check = time.monotonic()+.5
            if ready_check and time.monotonic() >= ready_check:
                assert owner.value not in (game_pid, bridge_pid, proc.pid), "engine retained foreground after ready"
                ready_check = -1
        except (OSError, ValueError, KeyError):
            pass
        time.sleep(.005)
    proc.wait(timeout=5)
    assert proc.returncode == 0, "launcher failed"
    assert game_pid > 0 and ready_check == -1, "did not observe ready state"
    longest = 0.0
    activation_start = None
    observed = False
    for stamp, owner, hwnd in samples:
        if owner == game_pid:
            observed = True
            if activation_start is None: activation_start = stamp
        elif activation_start is not None:
            longest = max(longest, stamp-activation_start)
            activation_start = None
    result = {"launcher_exited_cleanly": True, "foreground_external_after_ready": True,
              "startup_activation_observed": observed,
              "max_observed_activation_ms": round(longest*1000,2),
              "sample_interval_ms": 5,
              "zero_activation_gate": not observed,
              "native_game_report": json.loads(report.read_text(encoding="utf-8"))}
    (ART/"focus-guard.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(json.dumps({k:v for k,v in result.items() if k!="native_game_report"}))
    assert longest < .5, "focus guard restoration exceeded 500ms"

if __name__ == "__main__":
    main()
