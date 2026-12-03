#!/usr/bin/env python3
"""Render, pack and queue the 10 hand-written Shorts in script-lab/fixed/n10-*.json (brief: brain/PROMPTS/NEXT-10-VIDEOS.md).

usage (on the owner's PC, from an up-to-date checkout of main):
    python tools/next10.py plan            # job ids + the Flow stills plan -> channel/flow/stills/plan-next10-<day>.json
    python tools/next10.py stills          # make the planned stills in Flow, free (python -m faceless.flow_cloud, local backend)
    python tools/next10.py render          # make each video (--script, edge voice, --no-publish); resumes, skips finished ones
    python tools/next10.py pack            # posting packs (local_pack), offers, contact sheets, phone queue
    python tools/next10.py all             # the four steps in order

Never publishes (rule 18: TikTok only, through the phone lane). Slots are the first ten free slots of the day, so the 10 roll over two
posting days at five a day. Stills must exist before `render` or the engine's paid chain is used for the missing beats (capped, rule 10).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

STUDIO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(STUDIO))

from faceless import config  # noqa: E402
from faceless.config import Paths  # noqa: E402
from faceless.state import all_jobs, load_job, slugify  # noqa: E402

SCRIPTS = sorted((STUDIO / "script-lab" / "fixed").glob("n10-*.json"))
DAY = config.today_utc()
PLAN = STUDIO / "channel" / "flow" / "stills" / f"plan-next10-{DAY}.json"
REPORT = STUDIO / "gauntlet" / "reports" / f"next10-{DAY}.md"


def _run(cmd: list[str], timeout: int) -> int:
    print("$", " ".join(cmd), flush=True)
    env = {**os.environ, "PYTHONPATH": str(STUDIO) + os.pathsep + os.environ.get("PYTHONPATH", "")}
    return subprocess.run(cmd, cwd=STUDIO, timeout=timeout, env=env).returncode


def assignments() -> list[dict]:
    """(script, pillar, slot, job id) for each script. A script already made today keeps its job; new ones take the first free slots."""
    jobs = [j for j in all_jobs() if j.day == DAY]
    taken = {j.slot for j in jobs}
    out, nxt = [], 0
    for path in SCRIPTS:
        s = json.loads(path.read_text(encoding="utf-8"))
        slug = slugify(s["title"], 32)
        mine = [j for j in jobs if j.id.endswith(f"-{s['pillar']}-{slug}")]
        if mine:
            slot = mine[0].slot
        else:
            while nxt in taken:
                nxt += 1
            slot = nxt
            taken.add(slot)
        out.append({"script": str(path.relative_to(STUDIO)), "pillar": s["pillar"], "slot": slot,
                    "job": f"{DAY}-s{slot}-{s['pillar']}-{slug}", "title": s["title"]})
    return out


def plan() -> list[dict]:
    rows = assignments()
    PLAN.parent.mkdir(parents=True, exist_ok=True)
    _run([sys.executable, "tools/flow_stills_plan.py", str(PLAN)] + [f"{r['script']}:{r['pillar']}:{r['slot']}" for r in rows], 300)
    for r in rows:
        print(f"  {r['job']}")
    return rows


def stills() -> int:
    if not PLAN.exists():
        plan()
    return _run([sys.executable, "-m", "faceless.flow_cloud", "plan", str(PLAN)], 4 * 3600)


def render() -> None:
    for r in assignments():
        try:
            job = load_job(r["job"])
            if job.status in ("packaged", "published"):
                print(f"  done already: {r['job']} ({job.status})")
                continue
        except Exception:  # noqa: BLE001 - no job yet: make it
            pass
        _run([sys.executable, "-m", "faceless", "make", "--pillar", r["pillar"], "--script", r["script"], "--slot", str(r["slot"]),
              "--voice", "edge", "--no-publish"], 3 * 3600)


def sheet(job) -> None:
    """Contact sheet of this job's stills (look for faces, garbled lettering, anything that contradicts the narration)."""
    from PIL import Image
    imgs = json.loads((job.dir / "images.json").read_text(encoding="utf-8")) if (job.dir / "images.json").exists() else []
    files = [r["path"] for r in imgs if r.get("path") and Path(r["path"]).exists()]
    if not files:
        return
    out = Image.new("RGB", (160 * 8, 285 * ((len(files) + 7) // 8)), "black")
    for i, f in enumerate(files):
        out.paste(Image.open(f).convert("RGB").resize((160, 285)), (160 * (i % 8), 285 * (i // 8)))
    dest = Paths.reports / f"{job.id}-stills.jpg"
    out.save(dest, "JPEG", quality=85)
    print("  stills sheet:", dest.relative_to(STUDIO))


def covers_sheet(jobs: list) -> None:
    """The grid test: every cover at 120 px wide in one row set. Look at it before posting."""
    from PIL import Image
    files = [Path(j.artifacts["cover"]) for j in jobs if j.artifacts.get("cover") and Path(j.artifacts["cover"]).exists()]
    if not files:
        return
    cw, ch = 120, 213
    out = Image.new("RGB", (5 * (cw + 10) + 10, ((len(files) + 4) // 5) * (ch + 10) + 10), "white")
    for k, f in enumerate(files):
        out.paste(Image.open(f).convert("RGB").resize((cw, ch)), (10 + (k % 5) * (cw + 10), 10 + (k // 5) * (ch + 10)))
    dest = Paths.reports / f"next10-{DAY}-covers.jpg"
    out.save(dest, "JPEG", quality=90)
    print("  covers grid:", dest.relative_to(STUDIO))


def pack() -> None:
    from faceless.fsutil import write_atomic
    from faceless.providers.publish import local_pack
    lines = [f"# Next 10, {DAY}", "", "| Job | Status | Score | Pack |", "|---|---|---|---|"]
    made = []
    for r in assignments():
        try:
            job = load_job(r["job"])
        except Exception:  # noqa: BLE001
            lines.append(f"| {r['job']} | not made | | |")
            continue
        score = (getattr(job, "scores", None) or {}).get("gauntlet", "")
        folder = ""
        if job.status in ("packaged", "published") and job.artifacts.get("video"):
            meta = json.loads((job.dir / "meta.json").read_text(encoding="utf-8")) if (job.dir / "meta.json").exists() else {}
            res = local_pack(job, meta)
            job.artifacts.setdefault("publish", {})["local"] = res
            job.save()
            folder = res["folder"]
            sheet(job)
            made.append(job)
        lines.append(f"| {job.id} | {job.status} | {score} | {folder} |")
    covers_sheet(made)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    write_atomic(REPORT, "\n".join(lines) + "\n")
    print(REPORT.read_text())
    _run([sys.executable, "-m", "faceless", "offer", "--batch", "today"], 900)
    _run([sys.executable, "-m", "faceless", "phone", "queue", "--day", DAY, "--stage", "--no-fiverr"], 900)
    _run([sys.executable, "-m", "faceless", "phone", "status"], 300)


def main(argv: list[str]) -> int:
    step = argv[0] if argv else "help"
    if step == "plan":
        plan()
    elif step == "stills":
        return stills()
    elif step == "render":
        render()
    elif step == "pack":
        pack()
    elif step == "all":
        plan()
        stills()
        render()
        pack()
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
