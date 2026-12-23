"""d22: clips (motion.py / drawn.py) -> the normal render, gauntlet and pack. Never uploads.  usage: PYTHONPATH=. .venv/bin/python production/d22/finish.py SLOT"""
import json, sys
from pathlib import Path
import dataclasses
from faceless import config, orchestrator
from faceless.fsutil import write_atomic
from faceless.pipeline import captions, render
from faceless.state import load_job

R = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(R / "production/d22"))
DRAWN = {2, 4, 7, 9, 14}
KIND = {4: "licensed photo crop or drawn card"}
slot = int(sys.argv[1])
v = next(x for x in json.loads((R / "production/d22-plan.json").read_text())["videos"] if x["slot"] == slot)
job = load_job(v["job"]); vo = json.loads((job.dir / "voice.json").read_text())
src = json.loads((R / f"production/voice/d22-2026-12-22/{slot:02d}.voice.json").read_text())
assert [w["start"] for w in vo["words"]] == [w["start"] for w in src["words"]], "voice.json is not the recorded take"
rows = []
for n in range(1, len(vo["beats"]) + 1):
    clip = job.dir / "clips" / f"beat{n:02d}.mp4"; still = R / "production/cache/flow" / v["job"][:10] / v["job"] / f"beat{n:02d}.{'png' if slot in DRAWN else 'jpg'}"
    if not clip.is_file() or not still.is_file(): raise SystemExit(f"slot {slot}: beat {n} has no {'clip' if still.is_file() else 'still'}")
    rows.append({"beat": n - 1, "provider": "drawn" if slot in DRAWN else "flow", "path": str(still), "clip": str(clip), "prompt": KIND.get(slot, "drawn in code") if slot in DRAWN else v["beats"][n - 1].get("prompt", "")})
write_atomic(job.dir / "images.json", json.dumps(rows, indent=1))
if slot in DRAWN:                                        # these films draw their own numbers on the word: no second copy on top
    build = captions.build
    captions.build = lambda script, voice, out, skip_callouts=frozenset(): build(script, voice, out, skip_callouts=set(range(99)))
ev = R / f"production/d22/sfx{slot:02d}.json"
if ev.is_file(): write_atomic(job.dir / "sfx_events.json", ev.read_text())
render.GRADES["clean"] = "null"                             # every clip here is already graded: a second dark grade muddied the drawn colours
_pillar = config.pillar
config.pillar = lambda name: dataclasses.replace(_pillar(name), grade="clean")
job.advance("visualized")
rep = orchestrator.resume(job, do_publish=False)
print(slot, job.status, rep["score"], rep["hard_failures"], flush=True)
