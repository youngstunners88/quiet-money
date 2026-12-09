#!/usr/bin/env python3
"""Phone half of the dual Flow lane: Flow app stills with FULL prompts, pulled from the shared queue (flow_queue.py).

usage: python3 tools/flow_phone_lane.py PLAN.json      (Flow app open on a project grid: Image, 9:16, x1, 0 credits)

Holds .tmp/phone.lock only while it works on one batch, so the TikTok poster can take the phone between batches
(`flock .tmp/phone.lock python tools/tt-carousel-post.py ID`). Create .tmp/PHONE_PAUSE to stop after the batch.
Stops on anything unexpected; never taps Upgrade. Coordinates measured on the owner's 1080x2400 phone, 2026-12-09.
"""
import fcntl, html, re, subprocess, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import flow_queue as q

ROOT = Path(__file__).resolve().parent.parent
TMP = ROOT / ".tmp"; TMP.mkdir(exist_ok=True)
PKG = "com.google.android.apps.labs.whisk"
TILES = [(270, 790), (810, 790), (270, 1743), (810, 1743)]
BATCH = 3


def adb(c): return subprocess.run(["adb", "shell", c], capture_output=True, text=True, timeout=90).stdout
def ui(): return subprocess.run("adb exec-out uiautomator dump /dev/tty", shell=True, capture_output=True, text=True, timeout=90).stdout
def tap(x, y, w=2.0): adb(f"input tap {x} {y}"); time.sleep(w)
def log(s): print(time.strftime("%H:%M:%S"), s, flush=True)


def to_grid():
    """Flow in front on a project grid (the Create button is there). Dismisses the low-credits banner."""
    adb("input keyevent KEYCODE_WAKEUP")
    if PKG not in adb("dumpsys window | grep mCurrentFocus"):
        adb(f"monkey -p {PKG} -c android.intent.category.LAUNCHER 1"); time.sleep(8)
    x = ui()
    if "running low" in x: tap(872, 2000); x = ui()
    if PKG not in adb("dumpsys window | grep mCurrentFocus") or "Create" not in x:
        raise SystemExit("STOP: Flow is not on a project grid")


def norm(t): return re.sub(r"[^a-z0-9]", "", t.lower())


def field():
    m = re.search(r'<node[^>]*?text="([^"]*)"[^>]*?class="android.widget.EditText"', ui())
    return html.unescape(m.group(1)) if m else None


def clear_field():
    """A draft survives closing the sheet, and Ctrl+A does nothing here: delete both ways from the cursor."""
    old = field()
    if not old or old.startswith("What do you"): return
    n = len(old) + 5
    subprocess.run(["adb", "shell", f'input keyevent 123; input keyevent $(printf "67 %.0s" $(seq {n})); input keyevent $(printf "112 %.0s" $(seq {n}))'],
                   capture_output=True, timeout=300)
    time.sleep(1)


def submit(prompt):
    tap(540, 2220, 2.5)
    for attempt in (1, 2, 3):
        clear_field()
        if field() is None: tap(540, 2220, 2.5)                   # the sheet closed itself
        for i in range(0, len(prompt), 30):
            adb("input text '" + prompt[i:i + 30].replace(" ", "%s") + "'"); time.sleep(0.3 * attempt)
        time.sleep(1.2)
        # compare the whole text, ignoring spacing and case that the keyboard may change
        got = field()
        if got and norm(got) == norm(prompt): break
        log(f"prompt arrived damaged (attempt {attempt}): {len(got or '')} of {len(prompt)} characters")
    else:
        clear_field()
        raise SystemExit("STOP: the prompt did not arrive whole in the Flow field")
    tap(950, 1412, 3)


def wait_idle(maxs=200):
    t0 = time.time(); time.sleep(8)
    while time.time() - t0 < maxs:
        x = ui()
        if "Generating" not in x: return x
        time.sleep(5)
    return None


def download(tile, outfile):
    before = set(adb("ls /sdcard/Download").split())
    tap(*tile, 2.5); tap(945, 213, 1.5); tap(646, 942, 1.8); tap(705, 1542, 1)
    new = set()
    for _ in range(15):
        time.sleep(1.5); new = {f for f in set(adb("ls /sdcard/Download").split()) - before if f.lower().endswith(".jpg")}
        if new: break
    adb("input keyevent 4"); time.sleep(1.8)
    if not new: return False
    raw = TMP / "phone_raw.jpg"
    subprocess.run(["adb", "pull", f"/sdcard/Download/{sorted(new)[-1]}", str(raw)], capture_output=True, check=True, timeout=90)
    Path(outfile).parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["magick", str(raw), "-filter", "Lanczos", "-resize", "1080x1920!", "-unsharp", "0x1", outfile], check=True, timeout=90)
    return True


def run_batch(plan, rows):
    to_grid()
    for r in rows: submit(r["prompt"])
    x = wait_idle()
    bad = x is None or any(s in x for s in ("Failed", "failed", "Something went wrong", "couldn", "policy"))
    if bad and len(rows) > 1:
        # a failed tile shifts the tile order, so nothing from this batch is trusted
        log(f"batch not clean, releasing {[r['key'] for r in rows]} to retry one at a time")
        q.release(plan, {r["key"] for r in rows}); return 1
    if bad:
        log(f"FAILED {rows[0]['key']}"); q.release(plan, {rows[0]["key"]}); return 1
    for j, r in enumerate(rows):
        ok = download(TILES[len(rows) - 1 - j], r["file"])
        log(("SAVED " if ok else "NOFILE ") + r["key"])
        q.claim_path(r["file"]).unlink(missing_ok=True)
    return BATCH


def main():
    plan = sys.argv[1]
    size, fails = BATCH, 0
    lock = open(TMP / "phone.lock", "w")
    while not (TMP / "PHONE_PAUSE").exists():
        if (TMP / "POSTING").exists(): time.sleep(10); continue      # the TikTok poster has the phone
        rows = q.claim(plan, "phone", size)
        if not rows: log("queue empty"); return
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            size = run_batch(plan, rows)
        except BaseException:
            q.release(plan, {r["key"] for r in rows}); raise
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)
        fails = fails + 1 if size == 1 else 0
        if fails >= 4: raise SystemExit("STOP: four unclean batches in a row, look at the phone")
        time.sleep(3)
    log("paused")


if __name__ == "__main__":
    main()
