"""Voice the 2026-12-22 batch with the house voice into production/voice/d22-2026-12-22/ (mp3 + voice.json, committed).
Run: PYTHONPATH=. python production/d22_voice.py [NN ...]. `--place PLAN_JOB_DIR NN` is not needed: see HANDOFF-D22-2026-12-22.md."""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from faceless.pipeline import voice as voice_stage
from faceless.pipeline.script import normalize

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "production/voice/d22-2026-12-22"


class Job:
    def __init__(self, n, folder):
        self.id, self.dir = f"d22-{n}", folder

    def add_cost(self, *a, **k):
        pass


def main(wanted):
    OUT.mkdir(parents=True, exist_ok=True)
    for n in wanted or [f"{i:02d}" for i in range(1, 11)]:
        script = normalize(json.loads((ROOT / f"script-lab/fixed/d22-{n}.json").read_text(encoding="utf-8")))
        with tempfile.TemporaryDirectory() as tmp:
            job = Job(n, Path(tmp))
            data = voice_stage.run(job, script)
            subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(job.dir / "voice.wav"), "-b:a", "160k", str(OUT / f"{n}.mp3")], check=True, timeout=300)
            shutil.copy(job.dir / "voice.json", OUT / f"{n}.voice.json")
        print(n, data["provider"], data["duration"], data["timing"])


if __name__ == "__main__":
    main(sys.argv[1:])
