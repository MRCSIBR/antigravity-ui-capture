---
name: ui-capture
description: Record automated, studio-grade UI product demos (like Codex @Capture / Screen Studio) for desktop apps (GTK, Electron, Flutter, Qt, Win32) and web apps, with smooth Bezier cursor choreography, dynamic camera zooms, frosted caption pills, and 1080p MP4 + README GIF output. Use whenever the user asks to record a UI demo, capture an app in action, create a PR demo clip, or generate a polished product walkthrough video/GIF.
---

# UI Capture (`@Capture`-style Studio Demo Pipeline)

This skill turns any running desktop or web application into a polished, repeatable **1080p MP4** and **README GIF** with smooth cursor motion, dynamic cubic-eased camera zooms/pans, rounded floating window framing, studio gradient backdrop, and frosted-glass caption pills.

All reusable scripts live next to this file in `scripts/`:
- `scripts/capture_desktop.py`: Launches (or attaches to) a desktop app on Windows by PID, positions it cleanly as `HWND_TOPMOST`, runs a declarative JSON choreography (Bezier mouse glides, clicks, drags, keystrokes, waits), records strictly the inner window rectangle via `ffmpeg` (`gdigrab`), and emits `raw_capture.mp4` + `events.json`.
- `scripts/studio_render.py`: Reads `raw_capture.mp4`, `events.json`, and a camera/caption JSON spec to render a 1920×1080 studio-grade MP4 and an optimized palette-quantized README GIF.

## Workflow

### Step 1: Preflight & Environment Check
1. Verify `python` (with `PIL` / Pillow) and `ffmpeg` / `ffprobe` are available. On Windows with MSYS2 (`C:\msys64\ucrt64\bin`), you can use `C:\msys64\ucrt64\bin\python.exe` and pass `--ffmpeg-dir C:\msys64\ucrt64\bin`.
2. Build or locate the target app executable (or dev server URL for web apps).
3. If the user wants a specific locale (e.g., Spanish) or dark/light theme, set the app's environment variables (`LANG`, `LANGUAGE`, `ADW_DEBUG_COLOR_SCHEME=prefer-dark`, etc.) in the choreography JSON's `"env"` block.

### Step 2: Measure Exact UI Coordinates First (Never Guess!)
Before recording the full walkthrough:
1. Run `capture_desktop.py --probe-only --config choreography.json` to launch the app at a fixed window geometry (default `x=340, y=140, w=1240, h=780`), capture a single `probe.png` screenshot, and exit cleanly.
2. Inspect `probe.png` with `read_file` to:
   - Measure the exact inner window crop margins (`crop_inset: [left, top, right, bottom]`) so any client-side-decoration (CSD) shadows or desktop bleed-through are completely excluded.
   - Read exact relative `(rx, ry)` pixel coordinates for every button, slider, input, and drag handle in the choreography.

### Step 3: Author `choreography.json`
Write a clean JSON specification containing:
- `launch`: executable path, args, env vars, window rect (`x`, `y`, `w`, `h`), `crop_inset`, optional `pre_steps` (setup actions before recording starts, such as loading a sample file).
- `steps`: ordered list of recorded actions (`mark`, `sleep`, `move`, `click`, `drag`, `key`, `type`). Every `mark` records its exact timestamp into `events.json`.
- `camera`: list of keyframes referencing event names (`event`, `offset`, `zoom`, `fx`, `fy`) for smooth cubic-eased zoom-in and pan choreography.
- `captions`: list of frosted-glass subtitle pills (`start_event`, `start_offset`, `end_event`, `end_offset`, `text`).
- `render`: `theme` (`"dark"` or `"light"`), `accent` (`"crimson"`, `"blue"`, `"emerald"`, `"amber"`), `max_event` + `max_offset` (to trim trailing idle frames), `gif_width` (default `800`), `gif_fps` (default `15`).

### Step 4: Record & Visually Verify Raw Capture
1. Run `capture_desktop.py --config choreography.json --out-dir <dir>` (requires `BypassSandbox: true` on Windows so Win32 windowing and `gdigrab` can access the desktop).
2. Extract a 2×2 verification grid from `raw_capture.mp4` using `ffmpeg` and inspect it with `read_file` **before** running the studio render. Confirm every click, drag, modal, and text label landed on target with zero clipped UI or unwanted OS popups.

### Step 5: Render Studio MP4 & README GIF
1. Run `studio_render.py --config choreography.json --raw <dir>/raw_capture.mp4 --events <dir>/events.json --mp4 <out>.mp4 --gif <out>.gif`.
2. Extract a 2×2 verification grid from the final MP4 and inspect it with `read_file` to verify framing, zoom focus, caption legibility, and visual polish.
3. Return clickable `file://` links to the final MP4, GIF, and choreography JSON.

## Platform Notes & Gotchas
- **Windows DPI & Focus:** Always target windows by `proc.pid` (`GetWindowThreadProcessId`), never by window title substring (which can match browser tabs!). Use `SetProcessDPIAware()` and `SetWindowPos` with `wintypes.HWND(-1)` (`HWND_TOPMOST`).
- **GTK 4 + GStreamer on Windows (MSYS2):** Set `GST_PLUGIN_FEATURE_RANK=d3d12h264dec:NONE,d3d11h264dec:NONE,d3d12convert:NONE,d3d11convert:NONE`, `GTK_MEDIA=gstreamer`, and `GSK_RENDERER=cairo`. If previewing video inside `Gtk.MediaFile`, encode sample footage as `ffv1` with `-pix_fmt bgra` so colors render accurately without YUV plane swapping.
- **Pipe Deadlock Prevention:** When trimming frames early in `studio_render.py`, always close `dec.stdout` and `dec.terminate()` before calling `dec.wait()`.
