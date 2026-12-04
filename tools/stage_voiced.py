#!/usr/bin/env python3
"""Split a Short in two halves: the cloud writes and voices it, the desktop strings it together once its Flow stills exist.

usage:
  python tools/stage_voiced.py new    PLAN.json FIRST_SLOT PILLAR,PILLAR,...   # fresh topics from the backlog: script + voiceover + Flow prompts, no pictures
  python tools/stage_voiced.py voice  PLAN.json [SLOT ...]   # script gates + voiceover per video, job left at 'voiced' (no pictures, nothing paid for images)
  (on a fresh checkout run `voice` again first: audio is not in git; it re-records only the videos whose voice.wav is missing, free via Edge)
  python tools/stage_voiced.py finish PLAN.json [SLOT ...]   # on the desktop, after the stills land in production/cache/flow/<day>/<job>/:
                                                             # visuals (Flow stills first) -> render -> gauntlet -> pack (never uploads)

PLAN.json is a tools/flow_stills_plan.py plan. Job ids carry the plan's UTC day, so `finish` refuses a video whose
stills are not all on disk rather than letting the image chain pay for the missing ones (add --allow-missing to accept that).
"""
import json
import sys
from pathlib import Path

from faceless import events, gauntlet, orchestrator
from faceless.pipeline import ideate
from faceless.config import Paths
from faceless.fsutil import write_atomic
from faceless.pipeline import visuals
from faceless.pipeline import voice as voice_stage
from faceless.state import load_job, new_job


def _videos(plan: dict, slots: list[str]) -> list[dict]:
    return [v for v in plan["videos"] if not slots or str(v["slot"]) in slots]


def voice(v: dict) -> str:
    try:
        job = load_job(v["job"])
        if job.reached("voiced") and (job.dir / "voice.json").is_file() and (job.dir / "voice.wav").is_file():
            return f"{v['job']}: already voiced"
    except (OSError, ValueError, TypeError):
        src = json.loads(Path(v["script"]).read_text(encoding="utf-8"))
        src.setdefault("source", "human")
        job = new_job(v["pillar"], src.get("title", v["title"]), slot=int(v["slot"]))
        if job.id != v["job"]:
            raise SystemExit(f"job id {job.id} does not match the plan's {v['job']}: re-run the plan on this UTC day")
        write_atomic(Paths.final / f"{job.id}.json", json.dumps(src, indent=2, ensure_ascii=False))
    history = [h for h in ideate.history_texts() if h != job.topic]
    scr, _gates, _judged = orchestrator.script_loop(job, history, judge=True)
    job.advance("scripted")
    vo = voice_stage.run(job, scr)
    ok = gauntlet.check_voice(vo)[0]
    job.advance("voiced", seconds=vo["duration"], provider=vo["provider"])
    return f"{job.id}: voiced {vo['duration']:.1f}s via {vo['provider']}" + ("" if ok.passed else f"  (voice gate: {ok.detail})")


def plan_entry(job, script_path: Path) -> dict:
    """One video of a flow_stills_plan.py plan, keyed by the job's real id (an engine-written title can differ from its topic)."""
    from faceless import config
    from faceless.pipeline import cards
    from faceless.pipeline.visuals import build_prompt
    script = json.loads(script_path.read_text(encoding="utf-8"))
    planned = cards.pick(script, None, job.pillar, cards.style_for(job.id, job.pillar))
    folder = Paths.cache / "flow" / job.id[:10] / job.id
    beats = [{"beat": i + 1, "file": str(folder / f"beat{i + 1:02d}.jpg"),
              "prompt": build_prompt(b["visual"] or b["say"], config.pillar(job.pillar).style, script.get("look", ""))}
             for i, b in enumerate(script["beats"]) if i not in planned]
    return {"script": str(script_path.relative_to(Paths.root)), "pillar": job.pillar, "slot": job.slot, "job": job.id,
            "title": script.get("title"), "beats": beats}


def new(out: Path, pillars: list[str], first_slot: int) -> int:
    """Fresh videos from the backlog: topic -> gated script -> voiceover, one plan entry each (the plan is rewritten after every video)."""
    from datetime import datetime, timezone
    plan = json.loads(out.read_text(encoding="utf-8")) if out.is_file() else {"day": datetime.now(timezone.utc).strftime("%Y-%m-%d"), "videos": []}
    done = {v["slot"] for v in plan["videos"]}
    reserved = [v["title"] for v in plan["videos"]]
    rc = 0
    for n, pillar in enumerate(pillars):
        slot = first_slot + n
        if slot in done:
            continue
        try:
            item = ideate.next_topic(pillar, reserved)
            job = orchestrator.start_job(pillar, item, slot)
            reserved.append(item["topic"])
            msg = voice({"job": job.id})
            plan["videos"].append(plan_entry(load_job(job.id), Paths.final / f"{job.id}.json"))
            write_atomic(out, json.dumps(plan, indent=1))
            print(f"{msg} | {plan['videos'][-1]['title']} | {len(plan['videos'][-1]['beats'])} stills", flush=True)
        except Exception as e:  # noqa: BLE001
            rc = 1
            print(f"slot {slot} {pillar}: FAILED {type(e).__name__}: {str(e)[:300]}", flush=True)
    return rc


def finish(v: dict, allow_missing: bool) -> str:
    job = load_job(v["job"])
    missing = [b["beat"] for b in v["beats"] if not (Paths.root / "production" / "cache" / "flow" / v["job"][:10] / v["job"] / f"beat{b['beat']:02d}.jpg").is_file()]
    if missing and not allow_missing:
        return f"{job.id}: waiting on Flow stills for beats {missing}"
    scr = json.loads((Paths.final / f"{job.id}.json").read_text(encoding="utf-8"))
    imgs = visuals.run(job, scr)
    job.advance("visualized")
    events.emit("STAGED_FINISH", job=job.id)
    orchestrator.resume(job, do_publish=False)
    return f"{job.id}: {job.status} score {job.scores.get('gauntlet')}"


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[0] not in ("voice", "finish", "new"):
        print(__doc__)
        return 1
    if argv[0] == "new":
        return new(Path(argv[1]), argv[3].split(","), int(argv[2]))
    plan = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    slots = [a for a in argv[2:] if not a.startswith("--")]
    rc = 0
    for v in _videos(plan, slots):
        try:
            print(voice(v) if argv[0] == "voice" else finish(v, "--allow-missing" in argv), flush=True)
        except Exception as e:  # noqa: BLE001 - one video's failure never stops the rest
            rc = 1
            print(f"{v['job']}: FAILED {type(e).__name__}: {str(e)[:300]}", flush=True)
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
