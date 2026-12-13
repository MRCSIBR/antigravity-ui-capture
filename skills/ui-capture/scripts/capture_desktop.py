#!/usr/bin/env python3
"""
UI Capture — Automated Windows Desktop Recorder (Win32 + FFmpeg gdigrab)
Executes a declarative JSON choreography with smooth Bezier cursor motion,
targets the app window strictly by PID, records the inner window rect, and
emits raw_capture.mp4 + events.json.
"""

import argparse
import ctypes
import ctypes.wintypes as wintypes
import json
import os
import shutil
import subprocess
import sys
import time
from PIL import ImageGrab

user32 = ctypes.windll.user32
user32.SetProcessDPIAware()
user32.SetWindowPos.argtypes = [
    wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
    ctypes.c_int, ctypes.c_int, ctypes.c_uint
]
user32.SetWindowPos.restype = wintypes.BOOL
HWND_TOPMOST = wintypes.HWND(-1)

INPUT_MOUSE = 0
INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004

VK_MAP = {
    "enter": 0x0D, "return": 0x0D, "space": 0x20, "esc": 0x1B, "escape": 0x1B,
    "tab": 0x09, "backspace": 0x08, "delete": 0x2E, "left": 0x25, "up": 0x26,
    "right": 0x27, "down": 0x28, "ctrl": 0x11, "shift": 0x10, "alt": 0x12,
    "f1": 0x70, "f2": 0x71, "f5": 0x74, "f11": 0x7A,
}


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD),
                ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG),
                ("mouseData", wintypes.DWORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))]


class INPUT_UNION(ctypes.Union):
    _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("union", INPUT_UNION)]


def get_cursor_pos():
    pt = wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(pt))
    return pt.x, pt.y


def ease_in_out_cubic(t):
    return 4 * t * t * t if t < 0.5 else 1 - pow(-2 * t + 2, 3) / 2


def move_smooth(tx, ty, duration=0.55):
    sx, sy = get_cursor_pos()
    steps = max(12, int(duration * 60))
    cx = (sx + tx) / 2 + (ty - sy) * 0.05
    cy = (sy + ty) / 2 - (tx - sx) * 0.05
    t0 = time.perf_counter()
    for i in range(1, steps + 1):
        u = ease_in_out_cubic(i / steps)
        x = (1 - u) ** 2 * sx + 2 * (1 - u) * u * cx + u ** 2 * tx
        y = (1 - u) ** 2 * sy + 2 * (1 - u) * u * cy + u ** 2 * ty
        user32.SetCursorPos(int(round(x)), int(round(y)))
        rem = (t0 + (i / steps) * duration) - time.perf_counter()
        if rem > 0:
            time.sleep(rem)


def mouse_down():
    inp = INPUT(type=INPUT_MOUSE, union=INPUT_UNION(
        mi=MOUSEINPUT(dx=0, dy=0, mouseData=0, dwFlags=MOUSEEVENTF_LEFTDOWN, time=0, dwExtraInfo=None)))
    user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(inp))


def mouse_up():
    inp = INPUT(type=INPUT_MOUSE, union=INPUT_UNION(
        mi=MOUSEINPUT(dx=0, dy=0, mouseData=0, dwFlags=MOUSEEVENTF_LEFTUP, time=0, dwExtraInfo=None)))
    user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(inp))


def send_vk(vk, up=False):
    flags = KEYEVENTF_KEYUP if up else 0
    inp = INPUT(type=INPUT_KEYBOARD, union=INPUT_UNION(
        ki=KEYBDINPUT(wVk=vk, wScan=0, dwFlags=flags, time=0, dwExtraInfo=None)))
    user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(inp))


def press_key_combo(combo_str):
    parts = [p.strip().lower() for p in combo_str.split("+")]
    vks = []
    for p in parts:
        if p in VK_MAP:
            vks.append(VK_MAP[p])
        elif len(p) == 1:
            vks.append(ord(p.upper()))
    for vk in vks:
        send_vk(vk, False)
        time.sleep(0.02)
    time.sleep(0.03)
    for vk in reversed(vks):
        send_vk(vk, True)
        time.sleep(0.02)


def type_unicode(text, delay=0.008):
    for ch in text:
        code = ord(ch)
        d = INPUT(type=INPUT_KEYBOARD, union=INPUT_UNION(
            ki=KEYBDINPUT(wVk=0, wScan=code, dwFlags=KEYEVENTF_UNICODE, time=0, dwExtraInfo=None)))
        u = INPUT(type=INPUT_KEYBOARD, union=INPUT_UNION(
            ki=KEYBDINPUT(wVk=0, wScan=code, dwFlags=KEYEVENTF_UNICODE | KEYEVENTF_KEYUP, time=0, dwExtraInfo=None)))
        user32.SendInput(1, ctypes.byref(d), ctypes.sizeof(d))
        user32.SendInput(1, ctypes.byref(u), ctypes.sizeof(u))
        time.sleep(delay)


def find_hwnd_by_pid(target_pid, min_w=300, min_h=200):
    result = []
    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def enum_cb(hwnd, lparam):
        if user32.IsWindowVisible(hwnd):
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value == target_pid:
                rect = wintypes.RECT()
                user32.GetWindowRect(hwnd, ctypes.byref(rect))
                if (rect.right - rect.left) >= min_w and (rect.bottom - rect.top) >= min_h:
                    result.append(hwnd)
        return True
    user32.EnumWindows(enum_cb, 0)
    return result


def resolve_ffmpeg(ffmpeg_dir=None):
    if ffmpeg_dir:
        cand = os.path.join(ffmpeg_dir, "ffmpeg.exe" if os.name == "nt" else "ffmpeg")
        if os.path.exists(cand):
            return cand
    found = shutil.which("ffmpeg")
    if found:
        return found
    msys = r"C:\msys64\ucrt64\bin\ffmpeg.exe"
    if os.path.exists(msys):
        return msys
    raise FileNotFoundError("ffmpeg not found. Pass --ffmpeg-dir or add ffmpeg to PATH.")


def run_steps(steps, win_x, win_y, mark_fn=None):
    for step in steps:
        action = step.get("action")
        if action == "mark" and mark_fn:
            mark_fn(step["name"])
        elif action == "sleep":
            time.sleep(float(step.get("seconds", 0.5)))
        elif action == "move":
            move_smooth(win_x + step["x"], win_y + step["y"], float(step.get("duration", 0.5)))
        elif action == "click":
            move_smooth(win_x + step["x"], win_y + step["y"], float(step.get("move_dur", 0.55)))
            time.sleep(float(step.get("pause_before", 0.08)))
            mouse_down()
            time.sleep(0.05)
            mouse_up()
        elif action == "drag":
            move_smooth(win_x + step["x1"], win_y + step["y1"], float(step.get("move_dur", 0.55)))
            time.sleep(0.10)
            mouse_down()
            time.sleep(0.08)
            move_smooth(win_x + step["x2"], win_y + step["y2"], float(step.get("drag_dur", 1.0)))
            time.sleep(0.08)
            mouse_up()
        elif action == "key":
            press_key_combo(step["keys"])
        elif action == "type":
            type_unicode(step["text"])
        else:
            print(f"Warning: unknown step action '{action}'", file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(description="Record automated desktop UI demo via JSON choreography.")
    parser.add_argument("--config", required=True, help="Path to choreography.json")
    parser.add_argument("--out-dir", default=".", help="Output directory for raw_capture.mp4 and events.json")
    parser.add_argument("--ffmpeg-dir", default=None, help="Directory containing ffmpeg binary")
    parser.add_argument("--probe-only", action="store_true", help="Launch app, save probe.png, and exit")
    args = parser.parse_args()

    with open(args.config, "r", encoding="utf-8") as f:
        cfg = json.load(f)

    os.makedirs(args.out_dir, exist_ok=True)
    launch = cfg["launch"]
    win_x = int(launch.get("x", 340))
    win_y = int(launch.get("y", 140))
    win_w = int(launch.get("w", 1240))
    win_h = int(launch.get("h", 780))
    inset = launch.get("crop_inset", [0, 0, 0, 0])  # [left, top, right, bottom]
    crop_x = win_x + int(inset[0])
    crop_y = win_y + int(inset[1])
    crop_w = (win_w - int(inset[0]) - int(inset[2])) & ~1  # even dimensions for yuv420p
    crop_h = (win_h - int(inset[1]) - int(inset[3])) & ~1

    env = os.environ.copy()
    for k, v in launch.get("env", {}).items():
        if k.upper() == "PATH":
            env["PATH"] = v + os.pathsep + env.get("PATH", "")
        else:
            env[k] = v

    cmd = [launch["executable"]] + launch.get("args", [])
    proc = subprocess.Popen(cmd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    hwnd = None
    for _ in range(int(launch.get("startup_timeout", 15) * 4)):
        time.sleep(0.25)
        wins = find_hwnd_by_pid(proc.pid)
        if wins:
            hwnd = wins[0]
            break

    if not hwnd:
        print("ERROR: Target window did not appear.", file=sys.stderr)
        proc.terminate()
        sys.exit(1)

    user32.ShowWindow(hwnd, 9)
    user32.SetWindowPos(hwnd, HWND_TOPMOST, win_x, win_y, win_w, win_h, 0x0040)
    time.sleep(float(launch.get("settle_seconds", 1.2)))

    try:
        if launch.get("pre_steps"):
            run_steps(launch["pre_steps"], win_x, win_y)

        if args.probe_only:
            probe_path = os.path.join(args.out_dir, "probe.png")
            img = ImageGrab.grab(bbox=(win_x, win_y, win_x + win_w, win_y + win_h))
            img.save(probe_path)
            print(f"Saved probe screenshot: {probe_path} ({win_w}x{win_h})")
            return

        ffmpeg = resolve_ffmpeg(args.ffmpeg_dir)
        fps = int(cfg.get("fps", 30))
        raw_mp4 = os.path.join(args.out_dir, "raw_capture.mp4")
        events_json = os.path.join(args.out_dir, "events.json")

        start_pos = launch.get("cursor_start", [win_w // 2, win_h // 2])
        user32.SetCursorPos(win_x + int(start_pos[0]), win_y + int(start_pos[1]))
        time.sleep(0.25)

        ffmpeg_cmd = [
            ffmpeg, "-y", "-f", "gdigrab", "-framerate", str(fps),
            "-offset_x", str(crop_x), "-offset_y", str(crop_y),
            "-video_size", f"{crop_w}x{crop_h}", "-draw_mouse", "1",
            "-i", "desktop", "-c:v", "libx264", "-preset", "ultrafast",
            "-crf", "14", "-pix_fmt", "yuv420p", raw_mp4
        ]
        rec = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        t0 = time.perf_counter()
        events = []

        def mark(name):
            events.append({"event": name, "t": round(time.perf_counter() - t0, 3)})

        try:
            mark("start")
            run_steps(cfg.get("steps", []), win_x, win_y, mark_fn=mark)
            mark("end")
        finally:
            try:
                rec.stdin.write(b"q\n")
                rec.stdin.flush()
                rec.wait(timeout=8)
            except Exception:
                rec.kill()

        with open(events_json, "w", encoding="utf-8") as f:
            json.dump(events, f, indent=2)
        print(f"Recorded: {raw_mp4}")
        print(f"Events:   {events_json}")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except Exception:
            proc.kill()


if __name__ == "__main__":
    main()
