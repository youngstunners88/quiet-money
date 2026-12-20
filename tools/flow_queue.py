#!/usr/bin/env python3
"""Shared still queue for the two Flow lanes (phone app + desktop browser pane), so they never make the same beat twice.

A beat is done when its output file exists. A lane takes a beat by creating <file>.claim (atomic); claims older than
CLAIM_TTL seconds are treated as abandoned.

usage: flow_queue.py PLAN.json claim LANE N     print up to N claimed beats as JSON lines {"key","prompt","file"}
       flow_queue.py PLAN.json release KEY...   drop claims (the still failed, let any lane retry it)
       flow_queue.py PLAN.json status           done / claimed / open counts per carousel
"""
import json, os, re, sys, time
from pathlib import Path

CLAIM_TTL = 900


def beats(plan):
    for v in json.loads(Path(plan).read_text(encoding="utf-8"))["videos"]:
        for b in v["beats"]:
            yield {"key": f"s{v['slot']}b{b['beat']:02d}", "job": v["job"], "file": b["file"], "prompt": typeable(b["prompt"])}


def typeable(p):
    """Full prompt, never truncated; only characters that survive `adb input text` inside single quotes."""
    return re.sub(r"\s+", " ", re.sub(r"[^A-Za-z0-9 .,:-]", " ", p)).strip()


def claim_path(f): return Path(f + ".claim")


def claimed(f):
    c = claim_path(f)
    return c.exists() and time.time() - c.stat().st_mtime < CLAIM_TTL


def claim(plan, lane, n):
    out = []
    for b in beats(plan):
        if len(out) >= n: break
        f = b["file"]
        if Path(f).exists() or claimed(f): continue
        claim_path(f).parent.mkdir(parents=True, exist_ok=True)
        claim_path(f).unlink(missing_ok=True)
        try:
            fd = os.open(claim_path(f), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            continue
        os.write(fd, lane.encode()); os.close(fd)
        out.append(b)
    return out


def release(plan, keys):
    for b in beats(plan):
        if b["key"] in keys: claim_path(b["file"]).unlink(missing_ok=True)


def status(plan):
    per = {}
    for b in beats(plan):
        d = per.setdefault(b["job"], [0, 0, 0])
        d[0 if Path(b["file"]).exists() else 1 if claimed(b["file"]) else 2] += 1
    for job, (done, busy, left) in per.items():
        print(f"{job}: done {done}, claimed {busy}, open {left}")
    print("TOTAL done", sum(d[0] for d in per.values()), "of", sum(sum(d) for d in per.values()))


def main():
    plan, cmd = sys.argv[1], sys.argv[2]
    if cmd == "claim":
        for b in claim(plan, sys.argv[3], int(sys.argv[4])): print(json.dumps(b))
    elif cmd == "release": release(plan, set(sys.argv[3:]))
    elif cmd == "status": status(plan)
    else: raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
