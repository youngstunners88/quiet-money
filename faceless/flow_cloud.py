"""Google Flow stills from the cloud: a TinyFish browser session that holds the owner's Google sign-in, driven by a fixed Playwright script
(tools/flow_cdp.js) over CDP, so a cloud session makes the day's stills without the owner's PC or phone.

    python -m faceless.flow_cloud status
    python -m faceless.flow_cloud plan PLAN.json [--keys s1b01,s1b02] [--limit 10]    # PLAN.json from tools/flow_stills_plan.py
    python -m faceless.flow_cloud stills NAME ROWS.json                             # one-off stills -> production/cache/flow-adhoc/NAME/

How it works: POST /v1/profiles/<profile>/setup-session opens a cloud browser with the profile's saved cookies and returns a CDP address;
tools/flow_cdp.js opens Flow, checks the panel says "Generating will use 0 credits" and the chip says 9:16 x1, then types one prompt at a time and
downloads each original (768x1376) through the signed-in browser. The session is never saved (so the owner's sign-in is never overwritten) and is
always cancelled at the end. Each still takes about 30 s. Flow costs nothing; the browser minutes are the cost ($0.002 a minute), ledgered and
capped by `[flow_cloud] daily_usd`, and state/PAUSE stops it. Measured 2026-12-03: the TinyFish *agent* did the same job in 46 steps for about
$0.75 a still and returned a link that needs a login, which is why this lane drives the page with a script instead.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

from faceless import config, ledger, safety
from faceless.config import STUDIO
from faceless.fsutil import write_atomic
from faceless.providers import ProviderError, http

API = "https://agent.tinyfish.ai/v1/profiles/{profile}/setup-session"
DRIVER = STUDIO / "tools" / "flow_cdp.js"
JOBS = STUDIO / "state" / "flow-jobs"
ADHOC = STUDIO / "production" / "cache" / "flow-adhoc"
PROVIDER = "tinyfish-flow"
FATAL = ("signed-out", "not-free", "settings not")


def cfg() -> dict:
    c = {"profile_id": "", "daily_usd": 0.2, "usd_per_minute": 0.002, "batch": 10, "session_seconds": 900}
    c.update(config.load().get("flow_cloud", {}))
    return c


def _key() -> str | None:
    return config.env("TINYFISH_API_kEY2", "TINYFISH_API_kEY", "TINYFISH_API_KEY")


def status() -> dict:
    c = cfg()
    spent = ledger.used_usd(PROVIDER)
    per_still = c["usd_per_minute"] * 0.75                               # about 45 s of browser per still, setup included
    return {"tinyfish_key": bool(_key()), "profile_id": c["profile_id"] or None, "spent_today_usd": round(spent, 4), "daily_usd": c["daily_usd"],
            "stills_left_today_est": int(max(0.0, c["daily_usd"] - spent) // per_still) if per_still else None, "paused": safety.paused()}


def _open(profile: str, key: str) -> dict:
    r = http().post(API.format(profile=profile), json={"url": "https://labs.google/fx/tools/flow", "timeout_seconds": int(cfg()["session_seconds"])},
                    headers={"X-API-Key": key}, timeout=60)
    if r.status_code not in (200, 201):
        raise ProviderError(f"flow_cloud: TinyFish session HTTP {r.status_code}")
    d = r.json()
    if not str(d.get("cdp_url", "")).startswith("wss://") or not d.get("session_id"):
        raise ProviderError("flow_cloud: TinyFish returned no browser address")
    return d


def _cancel(profile: str, key: str, session_id: str) -> None:
    try:                                                                 # never save: the owner's saved sign-in stays exactly as it was
        http().post(API.format(profile=profile) + "/cancel", json={"session_id": session_id}, headers={"X-API-Key": key}, timeout=60)
    except Exception:  # noqa: BLE001 - an unsaved session also ends on its own at its timeout
        pass


def _drive(cdp: str, rows: list[tuple[str, str]], out_dir: Path) -> list[dict]:
    rows_file = out_dir / "rows.json"
    rows_file.write_text(json.dumps([{"key": k, "prompt": p} for k, p in rows]))
    env = {k: v for k, v in os.environ.items() if not any(m in k.upper() for m in ("KEY", "TOKEN", "SECRET"))}  # no keys in third-party code
    env["CDP"] = cdp
    proc = subprocess.run(["node", str(DRIVER), str(rows_file), str(out_dir)], env=env, capture_output=True, text=True,
                          timeout=120 + 200 * len(rows), cwd=STUDIO)
    events = []
    for line in proc.stdout.splitlines():
        try:
            events.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return events


def run(rows: list[tuple[str, str]], *, opener=None, driver=None, canceller=None) -> tuple[dict[str, Path], list[str], Path]:
    """One browser session for up to [flow_cloud] batch prompts -> ({key: downloaded file}, errors, temp dir). Guarded and ledgered."""
    c = cfg()
    if not c["profile_id"]:
        raise ProviderError("flow_cloud: no profile_id in studio.toml [flow_cloud]; the owner signs in to Google on the TinyFish profile first")
    key = _key()
    if not key:
        raise ProviderError("flow_cloud: no TinyFish key in the environment")
    rows = rows[: int(c["batch"])]
    estimate = c["usd_per_minute"] * (1 + 0.75 * len(rows))
    safety.guard("flow_cloud", estimate)
    if not ledger.allow_usd(PROVIDER, estimate, float(c["daily_usd"])):
        raise ProviderError(f"flow_cloud: today's cap ${c['daily_usd']} is used")
    tmp = Path(tempfile.mkdtemp(prefix="flow-cloud-"))
    t0 = time.monotonic()
    sess = (opener or _open)(c["profile_id"], key)
    try:
        events = (driver or _drive)(sess["cdp_url"], rows, tmp)
    finally:
        (canceller or _cancel)(c["profile_id"], key, sess["session_id"])
        minutes = (time.monotonic() - t0) / 60
        ledger.spend_usd(PROVIDER, round(max(minutes, 1.0) * c["usd_per_minute"], 6), job=f"flow:{len(rows)} stills, {minutes:.1f} min")
    asked = {k for k, _ in rows}
    files, errors = {}, []
    for ev in events:
        if ev.get("fatal"):
            raise ProviderError(f"flow: {str(ev['fatal'])[:120]}")
        k = str(ev.get("key", ""))
        if k not in asked:
            continue
        f = Path(str(ev.get("file", "")))
        if ev.get("error") or not f.is_file() or f.resolve().parent != tmp.resolve():
            errors.append(f"{k}: {str(ev.get('error', 'no file'))[:100]}")
        else:
            files[k] = f
    return files, errors, tmp


def save(src: Path, out: Path) -> Path:
    from PIL import Image, ImageFilter
    with Image.open(src) as im:
        im = im.convert("RGB")
    if im.size != (1080, 1920):
        im = im.resize((1080, 1920), Image.LANCZOS).filter(ImageFilter.UnsharpMask(radius=1.2, percent=60, threshold=2))
    out.parent.mkdir(parents=True, exist_ok=True)
    part = out.with_suffix(".part")
    im.save(part, "JPEG", quality=95)
    part.replace(out)
    return out


def make(todo: list[tuple[str, str, Path]], progress=None, **kw) -> dict:
    """Generate and save [(key, prompt, out_path)] in batches. Stops at a cap, pause or sign-in problem; a rerun resumes."""
    per = int(cfg()["batch"])
    saved, missing, errors = [], [], []
    for i in range(0, len(todo), per):
        chunk = todo[i:i + per]
        try:
            files, errs, tmp = run([(k, p) for k, p, _ in chunk], **kw)
        except ProviderError as e:
            errors.append(str(e))
            missing += [k for k, _, _ in chunk]
            if any(w in str(e) for w in ("cap", "paused", "profile", *FATAL)):
                missing += [k for k, _, _ in todo[i + per:]]
                break
            continue
        errors += errs
        for k, _p, out in chunk:
            if k in files:
                save(files[k], out)
                saved.append(k)
            else:
                missing.append(k)
        for f in tmp.iterdir():
            f.unlink()
        tmp.rmdir()
        if progress:
            progress({"saved": saved, "missing": missing, "errors": errors})
    return {"asked": len(todo), "saved": saved, "missing": missing, "errors": errors, "status": status()}


def plan_todo(plan_path: str, keys: list[str] | None = None, limit: int | None = None) -> list[tuple[str, str, Path]]:
    plan = json.loads(Path(plan_path).read_text())
    todo = []
    for v in plan["videos"]:
        for b in v["beats"]:
            k = f"s{v['slot']}b{b['beat']:02d}"
            out = Path(b["file"]) if Path(b["file"]).is_absolute() else STUDIO / b["file"]
            if (keys and k not in keys) or out.exists():
                continue                                                 # a beat that has its picture is never made twice
            todo.append((k, b["prompt"], out))
    return todo[:limit] if limit else todo


def from_plan(plan_path: str, keys: list[str] | None = None, limit: int | None = None, progress=None, **kw) -> dict:
    return make(plan_todo(plan_path, keys, limit), progress, **kw)


# ---------------------------------------------------------------- background jobs (an MCP call returns at once; a batch takes minutes)

def start_job(argv: list[str]) -> dict:
    job = uuid.uuid4().hex[:10]
    JOBS.mkdir(parents=True, exist_ok=True)
    write_atomic(JOBS / f"{job}.json", json.dumps({"job": job, "state": "running", "argv": argv, "started": time.time()}))
    log = open(JOBS / f"{job}.log", "w")
    subprocess.Popen([sys.executable, "-m", "faceless.flow_cloud", *argv, "--job", job], cwd=STUDIO, stdout=log, stderr=log,
                     start_new_session=True)
    return {"job": job, "state": "running", "check": "flow_job with this id (about 30 s per still)"}


def job_status(job: str) -> dict:
    f = JOBS / f"{job}.json"
    if not job.isalnum() or not f.exists():
        raise ValueError(f"no flow job {job!r}")
    return json.loads(f.read_text())


def _job_write(job: str | None, **fields) -> None:
    if not job:
        return
    f = JOBS / f"{job}.json"
    d = json.loads(f.read_text()) if f.exists() else {"job": job}
    d.update(fields)
    write_atomic(f, json.dumps(d, default=str))


def main(argv: list[str]) -> int:
    job = argv[argv.index("--job") + 1] if "--job" in argv else None
    flag = lambda name: argv[argv.index(name) + 1] if name in argv else None  # noqa: E731
    if not argv or argv[0] == "status":
        print(json.dumps(status(), indent=1))
        return 0
    try:
        if argv[0] == "plan" and len(argv) > 1:
            keys, limit = flag("--keys"), flag("--limit")
            rep = from_plan(argv[1], keys.split(",") if keys else None, int(limit) if limit else None,
                            progress=lambda p: _job_write(job, **p))
        elif argv[0] == "stills" and len(argv) > 2:
            rows = json.loads(Path(argv[2]).read_text())
            rep = make([(r["key"], r["prompt"], ADHOC / argv[1] / f"{r['key']}.jpg") for r in rows], progress=lambda p: _job_write(job, **p))
        else:
            print(__doc__)
            return 2
    except Exception as e:  # noqa: BLE001 - a background job records why it stopped
        _job_write(job, state="failed", error=f"{type(e).__name__}: {str(e)[:200]}")
        raise
    _job_write(job, state="done", **{k: rep[k] for k in ("asked", "saved", "missing", "errors")})
    print(json.dumps(rep, indent=1))
    return 0 if not rep["missing"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
