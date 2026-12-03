"""Google Flow stills from the cloud: a TinyFish browser that holds the owner's Google sign-in drives Flow's Image mode (0 credits), so a cloud
session makes the day's stills without the owner's PC or phone.

    python -m faceless.flow_cloud status
    python -m faceless.flow_cloud plan PLAN.json [--keys s1b01,s1b02] [--limit 10]    # PLAN.json from tools/flow_stills_plan.py

How it works: one TinyFish run (POST /v1/automation/run, profile `[flow_cloud] profile_id`) opens a Flow project, sets Image, 9:16, x1, types up to
`prompts_per_run` prompts, waits, and returns each image's flow-content.google URL. The signed CDN URL needs no login, so the image is downloaded here
(providers.fetch_bytes), resized to 1080x1920 and written to production/cache/flow/<day>/<job>/beatNN.jpg, where pipeline/visuals.py uses it before
any paid generator. Flow itself costs nothing; the TinyFish run is the cost, so it is capped (`[flow_cloud] daily_usd`, below the studio ceiling),
ledgered, and stopped by state/PAUSE. The owner signs in on TinyFish's own page once (never in chat); no password is ever handled here.
"""

from __future__ import annotations

import io
import json
import sys
from pathlib import Path

from faceless import config, ledger, safety
from faceless.config import STUDIO
from faceless.providers import ProviderError, fetch_bytes, http

API = "https://agent.tinyfish.ai/v1/automation/run"
FLOW = "https://labs.google/fx/tools/flow"
URL_HOST = "flow-content.google"
PROVIDER = "tinyfish-flow"

GOAL = """You are making still images in Google Flow for a video studio. The browser is already signed in to Google.
1. Open Flow. If a sign-in page appears instead, STOP and return {{"error": "signed-out"}}. Never type a password, never add an account.
2. Start a New project. In the settings, choose Image (never Video), aspect ratio 9:16 (portrait), outputs x1. The generate cost must read 0 credits;
   if it shows any other number, STOP and return {{"error": "not-free"}}. Never open any page about buying or upgrading credits.
3. For each prompt below, in order: clear the prompt box, type the prompt exactly, press the generate button. You may start the next prompt while
   earlier ones are still generating.
4. Wait until no image on the page is still generating (no percentage shown).
5. Return JSON: {{"images": [{{"key": "<key>", "url": "<the full https://{host}/image/... address of that prompt's image>"}}]}}, one entry per prompt,
   matched by the order you generated them. Leave out a prompt that failed rather than guessing its image.
Prompts (key: prompt):
{rows}"""


def cfg() -> dict:
    c = {"profile_id": "", "daily_usd": 0.6, "usd_per_run": 0.15, "prompts_per_run": 5, "timeout": 900, "suffix": ""}
    c.update(config.load().get("flow_cloud", {}))
    return c


def key_available() -> bool:
    return bool(_key())


def _key() -> str | None:
    return config.env("TINYFISH_API_kEY2", "TINYFISH_API_kEY", "TINYFISH_API_KEY")


def status() -> dict:
    c = cfg()
    spent = ledger.used_usd(PROVIDER)
    return {"tinyfish_key": key_available(), "profile_id": c["profile_id"] or None, "spent_today_usd": round(spent, 4), "daily_usd": c["daily_usd"],
            "runs_left_today": max(0, int((c["daily_usd"] - spent) // c["usd_per_run"])) if c["usd_per_run"] else None, "paused": safety.paused()}


def goal(rows: list[tuple[str, str]], suffix: str = "") -> str:
    lines = "\n".join(f"{k}: {(p.strip() + (' ' + suffix.strip() if suffix.strip() else '')).replace(chr(10), ' ')}" for k, p in rows)
    return GOAL.format(rows=lines, host=URL_HOST)


def parse(result, keys: list[str]) -> dict[str, str]:
    """Keep only well-formed Flow CDN URLs for keys we asked for; anything else in the run's answer is dropped."""
    if isinstance(result, str):
        try:
            result = json.loads(result)
        except json.JSONDecodeError:
            return {}
    if not isinstance(result, dict):
        return {}
    if result.get("error"):
        raise ProviderError(f"flow: {str(result['error'])[:80]}")
    out = {}
    for row in result.get("images") or []:
        k, u = str((row or {}).get("key", "")), str((row or {}).get("url", ""))
        if k in keys and k not in out and u.startswith(f"https://{URL_HOST}/"):
            out[k] = u
    return out


def run(rows: list[tuple[str, str]], *, post=None) -> dict[str, str]:
    """One TinyFish run for up to prompts_per_run prompts -> {key: url}. Guarded by the pause, the provider cap and the studio ceiling."""
    c = cfg()
    if not c["profile_id"]:
        raise ProviderError("flow_cloud: no profile_id in studio.toml [flow_cloud]; the owner signs in to Google on the TinyFish profile first")
    key = _key()
    if not key:
        raise ProviderError("flow_cloud: no TinyFish key in the environment")
    rows = rows[: int(c["prompts_per_run"])]
    cost = float(c["usd_per_run"])
    safety.guard("flow_cloud", cost)
    if not ledger.allow_usd(PROVIDER, cost, float(c["daily_usd"])):
        raise ProviderError(f"flow_cloud: today's cap ${c['daily_usd']} is used")
    body = {"url": FLOW, "goal": goal(rows, c["suffix"]), "browser_profile": "stealth", "use_profile": True, "profile_id": c["profile_id"],
            "api_integration": "quiet-money", "agent_config": {"max_duration_seconds": int(c["timeout"])}}
    post = post or (lambda b: http().post(API, json=b, headers={"X-API-Key": key}, timeout=int(c["timeout"]) + 60))
    r = post(body)
    ledger.spend_usd(PROVIDER, cost, job=f"flow:{len(rows)}")          # charged per run whatever came back
    if getattr(r, "status_code", 200) != 200:
        raise ProviderError(f"flow_cloud: TinyFish HTTP {r.status_code}")
    data = r.json()
    if data.get("status") != "COMPLETED":
        raise ProviderError(f"flow_cloud: run {data.get('status')}: {str((data.get('error') or {}).get('message', ''))[:120]}")
    return parse(data.get("result"), [k for k, _ in rows])


def save(url: str, out: Path, *, fetch=None) -> Path:
    from PIL import Image, ImageFilter
    body, _ctype = (fetch or fetch_bytes)(url)
    im = Image.open(io.BytesIO(body)).convert("RGB")
    if im.size != (1080, 1920):
        im = im.resize((1080, 1920), Image.LANCZOS).filter(ImageFilter.UnsharpMask(radius=1.2, percent=60, threshold=2))
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".part")
    im.save(tmp, "JPEG", quality=95)
    tmp.replace(out)
    return out


def from_plan(plan_path: str, keys: list[str] | None = None, limit: int | None = None, *, post=None, fetch=None) -> dict:
    """Make the missing stills of a tools/flow_stills_plan.py plan. Beats that already have a file are skipped, so a rerun resumes."""
    plan = json.loads(Path(plan_path).read_text())
    todo = []
    for v in plan["videos"]:
        for b in v["beats"]:
            k = f"s{v['slot']}b{b['beat']:02d}"
            out = (STUDIO / b["file"]) if not Path(b["file"]).is_absolute() else Path(b["file"])
            if (keys and k not in keys) or out.exists():
                continue
            todo.append((k, b["prompt"], out))
    todo = todo[:limit] if limit else todo
    per = int(cfg()["prompts_per_run"])
    saved, missing, errors = [], [], []
    for i in range(0, len(todo), per):
        chunk = todo[i:i + per]
        try:
            urls = run([(k, p) for k, p, _ in chunk], post=post)
        except ProviderError as e:
            errors.append(str(e))
            missing += [k for k, _, _ in chunk]
            if "cap" in str(e) or "paused" in str(e) or "profile" in str(e) or "signed-out" in str(e):
                break                                                    # nothing later would succeed either
            continue
        for k, _p, out in chunk:
            if k not in urls:
                missing.append(k)
                continue
            try:
                save(urls[k], out, fetch=fetch)
                saved.append(k)
            except (ProviderError, OSError, ValueError) as e:
                missing.append(k)
                errors.append(f"{k}: {str(e)[:100]}")
    left = [k for k, _, _ in todo if k not in saved and k not in missing]
    return {"asked": len(todo), "saved": saved, "missing": missing + left, "errors": errors, "status": status()}


def main(argv: list[str]) -> int:
    if not argv or argv[0] == "status":
        print(json.dumps(status(), indent=1))
        return 0
    if argv[0] == "plan" and len(argv) > 1:
        keys = limit = None
        if "--keys" in argv:
            keys = argv[argv.index("--keys") + 1].split(",")
        if "--limit" in argv:
            limit = int(argv[argv.index("--limit") + 1])
        rep = from_plan(argv[1], keys, limit)
        print(json.dumps(rep, indent=1))
        return 0 if not rep["missing"] else 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
