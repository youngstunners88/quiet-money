"""d22 living stills: turns each Flow still into a two-shot moving clip (depth drift, weather, light events, transitions, data graphics on the spoken word).

usage: PYTHONPATH=. .venv/bin/python production/d22/motion.py SLOT [--preview]      -> production/output/<day>/<job>/clips/beatNN.mp4 (or a contact sheet)
The clips go into the normal render through images.json rows with a "clip" (see finish.py). Nothing here changes a number or a spoken line.
"""
import json, math, random, subprocess, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

R = Path(__file__).resolve().parents[2]
W, H, FPS = 1080, 1920, 30
GOLD, WHITE, GREEN, RED = (255, 210, 63), (255, 255, 255), (46, 229, 157), (255, 92, 72)
FONTS = R / "assets/fonts"
ease = lambda p: 0.5 - 0.5 * math.cos(math.pi * min(1, max(0, p)))
out3 = lambda p: 1 - (1 - min(1, max(0, p))) ** 3


def back(p):
    p = min(1, max(0, p)); return 1 + 2.4 * (p - 1) ** 3 + 1.4 * (p - 1) ** 2


# ---- per video: weather layer, transition, tint of the light leak, and per beat (move, focus x, focus y, light event)
LOOK = {
    1: dict(fx="confetti_snow", trans="flash", leak=(255, 170, 60)),
    3: dict(fx="pollen", trans="wipe_up", leak=(190, 255, 120)),
    5: dict(fx="dust", trans="whip", leak=(255, 120, 60)),
    6: dict(fx="mist", trans="zoom", leak=(255, 180, 80)),
    8: dict(fx="gold", trans="seam", leak=(255, 200, 70)),
    10: dict(fx="static", trans="glitch", leak=(60, 220, 210)),
}
MOVES = ["push", "rise", "left", "pull", "right", "drop"]
LIGHT = {(6, 6): "lightning", (1, 5): "flicker", (10, 1): "flicker", (10, 2): "flicker", (10, 5): "pulse", (3, 9): "flicker",
         (5, 2): "flicker", (6, 8): "pulse", (6, 9): "pulse", (8, 1): "pulse", (8, 12): "pulse", (1, 12): "pulse", (3, 7): "pulse", (10, 4): "pulse"}
FOCUS = {}   # (slot, beat): (x, y) of the close shot, filled from focus.json after looking at the stills
_f = R / "production/d22/focus.json"
if _f.is_file():
    FOCUS = {tuple(map(int, k.split("/"))): v for k, v in json.loads(_f.read_text()).items()}


def font(name, size): return ImageFont.truetype(str(FONTS / name), size)


# ---------------------------------------------------------------- data graphics: only figures the script already says or the research brief sources
def g_people(d, t, at):
    """01 beat 7: two crowds of 50; 23 lit (46%) against 2 lit (4%)."""
    f = font("Montserrat-Black.ttf", 40)
    for side, (n, lab, t0) in enumerate(((23, "MADE A RESOLUTION", at[0]), (2, "DID NOT", at[1]))):
        x0 = 120 + side * 460
        for k in range(50):
            a = out3((t - 0.15 - k * 0.012) * 4)
            if a <= 0: continue
            x, y = x0 + (k % 10) * 40, 760 + (k // 10) * 52
            on = k < n and t > t0 + k * 0.03
            c = GOLD if on else (150, 160, 185)
            r = 11 * a * (1.25 if on else 1)
            d.ellipse([x - r * .75, y - r * 1.5, x + r * .75, y - r * .1], fill=c); d.rounded_rectangle([x - r, y, x + r, y + r * 1.6], r * .8, fill=c)
        f2 = font("Montserrat-Black.ttf", 30)
        d.text((x0 + 180, 1035), lab, font=f2, fill=WHITE, anchor="mm", stroke_width=5, stroke_fill=(0, 0, 0))


def g_drop(d, t, at):
    """06 beat 1: solar cost per MWh, IRENA: 408 dollars in 2010, 44 in 2025."""
    vals = (408, 344, 260, 203, 181, 134, 117, 94, 79, 68, 58, 54, 50, 44, 44, 44)
    p = ease((t - at[0]) / 1.8); n = 1 + p * 15
    pts = [(130 + i * 54, 1060 - v / 408 * 270) for i, v in enumerate(vals)]
    k = int(n); line = pts[:k]
    if k < 16: a, b = pts[k - 1], pts[k]; line.append((a[0] + (b[0] - a[0]) * (n - k), a[1] + (b[1] - a[1]) * (n - k)))
    if len(line) > 1:
        d.line(line, fill=(0, 0, 0), width=22, joint="curve"); d.line(line, fill=GOLD, width=12, joint="curve")
    x, y = line[-1]; d.ellipse([x - 16, y - 16, x + 16, y + 16], fill=WHITE)
    f = font("Montserrat-Black.ttf", 34)
    for xx, s, on in ((150, "2010", True), (930, "2025", p > .95)):
        if on: d.text((xx, 1100), s, font=f, fill=WHITE, anchor="mm", stroke_width=5, stroke_fill=(0, 0, 0))


def g_ring(share):
    def g(d, t, at):
        p = out3((t - at[0]) / 0.9); cx, cy, r = 540, 900, 170
        d.arc([cx - r, cy - r, cx + r, cy + r], 0, 360, fill=(70, 80, 100), width=44)
        d.arc([cx - r, cy - r, cx + r, cy + r], -90, -90 + 360 * share * p, fill=GREEN, width=44)
    return g


def g_clock(d, t, at):
    """05 beat 2: 1 h 37 min as a slice of a 24 hour clock."""
    p = out3((t - at[0]) / 1.0); cx, cy, r = 540, 900, 170
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=WHITE, width=8)
    for k in range(24):
        a = math.radians(k * 15); q = r - (26 if k % 6 == 0 else 14)
        d.line([cx + q * math.sin(a), cy - q * math.cos(a), cx + (r - 6) * math.sin(a), cy - (r - 6) * math.cos(a)], fill=WHITE, width=5)
    d.pieslice([cx - r + 34, cy - r + 34, cx + r - 34, cy + r - 34], -90, -90 + 360 * (97 / 1440) * p, fill=RED)


def g_bars(a, b, la, lb):
    def g(d, t, at):
        m = max(a, b)
        for v, lab, y, t0, c in ((a, la, 860, at[0], GOLD), (b, lb, 980, at[1], RED)):
            p = back((t - t0) / 0.6) if t > t0 else 0
            if p <= 0: continue
            d.rounded_rectangle([110, y, 110 + max(30, 760 * v / m * p), y + 78], 14, fill=c, outline=(0, 0, 0), width=5)
            d.text((130 if v / m > .4 else 110 + 760 * v / m + 24, y + 39), lab, font=font("Montserrat-Black.ttf", 40),
                   fill=(16, 16, 16) if v / m > .4 else WHITE, anchor="lm", stroke_width=0 if v / m > .4 else 5, stroke_fill=(0, 0, 0))
    return g


def g_checks(d, t, at):
    for k, (lab, t0) in enumerate(zip(("WARRANTY", "A PART", "A REPAIRER"), at)):
        p = back((t - t0) / 0.4) if t > t0 else 0
        if p <= 0: continue
        y = 790 + k * 105; x = 540 - 330 * p
        d.rounded_rectangle([x, y, x + 84, y + 84], 14, fill=GOLD, outline=(0, 0, 0), width=5)
        d.line([(x + 18, y + 44), (x + 36, y + 62), (x + 68, y + 22)], fill=(16, 16, 16), width=12, joint="curve")
        d.text((x + 115, y + 42), lab, font=font("Montserrat-Black.ttf", 58), fill=WHITE, anchor="lm", stroke_width=7, stroke_fill=(0, 0, 0))


def g_timer(d, t, at):
    """10 beat 4: a shop countdown that speeds up like a pulse; story prop, no claim."""
    left = max(0, 299 - int((t ** 1.7) * 9)); s = f"{left // 60:02d}:{left % 60:02d}"
    j = 6 * math.sin(t * 40) * min(1, t / 3)
    d.text((540 + j, 900), s, font=font("Anton-Regular.ttf", 230), fill=RED, anchor="mm", stroke_width=10, stroke_fill=(0, 0, 0))


GFX = {(1, 7): (g_people, ("forty", "four")), (6, 1): (g_drop, ("costs",)), (6, 3): (g_ring(.17), ("sixth",)), (6, 4): (g_ring(.05), ("twentieth",)),
       (5, 2): (g_clock, ("hour",)), (8, 9): (g_bars(30, 300, "$30 FIX", "$300 NEW"), ("thirty", "three")), (8, 7): (g_checks, ("warranty", "part", "repairer")),
       (10, 4): (g_timer, ())}


# ---------------------------------------------------------------- weather layers (drawn small and scaled: soft and cheap)
class Weather:
    def __init__(self, kind, seed):
        self.k = kind; r = random.Random(seed)
        self.p = [(r.random(), r.random(), r.random(), r.random(), r.random()) for _ in range({"static": 0, "mist": 46}.get(kind, 90))]

    def draw(self, img, t, beat):
        if self.k == "static": return self.static(img, t)
        lay = np.zeros((H // 2, W // 2, 3), np.uint8); w, h = W // 2, H // 2
        for i, (a, b, c, e, g) in enumerate(self.p):
            z = 0.3 + c * c * 1.6                                   # near things are bigger, faster and blurrier
            if self.k == "confetti_snow":
                x = (a * w + 26 * math.sin(t * (1 + e) + g * 6) * z) % w; y = (b * h + t * 95 * z) % h
                if beat <= 5:
                    col = [(255, 200, 60), (240, 240, 255), (255, 90, 90), (90, 190, 255)][i % 4]
                    ang = t * 240 * (e - .5) + g * 360; s = 4.5 * z
                    box = cv2.boxPoints(((x, y), (s * 2, max(1, s * abs(math.sin(t * 5 * e + g * 6)))), ang)).astype(np.int32)
                    cv2.fillConvexPoly(lay, box, col, cv2.LINE_AA)
                else: cv2.circle(lay, (int(x), int(y)), max(1, int(2.6 * z)), (205, 215, 235), -1, cv2.LINE_AA)
            else:
                rise = {"pollen": -16, "dust": -9, "mist": -5, "gold": -30}[self.k]
                x = (a * w + 34 * math.sin(t * .6 * (1 + e) + g * 6) * z + (t * 26 * z if self.k == "mist" else 0)) % w; y = (b * h + t * rise * z) % h
                tw = .45 + .55 * math.sin(t * (2 + 3 * e) + g * 6) ** 2
                col = {"pollen": (225, 255, 150), "dust": (255, 225, 170), "mist": (150, 165, 185), "gold": (255, 200, 60)}[self.k]
                rad = 34 * z if self.k == "mist" else (1.1 + 2.3 * z)
                cv2.circle(lay, (int(x), int(y)), max(1, int(rad)), tuple(int(v * tw * (.16 if self.k == "mist" else 1)) for v in col), -1, cv2.LINE_AA)
        lay = cv2.GaussianBlur(lay, (0, 0), 14 if self.k == "mist" else 1.1)
        lay = cv2.resize(lay, (W, H), interpolation=cv2.INTER_LINEAR)
        return 255 - cv2.multiply(255 - img, 255 - lay, scale=1 / 255)      # screen

    def static(self, img, t):
        f = int(t * FPS); y = (f * 37) % (H + 400) - 200                    # a slow phone-screen scan band and faint lines
        out = img.copy(); a, b = max(0, y), min(H, y + 120)
        if b > a: out[a:b] = cv2.convertScaleAbs(out[a:b], alpha=1.12, beta=6)
        out[(f // 2) % 4::4] = (out[(f // 2) % 4::4] * .93).astype(np.uint8)
        return out


class Beat:
    """One beat: shot A (wide, drifting in depth) then shot B (close on the focus point), cut at the same 55% the engine cuts at."""
    def __init__(self, slot, beat, path, dur, words):
        self.slot, self.beat, self.dur = slot, beat, dur
        im = cv2.cvtColor(cv2.imread(str(path)), cv2.COLOR_BGR2RGB)
        k = max(W / im.shape[1], H / im.shape[0]) * 1.0
        self.im = cv2.resize(im, (round(im.shape[1] * k), round(im.shape[0] * k)), interpolation=cv2.INTER_LANCZOS4)[:H, :W]
        rnd = random.Random(slot * 100 + beat)
        self.fx, self.fy = FOCUS.get((slot, beat), (.5, .4)); self.move = MOVES[(beat - 1 + slot) % 6]
        self.w = Weather(LOOK[slot]["fx"], slot * 100 + beat); self.light = LIGHT.get((slot, beat)); self.split = dur * .55 if dur > 3.2 else 99
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); self.xx, self.yy = xx, yy
        cx, cy = self.fx * W, self.fy * H
        rr = np.sqrt(((xx - cx) / W) ** 2 + ((yy - cy) / H) ** 2 * 1.6)
        self.depth = np.clip(rr * 1.3, 0, 1) ** 1.4 * .7 + (yy / H) ** 2 * .3     # edges and floor come nearer than the subject
        self.sway = rnd.choice((-1, 1)); self.gfx = GFX.get((slot, beat)); self.at = ()
        if self.gfx:
            at, frm = [], 0
            for want in self.gfx[1]:
                hit = next((i for i, w in enumerate(words) if i >= frm and w[0].startswith(want)), None)
                at.append(words[hit][1] if hit is not None else 0.4); frm = hit + 1 if hit is not None else frm
            self.at = tuple(at)

    def frame(self, t):
        A = t < self.split; p = ease(t / min(self.split, self.dur)) if A else ease((t - self.split) / max(.1, self.dur - self.split))
        z0, z1, dx, dy, par = {"push": (1.03, 1.17, 0, 0, .10), "pull": (1.20, 1.04, 0, 0, -.09), "left": (1.14, 1.16, .05, 0, .04), "right": (1.14, 1.16, -.05, 0, .04),
                               "rise": (1.13, 1.17, 0, .05, .06), "drop": (1.17, 1.13, 0, -.05, .05)}[self.move]
        cx, cy = .5, .5
        if not A:
            z0, z1, dx, dy, par = 1.42, 1.58, .02 * self.sway, -.015, .07
            hw = .5 / z0; cx, cy = min(1 - hw, max(hw, self.fx)), min(1 - hw, max(hw, self.fy + .06))
        z = z0 + (z1 - z0) * p; hand = (math.sin(t * 1.7 + self.beat) * 2.2, math.sin(t * 1.3 + self.beat * 2) * 2.2)
        ox, oy = (cx + dx * (p * 2 - 1)) * W + hand[0], (cy + dy * (p * 2 - 1)) * H + hand[1]
        s = 1 / (z * (1 + par * p * self.depth))
        img = cv2.remap(self.im, (self.xx - W / 2) * s + ox, (self.yy - H / 2) * s + oy, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
        g = 1.0
        if self.light == "flicker": g = .90 + .16 * abs(math.sin(t * 9 + math.sin(t * 23)))
        if self.light == "pulse": g = 1 + .13 * math.sin(t * 2.6) ** 2
        if self.light == "lightning":
            q = (t + .6) % 2.6; g = 1 + (.42 * math.exp(-q * 9) + (.30 * math.exp(-(q - .22) * 12) if q > .22 else 0))
        if g != 1: img = cv2.convertScaleAbs(img, alpha=g)
        glow = cv2.GaussianBlur(cv2.resize(cv2.subtract(img, (150, 150, 150, 0)), (W // 8, H // 8), interpolation=cv2.INTER_AREA), (0, 0), 9)
        img = cv2.add(img, cv2.convertScaleAbs(cv2.resize(glow, (W, H)), alpha=.55))
        img = self.w.draw(img, t + self.beat * 7, self.beat)
        if not A and t - self.split < .13:                                  # the inside cut lands with a small punch, not a dissolve
            img = cv2.convertScaleAbs(img, alpha=1.35 - (t - self.split) * 2.5)
        if self.gfx:
            on = min(1, t / .3, max(0, (self.dur - t) / .15)); band = np.zeros((H, 1, 1), np.float32); band[700:1130] = .52 * on
            band = cv2.GaussianBlur(band, (1, 181), 45).reshape(H, 1, 1)
            pil = Image.fromarray((img * (1 - band)).astype(np.uint8)); self.gfx[0](ImageDraw.Draw(pil), t, self.at); img = np.asarray(pil)
        return img


def transition(kind, a, b, p, leak):
    """a = last frame of the beat before, b = this frame, p = 0..1"""
    e = out3(p)
    if kind == "flash": return cv2.add(b, np.uint8([int(c * (1 - p) ** 2) for c in leak]).reshape(1, 1, 3).repeat(H, 0).repeat(W, 1))
    if kind == "whip":
        x = int(W * e); out = np.empty_like(b); out[:, :W - x] = a[:, x:]; out[:, W - x:] = b[:, :x] if x else b[:, :0]
        k = int(150 * (1 - p)) | 1; return cv2.blur(out, (k, 1))
    if kind == "wipe_up":
        y = int(H * (1 - e)); xs = np.arange(W); edge = np.clip(y + 60 * np.sin(xs / 90 + p * 6) * (1 - p) + 30 * np.sin(xs / 31), 0, H)
        m = (np.arange(H)[:, None] > edge[None, :])[..., None]; return np.where(m, b, a).astype(np.uint8)
    if kind == "zoom":
        z = 1 + 1.6 * p; M = np.float32([[z, 0, W / 2 * (1 - z)], [0, z, H * .42 * (1 - z)]]); z2 = 1 + .5 * (1 - e)
        M2 = np.float32([[z2, 0, W / 2 * (1 - z2)], [0, z2, H * .42 * (1 - z2)]])
        return cv2.addWeighted(cv2.GaussianBlur(cv2.warpAffine(a, M, (W, H)), (0, 0), 1 + 9 * p), 1 - e, cv2.warpAffine(b, M2, (W, H), borderMode=cv2.BORDER_REFLECT), e, 0)
    if kind == "seam":                                                      # a gold crack opens down the picture and the next one is behind it
        ys = np.arange(H); mid = W * .5 + 90 * np.sin(ys / 130) + 46 * np.sin(ys / 47 + 1) + 20 * np.sin(ys / 13); half = W * .75 * e
        dist = np.abs(np.arange(W)[None, :] - mid[:, None]); out = np.where((dist < half)[..., None], b, a).astype(np.float32)
        glow = np.exp(-((dist - half) / 16) ** 2)[..., None] * (1.25 - p); return np.clip(out + glow * np.float32([255, 205, 70]), 0, 255).astype(np.uint8)
    if kind == "glitch":
        out = (b if p > .45 else a).copy(); r = random.Random(int(p * 50))
        for _ in range(9):
            y = r.randrange(H - 160); h = r.randrange(20, 160); out[y:y + h] = np.roll(out[y:y + h], r.randrange(-220, 220), 1)
        s = int(26 * (1 - p)); out[..., 0] = np.roll(out[..., 0], s, 1); out[..., 2] = np.roll(out[..., 2], -s, 1); return out
    return b


def load(slot):
    v = next(x for x in json.loads((R / "production/d22-plan.json").read_text())["videos"] if x["slot"] == slot)
    vo = json.loads((R / f"production/voice/d22-2026-12-22/{slot:02d}.voice.json").read_text()); return v, vo


def beat(slot, n):
    v, vo = load(slot); s, e = vo["beats"][n - 1]; words = [(w["w"].lower().strip(".,'?!"), w["start"] - s) for w in vo["words"] if s - .02 <= w["start"] < e]
    return Beat(slot, n, v["beats"][n - 1]["file"], e - s, words)


def render(a):
    slot, n = a; cv2.setNumThreads(1); v, vo = load(slot); b = beat(slot, n); s, e = vo["beats"][n - 1]; N = round(e * FPS) - round(s * FPS) + 8
    out = R / "production/output" / v["job"][:10] / v["job"] / "clips" / f"beat{n:02d}.mp4"; out.parent.mkdir(parents=True, exist_ok=True)
    prev = None
    if n > 1: q = beat(slot, n - 1); prev = q.frame(q.dur - 1 / FPS)
    L = LOOK[slot]; T = {"flash": 7, "whip": 7, "wipe_up": 11, "zoom": 9, "seam": 13, "glitch": 8}[L["trans"]]
    p = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-c:v", "libx264", "-preset", "veryfast", "-crf", "12", "-pix_fmt", "yuv420p", str(out)], stdin=subprocess.PIPE)
    for i in range(N):
        im = b.frame(min(i / FPS, b.dur - .001))
        if prev is not None and i < T: im = transition(L["trans"], prev, im, (i + 1) / T, L["leak"])
        p.stdin.write(im.tobytes())
    p.stdin.close()
    if p.wait(timeout=120): raise RuntimeError(out)
    return out.name


def preview(slot):
    v, vo = load(slot); cells = []
    for n in range(1, 13):
        if not Path(v["beats"][n - 1]["file"]).is_file(): continue
        b = beat(slot, n); cells.append(np.vstack([cv2.resize(b.frame(b.dur * q), (216, 384), interpolation=cv2.INTER_AREA) for q in (.4, .85)]))
    img = np.hstack(cells); f = R / f".tmp/preview{slot:02d}.jpg"; Image.fromarray(img).save(f, quality=88); print(f)


if __name__ == "__main__":
    slot = int(sys.argv[1])
    if "--preview" in sys.argv: preview(slot)
    else:
        ns = [int(x) for x in sys.argv[2:]] or range(1, 13)
        with ProcessPoolExecutor(3) as ex: print(slot, list(ex.map(render, [(slot, n) for n in ns])))
