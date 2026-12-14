#!/usr/bin/env python3
"""Post-edit the 7 SA Flow clips: upscale to 1080x1920, gold Q mark bottom-right, a coded <=8 s signature ending
(5 animation styles) with a one-sentence lesson, a vocal-free music bed at 20 percent, loudnorm.
usage: .venv/bin/python tools/qm_postedit.py [KEY ...]   (no keys = all 7). Output: staging/tiktok/<key>_final.mp4,
endings in renders/endings/<key>-ending.mp4, queue copy in distribution/queue/<DAY>/<key>/{video.mp4,tiktok.txt}."""
import glob, math, os, random, shutil, subprocess, sys, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from faceless import brand
FF = os.path.expanduser("~/creative-hub/apps/ffmpeg")
DAY = "2026-11-23"
W, H, FPS, SR = 1080, 1920, 24, 48000
INK, GOLD, PAPER = (9, 9, 11), (255, 210, 63), (245, 243, 238)
T_LESSON, T_END = 3.0, 7.6           # lesson fades in at 3.0 s, ending is 7.6 s long (<= 8 s)
HASH = "#QuietMoney #IncomeFirst #SideHustle #WorkingClass #Ownership"
CTA = "Link in bio for more Quiet Money."
V = [  # key, source glob, ending style, music, lesson, caption hook
 ("q1-rank", "Conductor_shouting*", "drop", "story-2",
  "Everybody at the rank works the door. The one who owns the van gets paid from every seat.", "Everybody shouts destinations. Who owns the van?"),
 ("q2-pump", "Petrol_attendant*", "spin", "playbook-1",
  "He pumped gas and closed three bookings while the boss argued on the phone. Side income starts where you stand.", "The attendant closed 3 bookings before the boss got off the phone."),
 ("q3-bakkie", "Two_men_discussing*", "resolve", "math-1",
  "Six months of payments, then the bakkie works for you. Pay off the asset, then let it pay.", "6 months of payments. Now the bakkie pays him."),
 ("q4-broom", "Street_cleaner*", "sweep", "escape-1",
  "He sweeps the street and owns the rooms above it. The job pays the bills, the rooms pay him.", "Still sweeping streets in 2026? He owns the rooms above it."),
 ("q5-notice", "Woman_quits*", "glitch", "psychology-1",
  "She didn't quit to relax. She quit to own the risk.", "Everyone told her to keep the stable job. She gave notice anyway."),
 ("q6-collect", "Two_men_arguing*", "resolve", "myth-1",
  "Saving keeps your money safe. Collecting assets makes it work. Start collecting.", "He stopped saving. He started collecting."),
 ("q7-traffic", "Driver_argues*", "drop", "escape-2",
  "The driver argues with traffic. His son works the car. Dead time is only dead if you let it be.", "Stuck in traffic. His son is working."),
]

def run(cmd):
    subprocess.run(cmd, check=True, timeout=900, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)

# ---------- layers ----------
def centered(d, text, font, y, fill):
    w = d.textbbox((0, 0), text, font=font)[2]
    d.text(((W - w) // 2, y), text, font=font, fill=fill)

def layers(lesson):
    coin = brand.coin(300).convert("RGBA")
    word = Image.new("RGBA", (W, 300), (0, 0, 0, 0)); d = ImageDraw.Draw(word)
    centered(d, "QUIET MONEY", brand.font("Anton-Regular.ttf", 130), 0, GOLD)
    centered(d, "@quiet.money28", brand.font("Montserrat-ExtraBold.ttf", 38), 175, (232, 230, 225))
    f = brand.font("Montserrat-ExtraBold.ttf", 56)
    lines, cur = [], ""
    for w_ in lesson.split():
        t = (cur + " " + w_).strip()
        if d.textbbox((0, 0), t, font=f)[2] > 880 and cur: lines.append(cur); cur = w_
        else: cur = t
    lines.append(cur)
    les = Image.new("RGBA", (W, 80 + 78 * len(lines)), (0, 0, 0, 0)); ld = ImageDraw.Draw(les)
    ld.rectangle([(W - 160) // 2, 0, (W + 160) // 2, 8], fill=GOLD)
    for i, ln in enumerate(lines): centered(ld, ln, f, 40 + 78 * i, PAPER)
    if not lesson: les = Image.new("RGBA", (W, 1), (0, 0, 0, 0))
    glow = Image.new("RGB", (W, H), INK)
    yy, xx = np.mgrid[0:H, 0:W]
    g = np.clip(1 - np.hypot(xx - W / 2, yy - 620) / 700, 0, 1) ** 2
    arr = np.array(glow, dtype=np.float32) + g[..., None] * np.array([46, 34, 4], dtype=np.float32)
    return coin, word, les, arr.clip(0, 255).astype(np.uint8)

COIN_Y, WORD_Y, LES_Y = 470, 800, 1090
def paste(base, im, x, y, alpha=1.0):
    """alpha-composite RGBA im onto uint8 array base at (x, y), clipped to the frame"""
    if alpha <= 0: return
    x0, y0 = max(x, 0), max(y, 0); x1, y1 = min(x + im.width, W), min(y + im.height, H)
    if x1 <= x0 or y1 <= y0: return
    a = np.asarray(im.crop((x0 - x, y0 - y, x1 - x, y1 - y)), dtype=np.float32)
    m = a[..., 3:4] / 255 * alpha
    region = base[y0:y1, x0:x1].astype(np.float32)
    base[y0:y1, x0:x1] = (region * (1 - m) + a[..., :3] * m).astype(np.uint8)

def ease(x): x = min(max(x, 0.0), 1.0); return 1 - (1 - x) ** 3

# ---------- one frame per style ----------
def frame(style, t, L, parts):
    coin, word, les, bg = L
    f = bg.copy()
    wa = ease((t - parts["word_t"]) / 0.5)
    cx = (W - 300) // 2
    if style == "drop":
        if t < 0.7: y = -320 + (COIN_Y + 320) * (t / 0.7) ** 2
        else:
            u = t - 0.7; y = COIN_Y - 150 * math.exp(-3.2 * u) * abs(math.sin(math.pi * u / 0.45))
        paste(f, coin, cx, int(y))
    elif style == "spin":
        k = min(t / 2.0, 1)
        sx = 1 - (1 - abs(math.cos(math.pi * 2.4 * t))) * (1 - k)
        sx = max(sx, 0.03) * min(1, t / 0.15)
        c = coin.resize((max(int(300 * sx), 2), 300), Image.LANCZOS)
        paste(f, c, (W - c.width) // 2, COIN_Y)
    elif style == "resolve":
        k = ease(t / 2.2)
        rnd = random.Random(7)
        for _ in range(170):
            ang, r = rnd.uniform(0, 2 * math.pi), rnd.uniform(60, 150)
            sxp, syp = W / 2 + rnd.uniform(-760, 760), COIN_Y + 150 + rnd.uniform(-900, 900)
            tx, ty = W / 2 + math.cos(ang) * r, COIN_Y + 150 + math.sin(ang) * r
            px, py = sxp + (tx - sxp) * k, syp + (ty - syp) * k
            if 0 <= px < W - 8 and 0 <= py < H - 8 and k < 0.98:
                f[int(py):int(py) + 7, int(px):int(px) + 7] = GOLD
        c = coin.filter(ImageFilter.GaussianBlur(max(1, 36 * (1 - k)))) if k < 1 else coin
        s = 1 + 0.5 * (1 - k); c = c.resize((int(300 * s), int(300 * s)), Image.LANCZOS)
        paste(f, c, (W - c.width) // 2, COIN_Y + 150 - c.height // 2, alpha=k)
        if 2.2 < t < 2.9:  # pulse ring
            rr = int(150 + 260 * (t - 2.2) / 0.7); ring = Image.new("RGBA", (W, 900), (0, 0, 0, 0))
            ImageDraw.Draw(ring).ellipse([W // 2 - rr, 450 - rr, W // 2 + rr, 450 + rr], outline=GOLD + (int(200 * (1 - (t - 2.2) / 0.7)),), width=8)
            paste(f, ring, 0, COIN_Y + 150 - 450)
    elif style == "sweep":
        y = int(H * min(t / 1.4, 1) ** 1.6) if t < 1.4 else H
        card = bg.copy(); paste(card, coin, cx, COIN_Y); paste(card, word, 0, WORD_Y)
        f[:y] = card[:y]
        if t < 1.5: f[max(y - 14, 0):y + 14] = GOLD
        wa = 1.0
    elif style == "glitch":
        if t < 2.0:
            seg = int(t / 0.25); rnd = random.Random(seg)
            card = bg.copy(); paste(card, coin, cx + rnd.randint(-120, 120), COIN_Y + rnd.randint(-80, 80)); paste(card, word, rnd.randint(-60, 60), WORD_Y + rnd.randint(-40, 40))
            card = np.roll(card, (rnd.randint(-30, 30), rnd.randint(-40, 40)), axis=(0, 1))
            for ch, s in ((0, rnd.randint(-30, 30)), (2, rnd.randint(-30, 30))): card[..., ch] = np.roll(card[..., ch], s, axis=1)
            for _ in range(5):
                y0, hh = rnd.randint(0, H - 80), rnd.randint(8, 70)
                card[y0:y0 + hh] = np.roll(card[y0:y0 + hh], rnd.randint(-120, 120), axis=1)
            if seg % 3 == 1: card = 255 - card
            f = card; wa = 0
        else:
            paste(f, coin, cx, COIN_Y); wa = 1.0 if t >= 2.0 else 0
            if t < 2.25: f[..., 0] = np.roll(f[..., 0], 18, axis=1)
    if style not in ("sweep",): paste(f, word, 0, WORD_Y, wa) if style != "glitch" else paste(f, word, 0, WORD_Y, wa)
    la = ease((t - T_LESSON) / 0.5)
    if la > 0: paste(f, les, 0, LES_Y + int(24 * (1 - la)), la)
    return f

# ---------- audio ----------
def sfx(style):
    n = int(T_END * SR); a = np.zeros(n, np.float32); rnd = np.random.default_rng(3)
    def add(t0, x):
        i = int(t0 * SR); x = x[:max(n - i, 0)]; a[i:i + len(x)] += x
    def tone(f0, d, amp, dec):
        t = np.arange(int(d * SR)) / SR; return (np.sin(2 * np.pi * f0 * t) * np.exp(-dec * t) * amp).astype(np.float32)
    def thud(t0, amp=.5): add(t0, tone(62, .4, amp, 10)); add(t0, tone(130, .15, amp * .4, 25))
    def tick(t0, amp=.22): add(t0, tone(1900, .05, amp, 70))
    def whoosh(t0, d, amp=.18):
        x = rnd.standard_normal(int(d * SR)).astype(np.float32); env = np.sin(np.linspace(0, np.pi, len(x))) ** 2
        add(t0, np.convolve(x, np.ones(24) / 24, "same") * env * amp)
    def chime(t0): add(t0, tone(880, 1.2, .16, 3.5)); add(t0, tone(1320, 1.2, .1, 4.5))
    if style == "drop": thud(.7); thud(1.15, .3); thud(1.5, .15); whoosh(1.6, .5)
    elif style == "spin": [tick(0.2 + i * 0.42 / (1 + i * .15)) for i in range(5)]; whoosh(1.8, .8)
    elif style == "resolve": whoosh(0, 2.2, .22); thud(2.2, .35)
    elif style == "sweep": whoosh(0, 1.4, .3); thud(1.4, .3)
    elif style == "glitch": [tick(i * .25, .3) for i in range(8)]; thud(2.0, .4)
    chime(2.4); tick(T_LESSON, .15)
    return (a.clip(-1, 1) * 32000).astype(np.int16)

def render_ending(key, style, lesson, out):
    L = layers(lesson); parts = {"word_t": {"drop": 1.7, "spin": 1.9, "resolve": 2.3, "glitch": 2.0, "sweep": 0}[style]}
    wav = f"/tmp/claude-1000/qm/{key}-sfx.wav"
    with wave.open(wav, "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(sfx(style).tobytes())
    p = subprocess.Popen([FF, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", wav,
                          "-vf", "fade=t=out:st=7.3:d=0.3", "-af", "aformat=channel_layouts=stereo,afade=t=out:st=7.2:d=0.4", "-c:v", "libx264", "-crf", "14", "-preset", "medium",
                          "-pix_fmt", "yuv420p", "-c:a", "aac", "-ar", str(SR), "-b:a", "192k", "-t", str(T_END), out], stdin=subprocess.PIPE)
    for i in range(int(T_END * FPS)): p.stdin.write(frame(style, i / FPS, L, parts).tobytes())
    p.stdin.close(); assert p.wait() == 0

def build(key, pat, style, music, lesson, hook):
    src = sorted(glob.glob(os.path.expanduser(f"~/Downloads/{pat}.mp4")))[0]
    tmp = f"/tmp/claude-1000/qm/{key}"; os.makedirs(tmp, exist_ok=True)
    wm = f"{ROOT}/channel/brand-kit/watermark.png"
    main = f"{tmp}/main.mp4"
    run([FF, "-y", "-i", src, "-i", wm, "-filter_complex",
         f"[0:v]scale={W}:{H}:flags=lanczos,format=yuv420p[b];[b][1:v]overlay=W-w-40:H-h-40:format=auto,fps={FPS}[v];[0:a]aresample={SR},aformat=channel_layouts=stereo[a]",
         "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf", "14", "-preset", "slow", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", main])
    end = f"{ROOT}/renders/endings/{key}-ending.mp4"; os.makedirs(os.path.dirname(end), exist_ok=True)
    render_ending(key, style, lesson, end)
    final = f"{ROOT}/staging/tiktok/{key}_final.mp4"; os.makedirs(os.path.dirname(final), exist_ok=True)
    # concat by filter, then loudnorm the voice+ambience and lay the music bed at 20 percent under everything
    run([FF, "-y", "-i", main, "-i", end, "-stream_loop", "-1", "-i", f"{ROOT}/assets/music/{music}.mp3", "-filter_complex",
         f"[0:v][0:a][1:v][1:a]concat=n=2:v=1:a=1[v][ca];[ca]loudnorm=I=-14:TP=-1.5:LRA=11[vo];"
         f"[2:a]aresample={SR},aformat=channel_layouts=stereo,volume=0.2,afade=t=in:d=0.6[m];[vo][m]amix=inputs=2:duration=first:normalize=0,afade=t=out:st=16.4:d=1.2,alimiter=limit=0.95[a]",
         "-map", "[v]", "-map", "[a]", "-r", str(FPS), "-c:v", "libx264", "-crf", "14", "-preset", "slow", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "256k",
         "-movflags", "+faststart", "-t", "17.6", final])
    qd = f"{ROOT}/distribution/queue/{DAY}/{key}"; os.makedirs(qd, exist_ok=True)
    shutil.copy2(final, f"{qd}/video.mp4")
    open(f"{qd}/tiktok.txt", "w").write(f"{hook}\n\n{CTA}\n\n{HASH}\n")
    return final

if __name__ == "__main__":
    want = set(sys.argv[1:]) or {v[0] for v in V}
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(4) as ex:
        futs = [(v[0], ex.submit(build, *v)) for v in V if v[0] in want]
        for k, f in futs:
            try: print("[THREAD 1] job=%s action=build result=%s" % (k, f.result()))
            except Exception as e: print("[THREAD 1] job=%s action=build result=FAIL %s" % (k, str(e)[-300:]))
