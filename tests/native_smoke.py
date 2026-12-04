"""Exercise the real Windows window, local keyboard hook and recovery path.
Only inject A/P into an input sink owned by this Python process; never into
the user's foreground app. No entered text is read or persisted.
"""
import ctypes as C
from ctypes import wintypes as W
import json
import os
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "artifacts"
u = C.windll.user32
k = C.windll.kernel32
u.GetForegroundWindow.restype = W.HWND
u.GetWindowLongW.argtypes = [W.HWND, C.c_int]
u.GetWindowLongW.restype = C.c_long
u.PostMessageW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM]
u.SetForegroundWindow.argtypes = [W.HWND]
u.AttachThreadInput.argtypes = [W.DWORD, W.DWORD, W.BOOL]
u.GetWindowThreadProcessId.argtypes = [W.HWND, C.POINTER(W.DWORD)]
u.GetWindowThreadProcessId.restype = W.DWORD
k.GetCurrentThreadId.restype = W.DWORD
u.SetActiveWindow.argtypes = [W.HWND]
u.SetFocus.argtypes = [W.HWND]
u.DestroyWindow.argtypes = [W.HWND]
u.CreateWindowExW.argtypes = [W.DWORD, W.LPCWSTR, W.LPCWSTR, W.DWORD,
                            C.c_int, C.c_int, C.c_int, C.c_int,
                            W.HWND, W.HMENU, W.HINSTANCE, C.c_void_p]
u.CreateWindowExW.restype = W.HWND

class Mouse(C.Structure):
    _fields_ = [("dx", W.LONG), ("dy", W.LONG), ("data", W.DWORD),
                ("flags", W.DWORD), ("time", W.DWORD), ("extra", C.c_void_p)]
class Keyboard(C.Structure):
    _fields_ = [("key", W.WORD), ("scan", W.WORD), ("flags", W.DWORD),
                ("time", W.DWORD), ("extra", C.c_void_p)]
class Hardware(C.Structure):
    _fields_ = [("msg", W.DWORD), ("low", W.WORD), ("high", W.WORD)]
class Union(C.Union):
    _fields_ = [("mi", Mouse), ("ki", Keyboard), ("hi", Hardware)]
class Input(C.Structure):
    _anonymous_ = ("u",)
    _fields_ = [("kind", W.DWORD), ("u", Union)]
u.SendInput.argtypes = [W.UINT, C.POINTER(Input), C.c_int]
u.SendMessageW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM]
u.SendMessageW.restype = W.LPARAM
u.GetWindowRect.argtypes = [W.HWND, C.POINTER(W.RECT)]
k.OpenProcess.argtypes = [W.DWORD, W.BOOL, W.DWORD]
k.OpenProcess.restype = W.HANDLE
k.GetExitCodeProcess.argtypes = [W.HANDLE, C.POINTER(W.DWORD)]
k.CloseHandle.argtypes = [W.HANDLE]

def pump():
    msg = W.MSG()
    while u.PeekMessageW(C.byref(msg), None, 0, 0, 1):
        u.TranslateMessage(C.byref(msg))
        u.DispatchMessageW(C.byref(msg))

def wait_for(predicate, seconds=5):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        pump()
        value = predicate()
        if value:
            return value
        time.sleep(.03)
    raise AssertionError("timed out: " + str(predicate))

def windows(pid):
    result = []
    callback_type = C.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
    @callback_type
    def callback(hwnd, _):
        owner = W.DWORD()
        u.GetWindowThreadProcessId(hwnd, C.byref(owner))
        if owner.value == pid:
            result.append(hwnd)
        return True
    u.EnumWindows(callback, 0)
    return result

def run():
    report = ART / "native-smoke.json"
    live = Path(str(report) + ".live.json")
    for path in [report, live]:
        path.unlink(missing_ok=True)
    before = u.GetForegroundWindow()
    output = (ART / "native-smoke.log").open("w", encoding="utf-8")
    proc = subprocess.Popen([os.environ.get("WHALEGIRL3D_ENGINE", str(ROOT/"runtime/Godot_v4.7.2-stable_win64.exe")),
        "--disable-crash-handler", "--path", str(ROOT), "--",
        "--seconds=30", "--report=" + str(report),
        "--capture=" + str(ART/"native-smoke.png")], cwd=ROOT,
        stdout=output, stderr=subprocess.STDOUT, creationflags=0x08000000)
    sink = None
    held_input = None
    checks = {}
    startup_foreground_pids = []
    def snapshot():
        try:
            return json.loads(live.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
    try:
        def ready_status():
            owner = W.DWORD()
            u.GetWindowThreadProcessId(u.GetForegroundWindow(), C.byref(owner))
            startup_foreground_pids.append(owner.value)
            status = snapshot()
            return status if status.get("bridge_connected") else None
        status = wait_for(ready_status, 15)
        hwnd = wait_for(lambda: next((h for h in windows(proc.pid) if u.IsWindowVisible(h)), None))
        checks["startup_did_not_take_focus"] = not any(
            owner in (proc.pid, status["bridge_pid"]) for owner in startup_foreground_pids)
        flags = u.GetWindowLongW(hwnd, -20)
        checks["native_noactivate"] = bool(flags & 0x08000000)
        checks["native_topmost"] = bool(flags & 0x00000008)
        # Godot 4.5 uses DWM composition rather than WS_EX_LAYERED.
        rect = W.RECT(); u.GetWindowRect(hwnd, C.byref(rect))
        point = (((rect.top + 480) & 65535) << 16) | ((rect.left + 30) & 65535)
        def native_hit():
            return u.SendMessageW(hwnd, 0x0084, 0, point)
        print("NATIVE_STARTUP_CHECKS", json.dumps(checks), flush=True)
        bridge_pid = status["bridge_pid"]
        hotkeys = windows(bridge_pid)
        assert hotkeys, "bridge hotkey window is missing"

        def shortcut(number):
            for target in hotkeys:
                u.PostMessageW(target, 0x0312, number, 0)

        shortcut(2)
        wait_for(lambda: native_hit() == -1)
        checks["passthrough_native_hit_test"] = True
        shortcut(3)
        wait_for(lambda: native_hit() != -1)
        checks["restore_after_passthrough"] = True

        sink = u.CreateWindowExW(0x80, "EDIT", "", 0x10CF0000,
            50, 50, 320, 120, None, None, None, None)
        assert sink, "cannot create guarded keyboard sink"
        foreground_thread = u.GetWindowThreadProcessId(u.GetForegroundWindow(), None)
        current_thread = k.GetCurrentThreadId()
        attached = bool(foreground_thread and foreground_thread != current_thread and
                        u.AttachThreadInput(current_thread, foreground_thread, True))
        try:
            u.SetForegroundWindow(sink)
            u.SetActiveWindow(sink)
            u.SetFocus(sink)
        finally:
            if attached:
                u.AttachThreadInput(current_thread, foreground_thread, False)
        wait_for(lambda: u.GetForegroundWindow() == sink)
        def tap(key):
            assert u.GetForegroundWindow() == sink, "foreground changed; refusing keyboard injection"
            event = Input(); event.kind = 1; event.ki = Keyboard(key, 0, 0, 0, None)
            assert u.SendInput(1, C.byref(event), C.sizeof(Input)) == 1
            end = time.monotonic() + .08
            while time.monotonic() < end:
                pump(); time.sleep(.005)
            event.ki.flags = 2
            assert u.SendInput(1, C.byref(event), C.sizeof(Input)) == 1

        baseline = snapshot()
        tap(0x41)
        wait_for(lambda: snapshot().get("observed_left", 0) > baseline.get("observed_left", 0))
        checks["real_hook_left_input"] = True
        baseline = snapshot()
        tap(0x50)
        wait_for(lambda: snapshot().get("observed_right", 0) > baseline.get("observed_right", 0))
        checks["real_hook_right_input"] = True
        shortcut(1)
        wait_for(lambda: snapshot().get("paused"))
        time.sleep(.25)
        baseline = snapshot()["observed_left"]
        tap(0x41)
        time.sleep(.35)
        checks["paused_hook_suppresses_input"] = snapshot()["observed_left"] == baseline
        shortcut(1)
        wait_for(lambda: not snapshot().get("paused", True))
        time.sleep(.25)
        checks["resume_no_replay"] = snapshot()["observed_left"] == baseline

        shortcut(1)
        wait_for(lambda: snapshot().get("paused"))
        time.sleep(.25)
        baseline = snapshot()["observed_left"]
        assert u.GetForegroundWindow() == sink
        held_input = Input(); held_input.kind = 1
        held_input.ki = Keyboard(0x41, 0, 0, 0, None)
        assert u.SendInput(1, C.byref(held_input), C.sizeof(Input)) == 1
        time.sleep(.2)
        shortcut(1)
        wait_for(lambda: not snapshot().get("paused", True))
        time.sleep(.25)
        assert u.SendInput(1, C.byref(held_input), C.sizeof(Input)) == 1
        time.sleep(.3)
        checks["held_across_pause_no_replay"] = snapshot()["observed_left"] == baseline
        assert checks["held_across_pause_no_replay"], "paused-held autorepeat was replayed after resume"
        held_input.ki.flags = 2
        assert u.SendInput(1, C.byref(held_input), C.sizeof(Input)) == 1
        held_input = None
        time.sleep(.2)
        tap(0x41)
        wait_for(lambda: snapshot()["observed_left"] > baseline)
        checks["new_press_after_held_release"] = True

        u.DestroyWindow(sink)
        sink = None
        if before:
            u.SetForegroundWindow(before)
        proc.wait(timeout=40)
        checks["normal_exit"] = proc.returncode == 0
        # The helper holds a handle to this exact parent and exits on its next timer tick.
        def helper_gone():
            handle = k.OpenProcess(0x1000, False, bridge_pid)
            if not handle:
                return True
            code = W.DWORD()
            k.GetExitCodeProcess(handle, C.byref(code))
            k.CloseHandle(handle)
            return code.value != 259
        checks["helper_exited_with_parent"] = bool(wait_for(helper_gone))
        final = json.loads(report.read_text(encoding="utf-8"))
        from PIL import Image
        alpha = Image.open(ART/"native-smoke.png").convert("RGBA").getchannel("A")
        checks["capture_has_transparent_pixels"] = alpha.getextrema() == (0, 255) and alpha.getpixel((0,0)) == 0
        final["native_checks"] = checks
        final["focus_samples"] = len(startup_foreground_pids)
        report.write_text(json.dumps(final, indent=2, ensure_ascii=False), encoding="utf-8")
        print(json.dumps(checks, ensure_ascii=False))
        assert all(checks.values()), "native check failed"
    finally:
        if held_input is not None:
            held_input.ki.flags = 2
            u.SendInput(1, C.byref(held_input), C.sizeof(Input))
        if sink:
            u.DestroyWindow(sink)
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=5)
        output.close()

if __name__ == "__main__":
    run()
