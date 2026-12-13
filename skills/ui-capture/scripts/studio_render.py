#!/usr/bin/env python3
"""
UI Capture — @Capture / Screen-Studio Style Post-Processor
Renders a 1920x1080 studio MP4 and optimized README GIF from raw_capture.mp4,
events.json, and choreography.json with smooth cubic-eased camera zooms/pans,
studio gradient backdrops, rounded floating card, soft shadows, and caption pills.
"""

import argparse
import json
import math
import os
import shutil
import subprocess
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT_W, OUT_H = 1920, 1080

ACCENT_GLOWS = {
    "crimson": ((58, 14, 26), (10, 40, 54)),
    "blue":    ((16, 42, 76), (22, 24, 68)),
    "emerald": ((12, 54, 42), (14, 34, 58)),
    "amber":   ((64, 38, 12), (24, 28, 56)),
}


def ease_in_out_cubic(t):
    t = max(0.0, min(1.0, t))
    return 4 * t * t * t if t < 0.5 else 1 - pow(-2 * t + 2, 3) / 2


def lerp(a, b, t):
    return a + (b - a) * t


def resolve_bin(name, ffmpeg_dir=None):
    exe = f"{name}.exe" if os.name == "nt" else name
    if ffmpeg_dir:
        cand = os.path.join(ffmpeg_dir, exe)
        if os.path.exists(cand):
            return cand
    found = shutil.which(name)
    if found:
        return found
    msys = os.path.join(r"C:\msys64\ucrt64\bin", exe)
    if os.path.exists(msys):
        return msys
    raise FileNotFoundError(f"{name} not found. Pass --ffmpeg-dir or add it to PATH.")


def create_studio_backdrop(w, h, theme="dark", accent="crimson"):
    sw, sh = w // 4, h // 4
    bg = Image.new("RGB", (sw, sh))
    px = bg.load()
    g1_rgb, g2_rgb = ACCENT_GLOWS.get(accent, ACCENT_GLOWS["crimson"])
    for y in range(sh):
        ny = y / sh
        for x in range(sw):
            nx = x / sw
            if theme == "light":
                r, g, b = 232 - 10 * ny, 236 - 8 * ny, 244 - 6 * ny
                d1 = math.hypot((nx - 0.78) * 1.4, (ny - 0.18) * 1.6)
                g1 = math.exp(-d1 * d1 * 2.2) * 0.45
                r += g1_rgb[0] * g1
                g += g1_rgb[1] * g1
                b += g1_rgb[2] * g1
            else:
                r, g, b = 10 + 10 * ny, 13 + 11 * ny, 22 + 16 * ny
                d1 = math.hypot((nx - 0.78) * 1.4, (ny - 0.18) * 1.6)
                g1 = math.exp(-d1 * d1 * 2.4)
                d2 = math.hypot((nx - 0.20) * 1.4, (ny - 0.82) * 1.6)
                g2 = math.exp(-d2 * d2 * 2.2)
                r += g1_rgb[0] * g1 + g2_rgb[0] * g2
                g += g1_rgb[1] * g1 + g2_rgb[1] * g2
                b += g1_rgb[2] * g1 + g2_rgb[2] * g2
            px[x, y] = (max(0, min(255, int(r))), max(0, min(255, int(g))), max(0, min(255, int(b))))
    return bg.resize((w, h), Image.Resampling.BICUBIC)


def create_rounded_mask(w, h, radius):
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)
    return mask


def create_shadow_and_border(card_w, card_h, radius, theme="dark", pad=90):
    sw, sh = card_w + pad * 2, card_h + pad * 2
    shadow = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    alpha = 175 if theme == "dark" else 90
    ImageDraw.Draw(shadow).rounded_rectangle(
        [pad, pad + 18, pad + card_w - 1, pad + card_h + 18 - 1],
        radius=radius, fill=(0, 0, 0, alpha)
    )
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=32))
    border = Image.new("RGBA", (card_w, card_h), (0, 0, 0, 0))
    bcol = (255, 255, 255, 42) if theme == "dark" else (0, 0, 0, 28)
    ImageDraw.Draw(border).rounded_rectangle([0, 0, card_w - 1, card_h - 1], radius=radius, outline=bcol, width=2)
    return shadow, border, pad


def load_font(size=24):
    candidates = [
        r"C:\Windows\Fonts\seguisb.ttf",
        r"C:\Windows\Fonts\segoeui.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/System/Library/Fonts/SFNS.ttf",
    ]
    for p in candidates:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def render_caption_pill(text, font):
    d = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    bbox = d.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    pad_x, pad_y = 26, 12
    pw, ph = tw + pad_x * 2, th + pad_y * 2 + 4
    pill = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
    pd = ImageDraw.Draw(pill)
    pd.rounded_rectangle([0, 0, pw - 1, ph - 1], radius=ph // 2,
                         fill=(15, 20, 30, 215), outline=(255, 255, 255, 55), width=1)
    pd.text((pad_x, pad_y - bbox[1]), text, font=font, fill=(242, 246, 252, 255))
    return pill


def get_camera_state(t, keyframes):
    if not keyframes:
        return 1.0, 0.5, 0.5
    if t <= keyframes[0][0]:
        return keyframes[0][1:]
    if t >= keyframes[-1][0]:
        return keyframes[-1][1:]
    for i in range(len(keyframes) - 1):
        t0, z0, x0, y0 = keyframes[i]
        t1, z1, x1, y1 = keyframes[i + 1]
        if t0 <= t <= t1:
            u = ease_in_out_cubic((t - t0) / max(1e-6, t1 - t0))
            return lerp(z0, z1, u), lerp(x0, x1, u), lerp(y0, y1, u)
    return 1.0, 0.5, 0.5


def resolve_time(spec_event, offset, ev_map, default=0.0):
    base = ev_map.get(spec_event, default) if spec_event else default
    return base + float(offset)


def main():
    parser = argparse.ArgumentParser(description="Render studio @Capture MP4 and README GIF.")
    parser.add_argument("--config", required=True, help="Path to choreography.json")
    parser.add_argument("--raw", required=True, help="Path to raw_capture.mp4")
    parser.add_argument("--events", required=True, help="Path to events.json")
    parser.add_argument("--mp4", required=True, help="Output 1080p MP4 path")
    parser.add_argument("--gif", default=None, help="Optional output README GIF path")
    parser.add_argument("--ffmpeg-dir", default=None, help="Directory containing ffmpeg/ffprobe")
    args = parser.parse_args()

    ffmpeg = resolve_bin("ffmpeg", args.ffmpeg_dir)
    ffprobe = resolve_bin("ffprobe", args.ffmpeg_dir)

    with open(args.config, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    with open(args.events, "r", encoding="utf-8") as f:
        ev_list = json.load(f)
    ev = {e["event"]: e["t"] for e in ev_list}

    fps = int(cfg.get("fps", 30))
    render_cfg = cfg.get("render", {})
    theme = render_cfg.get("theme", "dark")
    accent = render_cfg.get("accent", "crimson")
    total_dur = ev.get("end", 15.0)
    if "max_event" in render_cfg:
        max_dur = resolve_time(render_cfg["max_event"], render_cfg.get("max_offset", 0.0), ev, total_dur)
    else:
        max_dur = total_dur + 0.5
    max_frames = int(round(max_dur * fps))

    # Probe raw video dimensions
    probe_out = subprocess.check_output([
        ffprobe, "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=width,height", "-of", "json", args.raw
    ]).decode("utf-8")
    stream = json.loads(probe_out)["streams"][0]
    src_w, src_h = int(stream["width"]), int(stream["height"])

    card_w = 1480
    card_h = int(round(card_w * src_h / src_w))
    if card_h > 880:
        card_h = 880
        card_w = int(round(card_h * src_w / src_h))
    card_x = (OUT_W - card_w) // 2
    card_y = (OUT_H - card_h) // 2 - 14

    backdrop = create_studio_backdrop(OUT_W, OUT_H, theme=theme, accent=accent)
    radius = int(render_cfg.get("corner_radius", 18))
    mask = create_rounded_mask(card_w, card_h, radius)
    shadow, border, pad = create_shadow_and_border(card_w, card_h, radius, theme=theme)
    base_canvas = backdrop.convert("RGBA")
    base_canvas.alpha_composite(shadow, (card_x - pad, card_y - pad))

    # Build camera keyframes
    keyframes = []
    for kf in cfg.get("camera", []):
        t = resolve_time(kf.get("event"), kf.get("offset", 0.0), ev, float(kf.get("t", 0.0)))
        keyframes.append((t, float(kf.get("zoom", 1.0)), float(kf.get("fx", 0.5)), float(kf.get("fy", 0.5))))
    keyframes.sort(key=lambda item: item[0])

    # Build captions
    font = load_font(24)
    captions = []
    for c in cfg.get("captions", []):
        ts = resolve_time(c.get("start_event"), c.get("start_offset", 0.0), ev, float(c.get("t_start", 0.0)))
        te = resolve_time(c.get("end_event"), c.get("end_offset", 0.0), ev, float(c.get("t_end", max_dur)))
        captions.append((ts, te, c["text"]))
    pill_cache = {c[2]: render_caption_pill(c[2], font) for c in captions}

    dec = subprocess.Popen(
        [ffmpeg, "-v", "error", "-i", args.raw, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        stdout=subprocess.PIPE
    )
    enc = subprocess.Popen(
        [ffmpeg, "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-s", f"{OUT_W}x{OUT_H}", "-r", str(fps), "-i", "-",
         "-c:v", "libx264", "-preset", "medium", "-crf", "18",
         "-pix_fmt", "yuv420p", "-movflags", "+faststart", args.mp4],
        stdin=subprocess.PIPE
    )

    frame_bytes = src_w * src_h * 3
    idx = 0
    while idx < max_frames:
        raw = dec.stdout.read(frame_bytes)
        if len(raw) < frame_bytes:
            break
        t = idx / fps
        win_img = Image.frombytes("RGB", (src_w, src_h), raw).resize((card_w, card_h), Image.Resampling.BILINEAR)
        canvas = base_canvas.copy()
        canvas.paste(win_img, (card_x, card_y), mask)
        canvas.alpha_composite(border, (card_x, card_y))

        zoom, fx, fy = get_camera_state(t, keyframes)
        if zoom > 1.002:
            cw, ch = OUT_W / zoom, OUT_H / zoom
            x0 = max(0.0, min(OUT_W - cw, fx * OUT_W - cw / 2.0))
            y0 = max(0.0, min(OUT_H - ch, fy * OUT_H - ch / 2.0))
            frame = canvas.crop((x0, y0, x0 + cw, y0 + ch)).resize((OUT_W, OUT_H), Image.Resampling.BILINEAR)
        else:
            frame = canvas

        for c_start, c_end, c_text in captions:
            if c_start <= t <= c_end:
                alpha_mul = min(1.0, (t - c_start) / 0.25, (c_end - t) / 0.25)
                pill = pill_cache[c_text]
                if alpha_mul < 0.99:
                    pill = pill.copy()
                    pill.putalpha(pill.getchannel("A").point(lambda v: int(v * alpha_mul)))
                frame.alpha_composite(pill, ((OUT_W - pill.width) // 2, OUT_H - pill.height - 28))
                break

        enc.stdin.write(frame.convert("RGB").tobytes())
        idx += 1

    # Always close stdout & terminate decoder before wait() to prevent pipe deadlock
    dec.stdout.close()
    dec.terminate()
    dec.wait()
    enc.stdin.close()
    enc.wait()
    print(f"Rendered {idx} frames -> {args.mp4}")

    if args.gif:
        gif_w = int(render_cfg.get("gif_width", 800))
        gif_fps = int(render_cfg.get("gif_fps", 15))
        vf = (
            f"fps={gif_fps},scale={gif_w}:-1:flags=lanczos,split[s0][s1];"
            f"[s0]palettegen=max_colors=192:stats_mode=diff[p];"
            f"[s1][p]paletteuse=dither=bayer:bayer_scale=3"
        )
        subprocess.run([ffmpeg, "-y", "-v", "error", "-i", args.mp4, "-vf", vf, args.gif], check=True)
        print(f"Generated GIF -> {args.gif}")


if __name__ == "__main__":
    main()
