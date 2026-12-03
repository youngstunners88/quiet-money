"""Render stage: stills -> moving shots -> graded, captioned, mixed 1080x1920 MP4.

1. Plan shots from beat timings (long beats split into a wide shot + a punch-in).
2. Render each shot in parallel: sub-pixel Ken Burns via PIL affine transforms piped to x264.
3. Concat shots losslessly, then one final pass: grade, grain, progress bar, ASS captions,
   voice + ducked music + SFX, loudness-normalized to -14 LUFS (platform standard).
"""

from __future__ import annotations

import hashlib
import json
import math
import random
import subprocess
import threading
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from faceless import config, events
from faceless.config import Paths
from faceless import musiclib
from faceless.pipeline import captions, cards, music, sketch
from faceless.fsutil import write_atomic

ENCODE_TIMEOUT = 900   # seconds; a hung ffmpeg must fail the render, not stall the routine until its session limit

GRADES = {
    "warm": "colorbalance=rs=0.05:gs=0.01:bs=-0.06:rm=0.03:bm=-0.04,eq=contrast=1.06:saturation=1.04",
    "gold": "colorbalance=rs=0.04:gs=0.02:bs=-0.07,eq=contrast=1.12:brightness=-0.015",
    "cool": "colorbalance=rs=-0.04:bs=0.05:rm=-0.02:bm=0.04,eq=contrast=1.08:saturation=0.86",
    "contrast": "eq=contrast=1.16:saturation=1.08:brightness=-0.02",
    "clean": "eq=contrast=1.03:saturation=1.07:brightness=0.015",
    "night": "colorbalance=rs=-0.03:bs=0.06:rh=0.06:gh=0.01:bh=-0.05,eq=contrast=1.12:saturation=1.06:brightness=-0.01",
}

# (z0, z1, (cx0, cy0), (cx1, cy1)); centers are fractions of the free pan range
MOTIONS = {
    "push_in": (1.00, 1.13, (0.5, 0.42), (0.5, 0.40)),
    "pull_out": (1.15, 1.02, (0.5, 0.44), (0.5, 0.50)),
    "pan_left": (1.13, 1.15, (0.80, 0.45), (0.20, 0.45)),
    "pan_right": (1.13, 1.15, (0.20, 0.45), (0.80, 0.45)),
    "pan_up": (1.13, 1.15, (0.5, 0.78), (0.5, 0.25)),
    "pan_down": (1.13, 1.15, (0.5, 0.25), (0.5, 0.72)),
}
HOOK = (1.00, 1.20, (0.5, 0.45), (0.5, 0.40))


def _ease(p: float) -> float:
    return 0.5 - 0.5 * math.cos(math.pi * p)


def plan_shots(beats: list[tuple[float, float]], images: list[dict], fps: int, max_shot: float, seed: str, camera: str | None = None) -> list[dict]:
    """`camera` is the video's camera family (faceless/variety.py CAMERAS): its own hook move and its own moves. Without one (older jobs),
    the original cycle over every move with the same push-in hook."""
    from faceless import variety
    rnd = random.Random(seed)
    fam = variety.CAMERAS.get(camera or "")
    moves = dict(enumerate(fam["moves"])) if fam else MOTIONS
    hook = fam["hook"] if fam else HOOK
    cycle = list(moves)
    rnd.shuffle(cycle)
    shots, mi = [], 0
    for i, ((s, e), img) in enumerate(zip(beats, images)):
        spans = [(s, e)]
        if e - s > max_shot and e - s >= 2.4:
            mid = s + (e - s) * 0.55
            spans = [(s, mid), (mid, e)]
        for k, (a, b) in enumerate(spans):
            if i == 0 and k == 0:
                motion = hook
            elif k == 1:  # punch-in: tighter frame on a different focal point of the same image
                fx, fy = rnd.uniform(0.3, 0.7), rnd.uniform(0.3, 0.6)
                motion = (1.30, 1.38, (fx, fy), (fx + rnd.uniform(-0.08, 0.08), fy + rnd.uniform(-0.05, 0.05)))
            else:
                motion = moves[cycle[mi % len(cycle)]]
                mi += 1
            f0, f1 = round(a * fps), round(b * fps)
            if f1 > f0:
                shots.append({"image": img["path"], "frames": f1 - f0, "start": a, "motion": motion, "beat": i,
                              "card": img.get("card"), "clip": img.get("clip")})
    return shots


def _prepare(image_path: str, W: int, H: int, over: float):
    """Scale the still so it covers the frame with `over` headroom, sharpened once."""
    im = Image.open(image_path).convert("RGB")
    sw, sh = im.size
    base = max(W / sw, H / sh) * over
    im = im.resize((round(sw * base), round(sh * base)), Image.LANCZOS)
    return im.filter(ImageFilter.UnsharpMask(radius=2, percent=70, threshold=2))


def render_shot(args) -> str:
    image_path, out_path, frames, motion, W, H, fps, look = args
    over = 1.3
    im = _prepare(image_path, W, H, over)
    SW, SH = im.size
    try:  # OpenCV's SIMD warp is ~9x faster than PIL's transform; PIL stays as the fallback
        import cv2
        import numpy as np
        cv2.setNumThreads(1)  # parallelism comes from the process pool
        src = np.asarray(im)

        def warp(s, x0, y0):
            m = np.float32([[s, 0, x0], [0, s, y0]])
            return cv2.warpAffine(src, m, (W, H), flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP,
                                  borderMode=cv2.BORDER_REFLECT).tobytes()
    except ImportError:
        def warp(s, x0, y0):
            return im.transform((W, H), Image.AFFINE, (s, 0, x0, 0, s, y0), resample=Image.BICUBIC).tobytes()
    z0, z1, (cx0, cy0), (cx1, cy1) = motion
    proc = subprocess.Popen(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-s", f"{W}x{H}", "-r", str(fps), "-i", "-", "-vf", look, "-c:v", "libx264", "-preset", "ultrafast",
         "-crf", "13", "-pix_fmt", "yuv420p", "-r", str(fps), str(out_path)], stdin=subprocess.PIPE)
    guard = threading.Timer(ENCODE_TIMEOUT, proc.kill)   # a stalled encoder would block the pipe write forever
    guard.start()
    try:
        for i in range(frames):
            p = _ease(i / max(1, frames - 1))
            z = z0 + (z1 - z0) * p
            s = over / z                      # source pixels per output pixel
            ww, hh = W * s, H * s             # visible window in source pixels
            ncx = min(1.0, max(0.0, cx0 + (cx1 - cx0) * p))
            ncy = min(1.0, max(0.0, cy0 + (cy1 - cy0) * p))
            proc.stdin.write(warp(s, (SW - ww) * ncx, (SH - hh) * ncy))
        proc.stdin.close()
        code = proc.wait()
    except (BrokenPipeError, OSError) as e:
        proc.kill()
        proc.wait()
        raise RuntimeError(f"shot encode failed ({type(e).__name__}): {out_path}") from e
    finally:
        guard.cancel()
    if code != 0:
        raise RuntimeError(f"shot encode failed: {out_path}")
    return str(out_path)


def card_shot(args) -> str:
    """Cut one shot out of the HyperFrames card reel, encoded like every other shot so the concat can copy."""
    reel, out_path, offset, frames, fps = args
    _run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{offset:.3f}", "-i", str(reel),
          "-frames:v", str(frames), "-vf", "format=yuv420p", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "13",
          "-pix_fmt", "yuv420p", "-r", str(fps), str(out_path)])
    return str(out_path)


def clip_shot(args) -> str:
    """Cut a shot from an owner-made Flow clip: cover-fit to the frame, graded like the stills, audio dropped.
    Falls back to the clip's own first frame with the usual motion if the cut fails."""
    clip, out_path, offset, frames, fps, W, H, look, fallback = args
    vf = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={fps},{look}"
    try:
        _run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{offset:.3f}", "-i", str(clip), "-frames:v", str(frames),
              "-an", "-vf", vf, "-c:v", "libx264", "-preset", "ultrafast", "-crf", "13", "-pix_fmt", "yuv420p", "-r", str(fps),
              str(out_path)])
    except RuntimeError:
        render_shot(fallback)
    return str(out_path)


def _run(cmd: list[str]) -> None:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=ENCODE_TIMEOUT)
    except subprocess.TimeoutExpired as e:
        raise RuntimeError(f"ffmpeg timed out after {ENCODE_TIMEOUT}s: {cmd[-1]}") from e
    if p.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {p.stderr[-1500:]}")


def night_page(out: Path) -> Path:
    """The explainer look's page as a picture: night navy with the brand gold glow. The base of its cover."""
    W, H = 1080, 1920
    top, bottom = (0x12, 0x25, 0x4d), (0x03, 0x06, 0x0f)
    im = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(im)
    for y in range(H):
        p = y / H
        d.line([(0, y), (W, y)], fill=tuple(round(a + (b - a) * p) for a, b in zip(top, bottom)))
    glow = Image.new("RGB", (W, H), (0x0b, 0x16, 0x30))
    ImageDraw.Draw(glow).ellipse([140, 300, 940, 1100], fill=(0xff, 0xd2, 0x3f))
    im = Image.blend(im, glow.filter(ImageFilter.GaussianBlur(220)), 0.3)
    im.save(out, "JPEG", quality=92)
    return out


def paper_page(out: Path) -> Path:
    """The ledger's page as a picture: warm paper, a soft gold glow, ruled lines. The base of a drawn video's cover."""
    W, H = 1080, 1920
    top, bottom = (0xfb, 0xf4, 0xe3), (0xe9, 0xdf, 0xc4)
    im = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(im)
    for y in range(H):
        p = y / H
        d.line([(0, y), (W, y)], fill=tuple(round(a + (b - a) * p) for a, b in zip(top, bottom)))
    glow = Image.new("RGB", (W, H), (0xfb, 0xf4, 0xe3))
    ImageDraw.Draw(glow).ellipse([90, 230, 990, 1130], fill=(0xff, 0xd2, 0x3f))
    im = Image.blend(im, glow.filter(ImageFilter.GaussianBlur(220)), 0.35)
    d = ImageDraw.Draw(im)
    for k in range(5, 17):
        d.line([(90, 150 + k * 100), (990, 150 + k * 100)], fill=(0xc9, 0xbb, 0x95), width=3)
    im.save(out, "JPEG", quality=92)
    return out


def cover_image(first_image: str, hook: str, out: Path, accent: str) -> None:
    W, H = 1080, 1920
    im = Image.open(first_image).convert("RGB")
    sw, sh = im.size
    sc = max(W / sw, H / sh)
    im = im.resize((round(sw * sc), round(sh * sc)), Image.LANCZOS)
    left, top = (im.width - W) // 2, (im.height - H) // 2
    im = im.crop((left, top, left + W, top + H))
    d = ImageDraw.Draw(im)
    font = ImageFont.truetype(str(Paths.fonts / "Montserrat-Black.ttf"), 92)
    lines = captions.wrap_hook(hook, 14)
    y = 360
    for line in lines:
        bbox = d.textbbox((0, 0), line, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        x = (W - tw) // 2
        d.rectangle([x - 28, y - 18, x + tw + 28, y + th + 34], fill=accent)
        d.text((x, y - bbox[1]), line, font=font, fill="#101010")
        y += th + 64
    im.save(out, "JPEG", quality=92)


# ------------------------------------------------------------------ designed covers and thumbnails (script["cover"], optional)
COVER_STYLES = ("block", "outline", "band", "stack", "split", "frame")
COVER_POSITIONS = ("upper", "middle", "lower")


def _fit_lines(d, words: list[str], font_path: str, max_w: int, max_lines: int, start: int, floor: int = 60):
    """Biggest type that fits: try sizes from `start` down, greedy-wrapping words into at most max_lines lines."""
    for size in range(start, floor - 1, -6):
        font = ImageFont.truetype(font_path, size)
        lines, cur = [], []
        for w in words:
            trial = " ".join(cur + [w])
            if cur and d.textlength(trial, font=font) > max_w:
                lines.append(cur)
                cur = [w]
            else:
                cur.append(w)
        if cur:
            lines.append(cur)
        if len(lines) <= max_lines and all(d.textlength(" ".join(ln), font=font) <= max_w for ln in lines):
            return font, lines
    return ImageFont.truetype(font_path, floor), [[w] for w in words]


def _fill(still: str, W: int, H: int) -> Image.Image:
    im = Image.open(still).convert("RGB")
    sc = max(W / im.width, H / im.height)
    im = im.resize((round(im.width * sc), round(im.height * sc)), Image.LANCZOS)
    left, top = (im.width - W) // 2, (im.height - H) // 2
    return im.crop((left, top, left + W, top + H))


def _shade(im: Image.Image, y0: int, y1: int, strength: int = 170) -> Image.Image:
    """Darken a horizontal region with soft edges so light type reads on any picture."""
    mask = Image.new("L", im.size, 0)
    md = ImageDraw.Draw(mask)
    pad = max(40, (y1 - y0) // 3)
    for i in range(pad):
        a = int(strength * (i + 1) / pad)
        md.line([(0, y0 - pad + i), (im.width, y0 - pad + i)], fill=a)
        md.line([(0, y1 + pad - i), (im.width, y1 + pad - i)], fill=a)
    md.rectangle([0, y0, im.width, y1], fill=strength)
    return Image.composite(Image.new("RGB", im.size, "black"), im, mask)


def designed_image(still: str, design: dict, out: Path, size: tuple[int, int] = (1080, 1920), brand: bool = True) -> Path:
    """A cover or thumbnail with its own palette, type treatment and position (owner, 2026-12-03: no more identical grid).
    design: {"words": 2-5 words, "accent_word": one of them, "style": COVER_STYLES, "position": COVER_POSITIONS,
             "palette": [accent, ink, paper], "font": anton|montserrat|bebas, "beat": which still}. The brand mark stays small and in one place so the grid reads as one channel."""
    W, H = size
    style = design.get("style") if design.get("style") in COVER_STYLES else "block"
    pos = design.get("position") if design.get("position") in COVER_POSITIONS else "middle"
    accent, ink, paper = (list(design.get("palette") or []) + ["#FFD400", "#101010", "#FFFFFF"])[:3]
    words = str(design.get("words", "")).upper().split()[:6]
    hot = str(design.get("accent_word", "")).upper().strip(".,!?")
    im = _fill(still, W, H)
    d = ImageDraw.Draw(im)
    landscape = W > H
    margin = int(W * (0.06 if landscape else 0.08))
    fonts = {"anton": "Anton-Regular.ttf", "montserrat": "Montserrat-Black.ttf", "bebas": "BebasNeue-Regular.ttf"}
    font_path = str(Paths.fonts / fonts.get(str(design.get("font", "")).lower(),
                                            "Anton-Regular.ttf" if style in ("stack", "split") else "Montserrat-Black.ttf"))
    tall = font_path.endswith(("Anton-Regular.ttf", "BebasNeue-Regular.ttf"))
    max_lines = 2 if landscape else 3
    font, lines = _fit_lines(d, words, font_path, W - 2 * margin - (40 if style == "block" else 0), max_lines,
                             int(H * (0.30 if landscape else 0.12)))
    asc, desc = font.getmetrics()
    lh = int((asc + desc) * (0.98 if tall else 1.08))
    block_h = lh * len(lines)
    centre = {"upper": 0.30, "middle": 0.50, "lower": 0.68}[pos] if not landscape else 0.5
    y0 = int(H * centre - block_h / 2)
    floor_y = H - int(H * (0.14 if not landscape else 0.12)) - int(lh * 0.2)   # never run into the brand mark
    y0 = max(int(H * 0.06), min(y0, floor_y - block_h))
    if style in ("outline", "stack", "split"):
        im = _shade(im, y0 - 20, y0 + block_h + 20, 150 if style != "split" else 200)
        d = ImageDraw.Draw(im)
    if style == "band":
        d.rectangle([0, y0 - int(lh * 0.25), W, y0 + block_h + int(lh * 0.15)], fill=accent)
    if style == "frame":
        t = int(W * 0.035)
        d.rectangle([t // 2, t // 2, W - t // 2, H - t // 2], outline=accent, width=t)
    y = y0
    for ln in lines:
        text = " ".join(ln)
        tw = d.textlength(text, font=font)
        x = margin if style == "stack" else (W - tw) / 2
        if style == "block":
            bb = d.textbbox((x, y), text, font=font)
            d.rectangle([bb[0] - 24, bb[1] - 16, bb[2] + 24, bb[3] + 22], fill=accent)
        cx = x
        for w in ln:
            piece = w + " "
            colour = {"block": ink, "band": ink}.get(style, paper)
            if w.strip(".,!?") == hot and style not in ("block", "band"):
                colour = accent
            elif w.strip(".,!?") == hot and style == "band":     # inverted: accent type on an ink box, readable on any band colour
                bb = d.textbbox((cx, y), w, font=font)
                d.rectangle([bb[0] - 10, bb[1] - 8, bb[2] + 10, bb[3] + 10], fill=ink)
                colour = accent
            stroke = {"outline": max(4, font.size // 18), "frame": max(3, font.size // 22)}.get(style, 0)
            d.text((cx, y), w, font=font, fill=colour, stroke_width=stroke, stroke_fill=ink if stroke else None)
            cx += d.textlength(piece, font=font)
        y += lh
    if style == "stack":
        d.rectangle([margin, y0 - int(lh * 0.35), margin + int(W * 0.18), y0 - int(lh * 0.35) + max(8, H // 160)], fill=accent)
    if brand:
        bf = ImageFont.truetype(str(Paths.fonts / "Montserrat-ExtraBold.ttf"), max(22, H // 56))
        mark = "QUIET MONEY"
        mw = d.textlength(mark, font=bf)
        by = H - int(H * (0.11 if not landscape else 0.09))
        d.text(((W - mw) / 2, by), mark, font=bf, fill="#FFFFFF", stroke_width=2, stroke_fill="#000000")
    out.parent.mkdir(parents=True, exist_ok=True)
    quality = 92
    while True:
        im.save(out, "JPEG", quality=quality, optimize=True)
        if out.stat().st_size < 2_000_000 or quality <= 60:
            break
        quality -= 8
    return out


def cover_design(script: dict) -> dict | None:
    c = script.get("cover")
    return c if isinstance(c, dict) and str(c.get("words", "")).strip() else None


def cover_still(imgs: list[dict], design: dict | None) -> str | None:
    """The still a designed cover is built from: the design's beat when it has a picture, else the first still."""
    if design is not None:
        try:
            row = imgs[int(design.get("beat", 0))]
            if row.get("path") and Path(row["path"]).exists():
                return row["path"]
        except (ValueError, IndexError, TypeError):
            pass
    return imgs[0]["path"] if imgs else None


def run(job, script: dict, voice: dict, imgs: list[dict]) -> dict:
    cfg = config.load()["production"]
    pillar = config.pillar(job.pillar)
    W, H, fps = cfg["width"], cfg["height"], cfg["fps"]
    total = voice["duration"]
    work = job.dir / "shots"
    work.mkdir(exist_ok=True)

    spans = {i: tuple(b) for i, b in enumerate(voice["beats"])}
    card_specs = {r["beat"]: r["card"] for r in imgs if r.get("card")}
    drafts = sketch.candidates(imgs)                 # motion scenes that may replace a still, if the rendered frames pass a review
    reel = cards.render_reel(job, {**card_specs, **drafts}, spans, job.pillar, cfg["accent"], fps) if (card_specs or drafts) else None
    if reel and drafts:
        try:       # an optional lane: whatever goes wrong in it, every beat keeps its still and the first reel stays valid
            reel, kept, report = sketch.settle(job, reel, {**card_specs, **drafts}, drafts, voice["beats"], script,
                                               lambda picked: cards.render_reel(job, picked, spans, job.pillar, cfg["accent"], fps, name="reel2"))
            sketch.apply_to_rows(imgs, kept, report)
            write_atomic(job.dir / "images.json", json.dumps(imgs, indent=1))
        except Exception as e:   # noqa: BLE001
            events.emit("SKETCH_FAILED", job=job.id, error=f"{type(e).__name__}: {e}"[:200], stage="review")
    look_pick = job.artifacts.get("look") or {}
    shots = plan_shots(voice["beats"], imgs, fps, cfg["shot_max_seconds"], job.id, look_pick.get("camera"))
    expected = round(total * fps)
    have = sum(s["frames"] for s in shots)
    if have != expected and shots:          # absorb rounding so video length == audio length
        shots[-1]["frames"] += expected - have
    grade = GRADES.get(pillar.grade, GRADES["warm"])
    vig = "PI/7" if pillar.grade == "clean" else "PI/4.6"
    look = f"{grade},vignette={vig},noise=alls=3:allf=t+u,format=yuv420p"
    tasks, card_tasks, clip_tasks = [], [], []
    for i, s in enumerate(shots):
        out_i = work / f"shot{i:03d}.mp4"
        if s.get("clip") and Path(s["clip"]).exists() and s["image"]:   # owner's Flow clip as the hook; the still is its fallback
            offset = max(0.0, s["start"] - voice["beats"][s["beat"]][0])
            clip_tasks.append((s["clip"], out_i, offset, s["frames"], fps, W, H, look,
                               (s["image"], out_i, s["frames"], s["motion"], W, H, fps, look)))
        elif s.get("card") and reel:       # card beat: offset inside its card's slot in the reel
            beat_start = voice["beats"][s["beat"]][0]
            card_tasks.append((reel[0], out_i, reel[1][s["beat"]] + max(0.0, s["start"] - beat_start), s["frames"], fps))
        else:
            if s["image"] is None:       # card beat whose reel failed: fall back to generated placeholder art
                from faceless.providers import images as image_providers
                s["image"] = str(Paths.cache / f"{job.id}-fallback{s['beat']}.jpg")
                image_providers.procedural("abstract", 864, 1536, s["beat"], s["image"])
            tasks.append((s["image"], out_i, s["frames"], s["motion"], W, H, fps, look))
    with ProcessPoolExecutor(max_workers=4) as ex:
        list(ex.map(render_shot, tasks))
        list(ex.map(card_shot, card_tasks))
        list(ex.map(clip_shot, clip_tasks))
    tasks += [(None, t[1]) for t in card_tasks + clip_tasks]
    tasks.sort(key=lambda t: t[1].name)
    concat = work / "concat.txt"
    concat.write_text("".join(f"file '{t[1].name}'\n" for t in tasks), encoding="utf-8")
    raw = job.dir / "raw.mp4"
    _run(["ffmpeg", "-hide_banner", "-y", "-f", "concat", "-safe", "0", "-i", str(concat), "-c", "copy", str(raw)])

    # audio beds
    seed = int(hashlib.sha1(job.id.encode(), usedforsecurity=False).hexdigest()[:8], 16)
    cut_times = [s["start"] for s in shots[1:]]
    music_wav, sfx_wav = job.dir / "music.wav", job.dir / "sfx.wav"
    mode = cfg.get("music", "procedural")
    bed = "procedural"
    track = musiclib.pick(job.pillar, seed) if mode == "library" else None
    if track:       # a real instrumental bed from the library, from a seed-chosen start so one track never sounds the same twice
        length = musiclib._duration(track)
        start = (seed % 1000) / 1000 * max(0.0, length - total - 3.0)
        _run(["ffmpeg", "-hide_banner", "-y", "-ss", f"{start:.2f}", "-stream_loop", "-1", "-i", str(track), "-t", f"{total + 0.5:.2f}", "-ac", "1",
              "-ar", "44100", "-af", "acompressor=threshold=0.06:ratio=3:attack=60:release=500,loudnorm=I=-17.5:TP=-2:LRA=5,"
              f"afade=t=in:d=0.8,afade=t=out:st={max(0.0, total - 1.5):.2f}:d=2.0", str(music_wav)])
        bed = track.name
    elif mode in ("procedural", "library"):
        music.write_wav(music_wav, music.ambient_bed(total + 0.5, pillar.music_key, 84 + seed % 12, seed))
    elif mode != "none" and Path(mode).exists():
        _run(["ffmpeg", "-hide_banner", "-y", "-stream_loop", "-1", "-i", mode, "-t", f"{total + 0.5:.2f}",
              "-ac", "1", "-ar", "44100", str(music_wav)])
    else:
        music.write_wav(music_wav, music.ambient_bed(total + 0.5) * 0)
    try:        # sound effects tied to what the drawn series shows (coin pings, chomps, bells), when the reel recorded any
        hits = [(float(t), str(k)) for t, k in json.loads((job.dir / "sfx_events.json").read_text(encoding="utf-8"))]
    except (OSError, ValueError):
        hits = []
    music.write_wav(sfx_wav, music.sfx_track(total + 0.5, cut_times, seed, hits))

    ass = job.dir / "captions.ass"
    covered = captions.build(script, voice, ass, skip_callouts={i for i in card_specs if reel})

    accent = cfg["accent"].lstrip("#")
    fonts = str(Paths.fonts)
    vf = (f"color=c=0x{accent}:s={W}x10:r={fps}[bar];"
          f"[0:v]unsharp=5:5:0.7:5:5:0.0,noise=alls=5:allf=t[s];"
          f"[s][bar]overlay=x='-w+W*t/{total:.3f}':y=0:shortest=1[p];"
          f"[p]ass=filename='{ass}':fontsdir='{fonts}'[v]")
    af = (f"[1:a]aresample=48000,asplit=2[vo1][vo2];"
          f"[2:a]aresample=48000,volume={cfg['music_volume']}[mu];"
          f"[mu][vo1]sidechaincompress=threshold=0.03:ratio=4:attack=15:release=350[duck];"
          f"[3:a]aresample=48000,volume={cfg['sfx_volume']}[fx];"
          f"[vo2][duck][fx]amix=inputs=3:duration=first:normalize=0,"
          f"loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[a]")
    out = job.dir / "final.mp4"
    _run(["ffmpeg", "-hide_banner", "-y", "-i", str(raw), "-i", str(job.dir / "voice.wav"), "-i", str(music_wav),
          "-i", str(sfx_wav), "-filter_complex", vf + ";" + af, "-map", "[v]", "-map", "[a]",
          "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-maxrate", "16M", "-bufsize", "32M",
          "-profile:v", "high", "-pix_fmt", "yuv420p",
          "-r", str(fps), "-c:a", "aac", "-b:a", "192k", "-ac", "2", "-t", f"{total:.3f}",
          "-movflags", "+faststart", str(out)])
    cover = job.dir / "cover.jpg"
    page = night_page if (job.artifacts or {}).get("style") == "explainer" else paper_page
    first = imgs[0]["path"] or str(page(job.dir / "cover-paper.jpg"))     # a drawn video has no still: its cover is the hook on ledger paper (explainer: night navy)
    design = cover_design(script)
    thumb = None
    if design and cover_still(imgs, design):       # this video's own cover and a 1280x720 thumbnail, from its own best still
        still = cover_still(imgs, design)
        designed_image(still, design, cover)
        thumb = designed_image(still, design, job.dir / "thumbnail.jpg", size=(1280, 720))
    else:
        cover_image(first, script.get("hook_text") or script["title"], cover, cfg["accent"])
    (job.dir / "cover-paper.jpg").unlink(missing_ok=True)
    for t in tasks:  # shots are reproducible from cache; keep the job folder light
        Path(t[1]).unlink(missing_ok=True)
    raw.unlink(missing_ok=True)
    if reel:      # the reel is large and reproducible; keep the small index.html as the record of what was drawn
        Path(reel[0]).unlink(missing_ok=True)
        for f in (job.dir / "cards" / "assets").glob("*.ttf"):
            f.unlink(missing_ok=True)
    info = {"video": str(out), "cover": str(cover), **({"thumbnail": str(thumb)} if thumb else {}), "shots": len(shots), "captioned_words": covered,
            "avg_shot": round(total / max(1, len(shots)), 2),
            "cards": len(card_specs) if reel else 0, "clips": len(clip_tasks), "music": bed,
            "look": {**look_pick, "grade": pillar.grade} if look_pick else None}
    write_atomic(job.dir / "render.json", json.dumps(info, indent=1))
    events.emit("RENDERED", job=job.id, **info)
    return info
