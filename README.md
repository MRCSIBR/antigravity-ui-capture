# UI Capture — Antigravity Plugin

Automated, studio-grade UI demo recording for **Google Antigravity** (inspired by Codex `@Capture` / Screen Studio).

Turn any desktop app (**GTK 4 / Libadwaita, Electron, Flutter, Qt, Win32**) or web app into a polished **1080p MP4** and **README GIF** directly from chat — no manual screen recording or video editing required.

![UI Capture Demo — Snipcut GTK 4](assets/demo.gif)

*Recorded 100% automatically on Windows from [Snipcut](https://github.com/MRCSIBR/Snipcut) (Vala + GTK 4 + Libadwaita) — [Download / Watch full 1080p MP4](assets/demo.mp4)*

---

## Features

- **PID-targeted window capture** — locks onto your app's exact window (never grabs browser tabs or desktop clutter).
- **Smooth Bezier cursor choreography** — natural curved cursor glides, clicks, drags, and keyboard shortcuts.
- **Dynamic camera zooms & pans** — cubic-eased zooms synced automatically to interaction timestamps.
- **Studio framing** — ambient dark or light gradient backdrop (`crimson`, `blue`, `emerald`, `amber`), rounded floating card, soft drop shadow, and subtle glass border.
- **Frosted-glass caption pills** — clean chapter subtitles in any language (EN, ES, etc.).
- **Dual export** — outputs a crisp `1920×1080` H.264 MP4 (for X/Twitter, Reddit, YouTube, GitHub PRs) plus a palette-optimized GIF for your `README.md`.
- **Declarative & repeatable** — saves your demo as a `choreography.json` so you can re-record after every UI change.

---

## Install from GitHub

Clone the repository directly into your Antigravity plugins folder:

### Windows (PowerShell)

```powershell
git clone https://github.com/MRCSIBR/antigravity-ui-capture.git "$env:USERPROFILE\.gemini\config\plugins\ui-capture"
```

### macOS / Linux

```bash
git clone https://github.com/MRCSIBR/antigravity-ui-capture.git ~/.gemini/config/plugins/ui-capture
```

> **No restart needed:** Antigravity discovers the plugin automatically on your next turn. You can toggle it on or off anytime from **Customizations → Plugins → UI Capture**.

### Updating

```bash
git -C ~/.gemini/config/plugins/ui-capture pull
```

### Prerequisites

- **Python 3.10+** with Pillow (`pip install pillow`)
- **FFmpeg** (`ffmpeg` and `ffprobe` in `PATH`, or installed via MSYS2 at `C:\msys64\ucrt64\bin`)

---

## How to Use It in Antigravity

Once installed, just ask Antigravity naturally in any project workspace:

### Example Prompts

- *"Record a `@Capture`-style demo of this app showing the main workflow and export a 1080p MP4 + README GIF."*
- *"Record a 15-second demo in Spanish: play the video, trim from 00:05 to 00:15, and open the Export dialog."*
- *"Capture the updated settings screen with dynamic zooms on the sidebar and a light studio backdrop."*
- *"Re-record the UI demo after my latest layout changes."*

### What Antigravity Does Automatically

1. **Probes your UI (`--probe-only`)** — launches the app at a fixed size, captures a reference screenshot, and measures exact button/slider coordinates and inner window crop margins.
2. **Generates `choreography.json`** — defines every interaction step, camera zoom keyframe, and caption pill.
3. **Records & visually verifies** — executes the automated walkthrough, records strictly the app window, and inspects a 2×2 verification grid before rendering.
4. **Renders studio output** — produces your final `1920×1080` MP4 and optimized README GIF.

---

## Manual CLI Usage (Optional)

You can also run the bundled scripts directly with any choreography JSON (see [examples/snipcut_choreography.json](examples/snipcut_choreography.json)):

```bash
# 1. Capture a single layout screenshot to measure coordinates
python skills/ui-capture/scripts/capture_desktop.py \
  --config examples/snipcut_choreography.json \
  --out-dir ./capture_out \
  --probe-only

# 2. Record raw_capture.mp4 + events.json
python skills/ui-capture/scripts/capture_desktop.py \
  --config examples/snipcut_choreography.json \
  --out-dir ./capture_out

# 3. Render studio 1080p MP4 + README GIF
python skills/ui-capture/scripts/studio_render.py \
  --config examples/snipcut_choreography.json \
  --raw ./capture_out/raw_capture.mp4 \
  --events ./capture_out/events.json \
  --mp4 ./Demo_1080p.mp4 \
  --gif ./Demo_README.gif
```

---

## Customization Options (`choreography.json`)

| Key | Options / Description |
| --- | --- |
| `launch.crop_inset` | `[left, top, right, bottom]` pixels to trim client-side window shadows |
| `render.theme` | `"dark"` (default) or `"light"` studio gradient backdrop |
| `render.accent` | `"crimson"`, `"blue"`, `"emerald"`, or `"amber"` ambient glow |
| `render.gif_width` | Target GIF width in pixels (default `800`) |
| `render.gif_fps` | Target GIF framerate (default `15`) |
| `camera` | Keyframes with `{ "event", "offset", "zoom", "fx", "fy" }` |
| `captions` | Subtitle pills with `{ "start_event", "end_event", "text" }` |

---

## Support the Project

If **UI Capture** saves you time recording product demos, PR walkthroughs, or release clips, you can support its development on Ko-fi ($5, $10, $20, $50, $100, or any amount):

[![Support on Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/marcos_dev)

---

## License

MIT License — see [LICENSE](LICENSE).
