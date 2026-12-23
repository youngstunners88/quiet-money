#!/usr/bin/env python3
"""Post one carousel (production/carousel/<id>/slides/*.jpg + caption.txt) to TikTok photo mode from the owner's phone.

usage: .venv/bin/python tools/tt-carousel-post.py ID [--stage-only]   fills the post and HOLDS before Post
       add --repost for a second run chosen by tools/tt_repost.py (skill faceless-tiktok-repost); --from DIR when the slides live elsewhere
       .venv/bin/python tools/tt-carousel-post.py ID --confirm        after looking at <ID>_pre.png: taps Post
(repo root, phone on adb; removes .tmp/POSTING itself, delete it by hand after a STOP)

Steps (each one checked on screen, STOP on anything unexpected):
  1. push the slides to /sdcard/Download/QuietMoney/ in reverse order so slide 01 is the newest (top-left) tile
  2. TikTok: Profile shows @quiet.money28 (rule: check the active account first)
  3. Create (+) > gallery > Photos tab > Select multiple > tap tiles 1..N in order > Next
  4. photo editor: keep the sound TikTok auto-applies (owner's rule: never search or pick music)
  5. Next > title + description > More: AI-generated content ON (checked by pixel); NO content disclosure on
     carousels (it forces the Music Usage Confirmation, never accepted) > Post
  6. record in production/carousel/<id>/posted.json (the account check and the post check screenshots go to QM_SCRATCH)
Coordinates were measured on the owner's phone (1080x2400) on 2026-12-06; if TikTok moves a button, the text lookups
(uiautomator) fail first and the script stops instead of tapping blind.
"""
import fcntl, html, json, os, re, subprocess, sys, time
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


def type_text(t):
    """adb input text in short chunks; apostrophes via keyevent 75, new lines via Enter. Never escape ? ( ) &."""
    for li, line in enumerate(t.split("\n")):
        if li: adb("input keyevent 66"); time.sleep(0.25)
        for pi, part in enumerate(line.split("'")):
            if pi: adb("input keyevent 75"); time.sleep(0.2)
            for i in range(0, len(part), 8):
                c = part[i:i + 8].replace(" ", "%s")
                if c: adb("input text '" + c + "'"); time.sleep(0.35)


TILES = [(305, 413), (667, 413), (1028, 413), (305, 1052), (667, 1052), (1028, 1052), (305, 1690), (667, 1690)]


def post(cid, od, n):
    from PIL import Image
    lines = (od / "caption.txt").read_text(encoding="utf-8").strip().split("\n")
    title, desc = lines[0], "\n".join(lines[2:])
    adb(f"am force-stop {PKG}"); adb(f"monkey -p {PKG} 1"); time.sleep(10)
    tap(972, 2272, 5)
    if ACCOUNT not in "".join(t for t, x, y in nodes()):
        shot("account"); raise SystemExit(f"STOP: profile is not @{ACCOUNT}")
    tap(540, 2272, 6); tap(113, 2250, 6)
    banner = find(lambda s: s.startswith("Recap your"), tries=1)     # a promo strip pushes the grid down and sits where Select was
    if not banner: tap(860, 300, 3)
    for x, y in TILES[:n]: tap(x, y + (137 if banner else 0), 1.2)
    if not find(lambda s: s == f"Next ({n})", tries=2):
        sel = find(lambda s: s == "Select", tries=1)                 # a tap can open the slide's preview: its Select ring adds it
        if sel: tap(1008, 170, 2)
        need(f"Next ({n})", lambda s: s == f"Next ({n})", tries=2)
    shot(f"{cid}_sel"); tap(797, 2250, 8); shot(f"{cid}_editor"); tap(795, 2253, 7)
    tap(226, 598, 1.5); type_text(title); time.sleep(1); tap(500, 750, 1.5); type_text(desc); time.sleep(1.5)
    adb("input keyevent 4"); time.sleep(2)
    mx, my = need('More', lambda s: s in ('More options', 'More')); tap(mx, my, 3)
    def ai_on():
        r, g, b = Image.open(shot(f"{cid}_more")).convert("RGB").getpixel((880, 2016)); return r < 90 and g > 180 and b > 200
    if not ai_on():                                  # the switch can already be on from the last post: tap only when off
        tap(922, 2016, 2)
    if not ai_on(): raise SystemExit("STOP: AI-generated label is not on")
    tap(1000, 746, 2)
    fb = find(lambda s: s == "Facebook", tries=1)
    if fb: tap(1012, fb[1], 1.5)   # TikTok remembers 'Share to Facebook' and would open a Facebook composer
    shot(f"{cid}_pre")
    if find(lambda s: "Music Usage" in s, tries=1): raise SystemExit("STOP: Music Usage Confirmation on the page")
    print("HELD before Post; look at", SCR / f"{cid}_pre.png", "then run with --confirm", flush=True)


def confirm(cid, od, n):
    if find(lambda s: "Music Usage" in s, tries=1): raise SystemExit("STOP: Music Usage Confirmation on the page")
    if not find(lambda s: s == "Drafts", tries=2): raise SystemExit("STOP: not on the post page any more")
    tap(798, 2245, 40); shot(f"{cid}_after")
    if find(lambda s: s == "Drafts", tries=1): raise SystemExit("STOP: still on the post page")
    rec = {"id": cid, "posted": time.strftime("%Y-%m-%dT%H:%M"), "account": ACCOUNT, "ai_label": True,
           "disclosure": "none (owner sound rule)", "sound": "TikTok auto"}
    (od / ("reposted.json" if "--repost" in sys.argv else "posted.json")).write_text(json.dumps(rec) + "\n", encoding="utf-8")
    print("POSTED", cid, n, "slides; check", SCR / f"{cid}_after.png")


def main():
    cid = sys.argv[1]
    od = ROOT / "production" / "carousel" / cid
    if "--from" in sys.argv: od = Path(sys.argv[sys.argv.index("--from") + 1]).resolve()
    again = "--repost" in sys.argv
    slides = sorted((od / "slides").glob("*.jpg"))
    cap = (od / "caption.txt").read_text(encoding="utf-8").strip()
    if not 5 <= len(slides) <= 8: raise SystemExit(f"{cid}: {len(slides)} slides")
    if (od / ("reposted.json" if again else "posted.json")).exists(): raise SystemExit(f"{cid}: already posted, never repost")
    tmp = ROOT / ".tmp"; tmp.mkdir(exist_ok=True)
    flag = tmp / "POSTING"                          # tools/flow_phone_lane.py waits while this exists
    if "--confirm" in sys.argv:
        confirm(cid, od, len(slides)); flag.unlink(missing_ok=True); return
    flag.write_text(cid)
    with open(tmp / "phone.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)            # let the Flow lane finish its batch first
    stage(cid, slides)
    if "--stage-only" in sys.argv: flag.unlink(); return
    post(cid, od, len(slides))


if __name__ == "__main__":
    main()
