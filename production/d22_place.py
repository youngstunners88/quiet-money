"""Create today's jobs for the 2026-12-22 batch with the already-recorded voice, and write the render plan.

Run on the render day, in the checkout that will render:  PYTHONPATH=. python production/d22_place.py [NN ...]
Then: PYTHONPATH=. python tools/stage_voiced.py finish production/d22-plan.json [SLOT ...]
Do NOT run `stage_voiced.py voice` on this plan: the voice is already placed.
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

from faceless import config
from faceless.config import Paths
from faceless.fsutil import write_atomic
from faceless.pipeline.visuals import build_prompt
from faceless.state import new_job

ROOT = Path(__file__).resolve().parents[1]
VOICE = ROOT / "production/voice/d22-2026-12-22"


def main(wanted):
    batch = json.loads((ROOT / "production/d22-batch.json").read_text(encoding="utf-8"))
    out = ROOT / "production/d22-plan.json"
    plan = {"day": None, "videos": []}
    for v in batch["videos"]:
        n = v["file_stem"]
        if wanted and n not in wanted:
            continue
        mp3, timing = VOICE / f"{n}.mp3", VOICE / f"{n}.voice.json"
        if not (mp3.is_file() and timing.is_file()):
            print(f"{n}: no recorded voice; run production/d22_voice.py {n} first")
            continue
        script = json.loads((ROOT / v["script"]).read_text(encoding="utf-8"))
        job = new_job(v["pillar"], script["title"], slot=v["slot"])
        write_atomic(Paths.final / f"{job.id}.json", json.dumps(script, indent=2, ensure_ascii=False))
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(mp3), "-ar", "48000", "-ac", "1", str(job.dir / "voice.wav")], check=True, timeout=300)
        shutil.copy(timing, job.dir / "voice.json")
        data = json.loads(timing.read_text(encoding="utf-8"))
        job.advance("scripted")
        job.advance("voiced", seconds=data["duration"], provider=data["provider"])
        folder = Paths.cache / "flow" / job.id[:10] / job.id
        beats = []
        if not v["lane"].startswith("code") and script.get("look") != "explainer":
            for i, b in enumerate(script["beats"], 1):
                beats.append({"beat": i, "file": str(folder / f"beat{i:02d}.jpg"),
                              "prompt": build_prompt(b["visual"], config.pillar(v["pillar"]).style, script.get("look", ""))})
        plan["day"] = job.id[:10]
        plan["videos"].append({"script": v["script"], "pillar": v["pillar"], "slot": v["slot"], "job": job.id, "title": script["title"], "lane": v["lane"], "beats": beats})
        print(f"{n}: {job.id} ({data['duration']}s, {len(beats)} stills)")
    write_atomic(out, json.dumps(plan, indent=1))


if __name__ == "__main__":
    main(sys.argv[1:])
