#!/usr/bin/env python3
"""Post one carousel (production/carousel/<id>/slides/*.jpg + caption.txt) to TikTok photo mode from the owner's phone.

usage: python3 tools/tt-carousel-post.py ID [--stage-only] [--dry]   (repo root, phone on adb)

Steps (each one checked on screen, STOP on anything unexpected):
  1. push the slides to /sdcard/Download/QuietMoney/ in reverse order so slide 01 is the newest (top-left) tile
  2. TikTok: Profile shows @quiet.money28 (rule: check the active account first)
  3. Create (+) > gallery > Photos tab > Select multiple > tap tiles 1..N in order > Next
  4. photo editor: keep TikTok's recommended sound (first chip of the sound bar), no music is baked in
  5. Next > caption > More options > Content disclosure: Your brand + AI-generated content on > Post
  6. record in production/carousel/<id>/posted.json
Coordinates were measured on the owner's phone (1080x2400) on 2026-12-06; if TikTok moves a button, the text lookups
(uiautomator) fail first and the script stops instead of tapping blind.
"""
import html, json, os, re, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PKG = "com.ss.android.ugc.trill"
SCR = Path(os.environ.get("QM_SCRATCH", "/tmp/qm-carousel")); SCR.mkdir(parents=True, exist_ok=True)
ACCOUNT = "quiet.money28"


def adb(c, t=90): return subprocess.run(["adb", "shell", c], capture_output=True, text=True, timeout=t).stdout


def tap(x, y, w=2.5): adb(f"input tap {x} {y}"); time.sleep(w)


def shot(name):
    p = SCR / f"{name}.png"
    p.write_bytes(subprocess.run("adb exec-out screencap -p", shell=True, capture_output=True, timeout=60).stdout)
    return p


def nodes():
    x = subprocess.run("adb exec-out uiautomator dump /dev/tty", shell=True, capture_output=True, text=True, timeout=90).stdout
    out = []
    for m in re.finditer(r'<node[^>]*?text="([^"]*)"[^>]*?content-desc="([^"]*)"[^>]*?bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', x):
        a, b, c, d = map(int, m.groups()[2:])
        out.append((html.unescape(m.group(1) or m.group(2)), (a + c) // 2, (b + d) // 2))
    return out


def find(pred, tries=8, wait=3):
    for _ in range(tries):
        for t, x, y in nodes():
            if pred(t): return x, y
        time.sleep(wait)
    return None


def need(label, pred, tries=8):
    p = find(pred, tries)
    if not p:
        shot("stop"); raise SystemExit(f"STOP: {label!r} not on screen (see {SCR}/stop.png)")
    return p


def stage(cid, slides):
    adb("mkdir -p /sdcard/Download/QuietMoney")
    stamp = int(time.time())
    for f in reversed(slides):                      # last pushed = newest = top-left tile, so push 01 last
        dst = f"/sdcard/Download/QuietMoney/car_{cid}_{stamp}_{f.stem}.jpg"
        subprocess.run(["adb", "push", str(f), dst], capture_output=True, check=True, timeout=120)
        adb(f"touch {dst}")
        adb(f"am broadcast -a android.intent.action.MEDIA_SCANNER_SCAN_FILE -d file://{dst}")
        time.sleep(1.2)
    print("staged", len(slides), "slides")


def main():
    cid = sys.argv[1]
    od = ROOT / "production" / "carousel" / cid
    slides = sorted((od / "slides").glob("*.jpg"))
    cap = (od / "caption.txt").read_text(encoding="utf-8").strip()
    if not 5 <= len(slides) <= 8: raise SystemExit(f"{cid}: {len(slides)} slides")
    if (od / "posted.json").exists(): raise SystemExit(f"{cid}: already posted, never repost")
    stage(cid, slides)
    if "--stage-only" in sys.argv: return
    raise SystemExit("UI steps are driven interactively for now; see .claude/skills/qm-carousel/SKILL.md")


if __name__ == "__main__":
    main()
