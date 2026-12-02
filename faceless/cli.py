"""Command line: `python -m faceless <command>` from the repo root."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from faceless import config, ledger
from faceless.config import Paths
from faceless.fsutil import write_atomic


def cfg_cards_mode() -> str:
    return config.load()["production"].get("cards", {}).get("mode", "auto")


def cmd_doctor(_args) -> int:
    ok = True
    print("Faceless Studio doctor")
    for tool in ("ffmpeg", "ffprobe"):
        found = shutil.which(tool)
        print(f"  {'OK ' if found else 'ERR'} {tool}: {found or 'missing'}")
        ok &= bool(found)
    for mod in ("PIL", "numpy", "edge_tts", "requests"):
        try:
            __import__(mod)
            print(f"  OK  python:{mod}")
        except ImportError:
            print(f"  ERR python:{mod} (pip install -r requirements.txt)")
            ok = False
    fonts = sorted(p.name for p in Paths.fonts.glob("*.ttf"))
    print(f"  {'OK ' if fonts else 'ERR'} fonts: {', '.join(fonts) or 'none'}")
    from faceless.pipeline import cards
    print(f"  {'OK ' if cards.available() else '..  '}motion cards: HyperFrames {cards.CLI} needs Node 22+ and npx "
          f"({'ready' if cards.available() else 'unavailable: videos use stills only'}); mode {cfg_cards_mode()}")
    from faceless import musiclib, qa
    n_tracks = len(musiclib.tracks())
    print(f"  {'OK ' if n_tracks else '..  '}music library: {n_tracks} tracks ({'real instrumental beds' if n_tracks else 'procedural bed only; `music --build`'}); "
          f"production.music = {config.load()['production'].get('music')}")
    from faceless.providers import images as _img
    bal = _img.muapi_balance()
    print(f"  {'OK ' if bal else '..  '}Muapi image fallback: " + (f"wallet ${bal:.2f}" if bal is not None else "no key or unreachable (falls back to OpenRouter)"))
    print(f"  {'OK ' if qa.enabled() else '..  '}semantic QA (Clef, else the Muapi judge): {'on' if qa.enabled() else 'off (needs the Cloudflare keys or a Muapi key, and [qa] enabled)'}")
    keys = {
        "llm": ["GEMINI_API_KEY", "LONGCAT_API_KEY", "OPENROUTER_API_KEY"],
        "images": ["CLOUDFLARE_API_KEY", "CLOUDFLARE_ACCOUNT_ID", "OPENROUTER_API_KEY"],
        "voice (optional premium)": ["ELEVENLABS_API_KEY"],
        "publish (optional)": ["UPLOAD_POST_API_KEY", "UPLOAD_POST_USER"],
        "decide (optional)": ["TYPESAFE_API_KEY"],
        "connected apps (Composio)": ["COMPOSIO_API_KEY"],
    }
    for group, names in keys.items():
        status = ", ".join(f"{n}={'set' if config.env(n, n.replace('_KEY', '')) else 'missing'}" for n in names)
        print(f"  ..  {group}: {status}")
    cfg = config.load()
    print(f"  ..  channel: {cfg['channel']['name']} | {cfg['production']['videos_per_day']}/day | "
          f"pillars: {', '.join(p.id for p in cfg['pillars'])} | publish mode: {cfg['publish']['mode']}")
    return 0 if ok else 1


def cmd_make(args) -> int:
    if _blocked_by_preflight(args):
        return 4
    from faceless import orchestrator
    from faceless.state import new_job
    Paths.ensure()
    if args.script:
        src = json.loads(open(args.script, encoding="utf-8").read())
        src.setdefault("source", "human")
        job = new_job(args.pillar, args.topic or src.get("title", "untitled"), slot=args.slot)
        write_atomic(Paths.final / f"{job.id}.json", json.dumps(src, indent=2, ensure_ascii=False))
        orchestrator.produce(job, judge=not args.no_judge, prefer_voice=args.voice, do_publish=not args.no_publish)
    else:
        job = orchestrator.run_one(args.pillar, args.topic, slot=args.slot, judge=not args.no_judge,
                                   prefer_voice=args.voice, do_publish=not args.no_publish)
    print(json.dumps({"job": job.id, "status": job.status, "scores": job.scores,
                      "video": job.artifacts.get("video")}, indent=2))
    return 0


def _blocked_by_preflight(args) -> bool:
    """Refuse to start a run on a machine that cannot finish it: nothing is spent on scripts that can never be rendered."""
    if getattr(args, "skip_preflight", False):
        return False
    from faceless import events, preflight
    blockers = preflight.gate()
    if not blockers:
        return False
    print("BLOCKED: this machine cannot finish a video, so nothing was started (and nothing was spent):")
    for b in blockers:
        print(f"  FAIL {b.name}: {b.detail}" + (f"\n       fix: {b.fix}" if b.fix else ""))
    print("Fix the above and run again (or --skip-preflight if you know better).")
    events.emit("PREFLIGHT_BLOCKED", checks=[b.name for b in blockers])
    return True


def cmd_daily(args) -> int:
    if _blocked_by_preflight(args):
        return 4
    from faceless import orchestrator
    jobs = orchestrator.daily(args.count, extra=args.extra, pillar=args.pillar, judge=not args.no_judge,
                              do_publish=not args.no_publish)
    for j in jobs:
        print(f"{j.slot + 1}. [{j.status:9}] {j.scores.get('gauntlet', '-'):>3}  {j.pillar:10} {j.artifacts.get('title', j.topic)}")
    print(json.dumps(ledger.summary(), indent=1))
    if not jobs:
        from faceless import safety
        if safety.paused():
            print(f"HALTED: the studio is paused ({safety.paused()}). `python -m faceless pause --resume` to continue.")
            return 3
        print("Nothing to do: every requested slot already has a finished video.")
        return 0
    produced = sum(1 for j in jobs if j.status in ("published", "packaged", "held"))
    return 0 if produced else 1


def cmd_status(_args) -> int:
    from faceless.state import all_jobs
    day = ledger.today()
    for j in all_jobs():
        if j.day == day:
            print(f"{j.id:70} {j.status:10} {j.scores}")
    print(json.dumps(ledger.summary(), indent=1))
    return 0


def cmd_ideas(args) -> int:
    from faceless.pipeline import ideate
    reserved: list[str] = []
    for _ in range(args.n):
        item = ideate.next_topic(args.pillar, reserved)
        reserved.append(item["topic"])
        print(json.dumps(item, ensure_ascii=False))
    return 0


def cmd_caption_check(args) -> int:
    from faceless import capcheck
    res = capcheck.check(Path(args.media), Path(args.ass), args.max)
    print(json.dumps(res, indent=1))
    return 0 if res["ok"] else 1


def cmd_gauntlet(args) -> int:
    from faceless import gauntlet
    from faceless.pipeline import ideate, package
    from faceless.state import load_job
    job = load_job(args.job)
    scr = json.loads((Paths.final / f"{job.id}.json").read_text(encoding="utf-8"))
    vo = json.loads((job.dir / "voice.json").read_text(encoding="utf-8"))
    imgs = json.loads((job.dir / "images.json").read_text(encoding="utf-8"))
    info = json.loads((job.dir / "render.json").read_text(encoding="utf-8"))
    history = [h for h in ideate.history_texts(exclude=job.id) if h not in (job.topic, scr.get("title"))]
    gates = gauntlet.check_script(scr, history)
    if not args.no_judge:
        from faceless import research
        gates += gauntlet.judge_script(scr, job.id, brief=research.brief(job.artifacts.get("brief")))[0]
    gates += gauntlet.check_voice(vo) + gauntlet.check_visuals(imgs, len(scr["beats"]))
    gates += gauntlet.check_render(info, vo) + gauntlet.check_package(package.run(job, scr))
    rep = gauntlet.report(job, gates)
    job.scores = {**job.scores, "gauntlet": rep["score"], "passed": rep["passed"]}   # the latest verdict wins
    job.save()
    print((Paths.reports / f"{job.id}.md").read_text(encoding="utf-8"))
    return 0 if rep["passed"] else 2


def cmd_retry(args) -> int:
    """Pick one stopped video job up again (the command center's Retry and Release buttons). A job that already has its pictures is
    rendered, gated and packed again from the files on disk; an earlier stop starts from the script. It packages and never uploads
    (rule 18: no new posting on YouTube; passed videos reach TikTok through the phone lane). Exit 0: packaged. 2: held, with why."""
    from faceless import events, orchestrator, safety
    from faceless.state import load_job
    try:
        job = load_job(args.job)
    except (OSError, ValueError, TypeError):
        print(f"no job {args.job} in state/jobs", file=sys.stderr)
        return 1
    if job.status not in ("failed", "held", "planned", "scripted", "visualized"):
        print(f"{job.id} is {job.status}: nothing to retry" + ("" if job.status in ("packaged", "published") else "; `python -m faceless daily` resumes it"), file=sys.stderr)
        return 1
    if why := safety.paused():
        print(f"HALTED: the studio is paused ({why}). `python -m faceless pause --resume` to continue.", file=sys.stderr)
        return 3
    if _blocked_by_preflight(args):
        return 4
    was = job.status
    events.emit("JOB_RETRY", job=job.id, was=was)
    on_disk = (Paths.final / f"{job.id}.json").is_file() and (job.dir / "voice.json").is_file() and (job.dir / "images.json").is_file()
    try:
        if job.reached("visualized") and on_disk:
            orchestrator.resume(job, do_publish=False)
        else:
            orchestrator.produce(job, judge=not args.no_judge, do_publish=False)
    except Exception as e:  # noqa: BLE001 - the reason is recorded on the job, as `daily` does
        events.emit("JOB_FAILED", job=job.id, error=str(e)[:300])
        job.notes.append(str(e)[:300])
        if job.status not in ("packaged", "published", "failed", "held"):
            job.advance("failed", error=str(e)[:200])
        else:
            job.save()
        print(json.dumps({"job": job.id, "status": job.status, "was": was, "why": str(e)[:300]}))
        print(f"{job.id} failed again: {str(e)[:300]}", file=sys.stderr)
        return 1
    why = job.notes[-1] if job.status == "held" and job.notes else ""
    print(json.dumps({"job": job.id, "status": job.status, "was": was, "score": job.scores.get("gauntlet"), "why": why}))
    if job.status != "packaged":
        print(f"{job.id} is {job.status}: {why or 'see its gauntlet report'}", file=sys.stderr)
    return 0 if job.status == "packaged" else 2


def cmd_crew(args) -> int:
    """Mission control (faceless/missions.py): the board, dispatch, and how agents report and ask each other for help."""
    from faceless import missions
    return missions.main(args.rest)


def cmd_x(args) -> int:
    """The X desk (faceless/xdesk.py): an X draft per finished video; `x status`, `x log <job> posted --url U`. Never posts."""
    from faceless import xdesk
    return xdesk.main(args.rest)


def cmd_speak(args) -> int:
    """The command center's voice: Quinton reads the summary or the next action (faceless/speak.py)."""
    from faceless import speak
    return speak.main([args.what])


def cmd_instruments(args) -> int:
    from faceless import instruments
    return instruments.main([*(["--json"] if args.json else []), *(["--for", args.agent] if args.agent else []), *(["--probe"] if args.probe else []),
                             *(["--fast"] if args.fast else [])])


def cmd_agent(args) -> int:
    """The team board (faceless/team.py): `agent beat <agent> <status> --task ... [--done N --total M --tokens-in N --usd X]`, `agent board`, `agent gauges`."""
    from faceless import team
    return team.main(args.rest)


def cmd_prospect(args) -> int:
    """The prospect machine (faceless/prospects.py): people who wrote to us -> the DM desk's list -> drafts. It never contacts anyone."""
    from faceless import prospects
    return prospects.main(args.rest)


def cmd_toolbox(args) -> int:
    """The toolbox (faceless/toolbox.py): search the local copy of the Awesome REA catalog for a reviewed tool."""
    from faceless import toolbox
    return toolbox.main(args.rest)


def cmd_publish(args) -> int:
    from faceless.providers import publish
    from faceless.state import load_job
    job = load_job(args.job)
    if not job.scores.get("passed") and not args.force:
        # Rule 6: held or failing videos ship only after their gates pass (`faceless gauntlet <job>` re-checks)
        print(f"{job.id} has not passed the gauntlet (status {job.status}, score {job.scores.get('gauntlet', '-')}). "
              f"Fix it and re-run `python -m faceless gauntlet {job.id}`, or pass --force after a human review.",
              file=sys.stderr)
        return 2
    meta = json.loads((job.dir / "meta.json").read_text(encoding="utf-8"))
    res = publish.publish(job, meta)
    job.artifacts["publish"] = res
    if job.status != "published":
        job.advance("published", manual=True, forced=bool(args.force and not job.scores.get("passed")))
    job.save()   # a job that was already published still keeps what this run added (the YouTube upload)
    print(json.dumps(res, indent=2, default=str))
    return 0


def cmd_host(args) -> int:
    """The recurring host: status | voice | character | line | clip [--apply] | anchor VIDEO."""
    from faceless import host
    a = args.action
    if a == "status":
        print(json.dumps(host.status(), indent=1))
    elif a == "voice":
        print("voice profile:", host.design_voice(force=args.force))
    elif a == "character":
        print("character:", host.create_character())
    elif a == "line":
        key, text, backend = host.choose_line()
        print(f"chosen by {backend}: [{key}] {text}")
    elif a == "clip":
        line = args.text or host.choose_line()[1]
        res = host.make_clip(line, apply=args.apply, max_usd=args.max_usd)
        print(json.dumps(res, indent=1, default=str))
        if not args.apply:
            print("priced only; add --apply to generate (spends the price above)")
    elif a == "anchor":
        print("voice anchor:", host.keep_voice_anchor(args.text))
    return 0


def cmd_post_backlog(args) -> int:
    """Put made, quality-passed videos that never reached YouTube on today's remaining slots (strongest series first)."""
    from datetime import datetime
    from zoneinfo import ZoneInfo
    from faceless import backlog, safety
    from faceless.providers import ProviderError, ProviderUnavailable, publish
    from faceless.state import all_jobs
    jobs = all_jobs()
    todo = backlog.plan(jobs, args.n)
    for job, when in todo:
        print(f"{when:%a %H:%M %Z}  {job.pillar:<10} score {job.scores.get('gauntlet')}  {job.artifacts.get('title') or job.id}")
    if not todo or not args.apply:
        print("nothing to post" if not todo else "dry run; add --apply to schedule these")
        return 0
    failed = 0
    for job, when in todo:
        job.artifacts["youtube_plan"] = {"post_at": when.isoformat()}
        meta = backlog.meta(job)
        try:
            safety.guard("publish via youtube")
            res = publish.youtube(job, meta)
            print(f"scheduled {job.id}: {res.get('video_id')} at {when:%H:%M %Z}")
        except (ProviderError, ProviderUnavailable) as e:
            failed += 1
            print(f"NOT scheduled {job.id}: {e}", file=sys.stderr)
        job.save()
        if failed and isinstance(sys.exc_info()[1], ProviderUnavailable):
            break
    return 1 if failed else 0


def cmd_yt_channel(args) -> int:
    """Show what differs between studio.toml [youtube] and the live channel; --apply makes the channel match."""
    from faceless import ytchannel
    want = ytchannel.desired()
    now = ytchannel.live(want["channel_id"])
    todo = ytchannel.plan(want, now)
    print("the live channel already matches studio.toml" if not todo else "to change: " + ", ".join(todo))
    if todo and args.apply:
        print("done: " + ", ".join(ytchannel.apply(want, now, todo)))
    elif todo:
        print("run again with --apply to make these changes")
    print("by hand in Studio (the API cannot): profile picture channel/brand-kit/avatar.png, channel links, pinning a comment")
    return 0


def cmd_yt_verify(args) -> int:
    """Read back every video scheduled in the last 14 days: still there, processed, public on time. Exit 2 if any is not."""
    from datetime import timedelta
    from faceless import ytchannel
    from faceless.providers import ProviderUnavailable
    from faceless.state import all_jobs
    since = datetime.now(timezone.utc) - timedelta(days=14)
    videos = {y["video_id"]: {"job": j.id, "post_at": y.get("post_at")} for j in all_jobs()
              if (y := j.artifacts.get("youtube")) and y.get("video_id") and (not y.get("post_at") or datetime.fromisoformat(y["post_at"]) > since)}
    try:
        problems, rows = ytchannel.verify(videos)
    except ProviderUnavailable as e:    # a spent quota is a wait, not a defect: say so plainly instead of a traceback
        print(f"yt-verify could not run: {e}. Nothing is wrong with the videos; run it again after 07:00 UTC.")
        return 1
    for r in rows:
        print(f"{r['video']}  {str(r['privacy']):8} {str(r['processing']):10} views {r['views']:>6}  likes {r['likes']:>4}  comments {r['comments']:>3}  {r['job']}")
    for p in problems:
        print("PROBLEM:", p)
    print(f"{len(rows)} video(s) checked, {len(problems)} problem(s)")
    return 2 if problems else 0


def cmd_yt_comments(args) -> int:
    """Post the first comment on every scheduled YouTube video that has gone public."""
    from faceless.providers import publish
    done = publish.post_due_comments()
    print(f"first comment posted on {len(done)} video(s)" + (": " + ", ".join(done) if done else ""))
    return 0


def cmd_scout(args) -> int:
    from faceless import scout, strategy
    extra = json.loads(Path(args.import_file).read_text(encoding="utf-8")) if args.import_file else None
    scout.run(act=args.act, extra=extra)
    print((scout.REPORT).read_text(encoding="utf-8"))
    try:                                                # the strategy file follows the scout's numbers; a failure here never fails the scout
        print(f"strategy: {strategy.write()['path']}")
    except Exception as e:  # noqa: BLE001
        print(f"strategy not updated: {type(e).__name__}: {e}")
    return 0


def cmd_strategy(_args) -> int:
    """Strategy: `strategy` rewrites channel/STRATEGY.md's data block from the latest numbers and keeps the judgment below it."""
    from faceless import strategy
    res = strategy.write()
    print(f"{res['path']}: {res['shorts']} Shorts from snapshot {res['snapshot'] or 'none'}; trend rows {res['trend_rows']}")
    return 0


def cmd_empire(_args) -> int:
    from faceless import empire
    empire.write()
    print(empire.RANKING.read_text(encoding="utf-8"))
    return 0


def cmd_kit(args) -> int:
    from faceless import repurpose
    if args.issue:
        out = repurpose.weekly_issue(end=args.target)
        print(out or "no kit items in the last 7 days; run `kit` first")
        return 0 if out else 1
    res = repurpose.build(args.target)
    for r in res:
        print(r["job"], "->", r.get("error") or f"{r['carousel']} slides, audio={'yes' if r['audio'] else 'no'}, {len(r['files'])} files")
    if not res:
        print("no packaged videos matched; pass a post day (YYYY-MM-DD) or a job id")
    return 0 if res and not any("error" in r for r in res) else 1


def cmd_flow(args) -> int:
    from faceless import flow
    if args.action == "status":
        print(json.dumps(flow.status(), indent=2))
        return 0
    path = flow.shotlist(args.day)
    print(path.read_text(encoding="utf-8"))
    return 0


def cmd_cineedit(args) -> int:
    from pathlib import Path
    from faceless import cineedit
    src = Path(args.clip)
    if args.brand_only:
        out = Path(args.out) if args.out else src.parent / f"{src.stem}-branded.mp4"
        print(json.dumps(cineedit.brand_only(src, out, card_line=args.card), indent=2))
        return 0
    if args.impact is None:
        print("--impact is required unless --brand-only")
        return 2
    out = Path(args.out) if args.out else src.parent / f"{src.stem}-edit.mp4"
    res = cineedit.edit(src, out, impact=args.impact, card_line=args.card)
    print(json.dumps(res, indent=2))
    return 0


def cmd_gigart(args) -> int:
    from faceless import gigart
    for p in gigart.build():
        print(p)
    return 0


def cmd_craftcheck(args) -> int:
    from pathlib import Path
    from faceless import craftcheck
    report = json.loads(Path(args.report).read_text(encoding="utf-8")) if args.report else {}
    findings = craftcheck.check_reel(Path(args.video), report)
    for f in findings:
        tag = "PASS " if f["ok"] else ("FIX  " if f.get("confirmed", True) else "WATCH")
        print(f"{tag} {f['lesson']:<3} {f['rule']} | {f['detail']}")
    row = craftcheck.record(Path(args.video).name, findings)
    print(f"\n{row['passed']} passed, {len(row['to_fix'])} to fix next render, {len(row['watch'])} to watch (state/craft.jsonl)")
    return 0   # advisory: the engine is autonomous and never stops on a craft finding (owner, 2026-10-23)


def cmd_products(_args) -> int:
    from faceless import products
    res = products.build_all()
    bad = 0
    for slug, r in res.items():
        print(f"{slug}: {'VERIFIED' if r['verified'] else 'NOT VERIFIED'}, {r['previews']} previews -> {r['file']}")
        for name, got, want, good in r["rows"]:
            print(f"  {'ok ' if good else 'BAD'} {name}: sheet={got} python={want}")
        for e in r["errors"]:
            print("  error:", e)
        bad += 0 if r["verified"] else 1
    return 1 if bad else 0


def cmd_planner(args) -> int:
    from faceless import planner_art, planner_clean, product_planner as pp
    if args.action == "build":
        sizes = ("Letter", "A4") if args.size == "both" else (args.size,)
        res = pp.build(sizes, limit=args.days)
        for size, f in res["files"].items():
            print(f"{size}: {f['path']} ({f['mb']} MB)")
        print(f"{res['days']} days in {res['seconds']} s. Next: python -m faceless planner check")
        return 0
    if args.action == "check":
        bad = 0
        for name, ok, detail, hard in pp.check():
            print(f"{'ok  ' if ok else ('FAIL' if hard else 'warn')} {name}: {detail}")
            bad += 0 if ok or not hard else 1
        return 1 if bad else 0
    if args.action == "ingest":
        if not args.folder:
            raise SystemExit("usage: planner ingest <folder> [--start N]")
        done = planner_clean.ingest(Path(args.folder), args.start)
        print(f"{len(done)} pictures copied to assets/planner/source (days {done[0][0]} to {done[-1][0]})" if done else "no pictures found")
        return 0
    if args.action == "clean":
        box = tuple(float(v) for v in args.box.split(",")) if args.box else None
        rep = planner_clean.run_clean(box)
        hit = {k: v for k, v in rep.items() if v["removed"]}
        print(f"{len(rep)} pictures checked, {len(hit)} had a handle removed (report: assets/planner/clean-report.json). Look at assets/planner/clean-before-after.jpg before you trust it.")
        return 0
    if args.action == "inventory":
        print(json.dumps(planner_clean.inventory(), indent=2))
        return 0
    if args.action == "posters-make":
        from faceless import planner_poster_make
        print(f"typeset wellness posters {planner_poster_make.make()}")
        return 0
    from faceless import planner_cover
    folder = Path(config.STUDIO) / "channel" / "products" / pp.PRODUCT
    planner_cover.cover(1700, 2200).save(folder / "cover.png")
    print(folder / "cover.png")
    for name, style in (("cover-desk.png", "desk"), ("cover-coin.png", None)):                       # the alternates for A/B (skill faceless-cover)
        (planner_cover.cover(1700, 2200, style=style) if style else planner_cover.cover_coin(1700, 2200)).save(folder / name)
        print(folder / name)
    return 0


def cmd_panel(args) -> int:
    from faceless import panel
    brief = Path(args.brief).read_text(encoding="utf-8")
    res = panel.run(brief, [m.strip() for m in args.models.split(",") if m.strip()], args.runs, label=args.label or Path(args.brief).stem)
    for m, r in res["models"].items():
        print(f"{m}: votes {r['votes'] or 'none'}, failed {r['failed']}, mean confidence {r['mean_confidence']}, ${r['usd']}")
    print("tally:", res["tally"], "| saved:", panel.save(res))
    return 0


def cmd_autoresponder(_args) -> int:
    from faceless import autoresponder
    for path in autoresponder.write():
        print(path.relative_to(config.STUDIO) if hasattr(config, "STUDIO") else path)
    return 0


def cmd_brandkit(args) -> int:
    from faceless import brandkit
    if args.samples:
        for r in brandkit.samples():
            print(r["dir"])
        print(brandkit.write_gig())
        return 0
    if not args.name:
        print("give a channel name, or --samples")
        return 2
    try:
        r = brandkit.build(args.name, args.tagline, args.palette, args.niche, [x.strip() for x in args.pills.split(",") if x.strip()], args.out)
    except ValueError as e:
        print(e)
        return 2
    print(r["dir"], "->", r["zip"])
    return 0


def cmd_qa(args) -> int:
    from faceless import qa
    res = qa.calibrate(args.images, args.scripts)
    for kind in ("images", "scripts"):
        rows = res[kind]
        print(f"{kind}: {len(rows)} scored")
        keys = [k for k in (rows[0] if rows else {}) if k not in ("file", "flags")]
        for k in keys:
            vals = sorted(r[k] for r in rows)
            print(f"  {k}: median {vals[len(vals) // 2]:.2f}  p90 {vals[int(len(vals) * .9)]:.2f}  max {vals[-1]:.2f}  over-threshold {sum(1 for r in rows if k in r['flags'])}")
        for r in rows:
            if r["flags"]:
                print("   flagged", r["file"], {k: r[k] for k in keys}, r["flags"])
    return 0


def cmd_music(args) -> int:
    from faceless import musiclib
    if args.build:
        for r in musiclib.build(args.limit):
            print(json.dumps({k: r[k] for k in r if k in ("file", "seconds", "bpm", "failed", "skipped")}))
        return 0
    rows = musiclib.tracks()
    for t in rows:
        print(f"{t['file']:14} {t['seconds']:>5}s  {t['bpm']} bpm  {t['mood'][:70]}")
    print(f"{len(rows)} tracks; {len(musiclib.plan())} still to build (`music --build`)")
    return 0


def cmd_policy(args) -> int:
    from pathlib import Path

    from faceless import policy
    if args.record:
        pid, file = args.record
        res = [policy.record_text(pid, Path(file).read_text(encoding="utf-8", errors="replace"))]
    else:
        res = policy.check()
    policy.write_report(res)
    for r in res:
        print(f"{r['id']:34} {r['status']:12} {r['rules']:>3} rules" + (f"  +{len(r['added'])} -{len(r['removed'])}" if r["status"] == "changed" else ""))
    late = policy.stale()
    if late:
        print("never read or older than 14 days:", ", ".join(late))
    return 0


def cmd_variety(args) -> int:
    from faceless import variety
    variety.write(args.n)
    print(variety.REPORT.read_text(encoding="utf-8"))
    return 0


def cmd_mix(_args) -> int:
    """The offense / defense split of the unused backlog and of the videos made so far; a check on the keyword read of posture."""
    from faceless import mix
    from faceless.pipeline import ideate
    cfg = mix.settings()
    pool = [i for i in ideate.load_backlog() if i["topic"].lower() not in {h.lower() for h in ideate.history_texts()}]
    print(f"rules: {'on' if cfg['enabled'] else 'off'}; per day at most {cfg['defense_max']} defense, at least {cfg['offense_min']} offense, "
          f"a lead word ({', '.join(cfg['lead_words'])}) once")
    by: dict[str, dict] = {}
    for i in pool:
        by.setdefault(i["pillar"], {mix.OFFENSE: 0, mix.DEFENSE: 0, mix.NEUTRAL: 0})[mix.posture(i)] += 1
    for pid, c in sorted(by.items()):
        print(f"{pid:12} offense {c[mix.OFFENSE]:3}  neutral {c[mix.NEUTRAL]:3}  defense {c[mix.DEFENSE]:3}")
    print("backlog total", mix.split(pool))
    return 0


def _muapi_payload(args, upload: bool) -> dict:
    """--json FILE and --set key=value (values parse as JSON when they can; @file reads text). A local media file for an input
    becomes a hosted URL when `upload` is true (free); for an estimate it becomes a placeholder so nothing is uploaded."""
    from faceless import muapi
    payload = {}
    if args.json:
        payload.update(json.loads(Path(args.json).read_text(encoding="utf-8")))
    for item in args.set or []:
        k, eq, v = item.partition("=")
        if not eq:
            raise SystemExit(f"--set expects key=value, got {item!r}")
        if v.startswith("@") and Path(v[1:]).is_file() and Path(v[1:]).suffix.lower() in (".txt", ".md", ".json", ""):
            v = Path(v[1:]).read_text(encoding="utf-8").strip()
        else:
            try:
                v = json.loads(v)
            except ValueError:
                pass
        payload[k] = v
    media = (".jpg", ".jpeg", ".png", ".webp", ".gif", ".mp4", ".mov", ".webm", ".mp3", ".wav")

    def lift(v):
        if isinstance(v, str) and v.lower().endswith(media) and Path(v).is_file():
            return muapi.upload(v) if upload else "https://example.com/" + Path(v).name
        if isinstance(v, list):
            return [lift(x) for x in v]
        return v
    return {k: lift(v) for k, v in payload.items()}


def cmd_muapi(args) -> int:
    """The Muapi desk: find, inspect, price and run any model under the studio's spend limits."""
    from faceless import muapi, safety
    act, rest = args.action, args.rest
    if act == "catalog":
        rows = muapi.catalog(refresh=args.refresh)
        if args.category:
            rows = [m for m in rows if (m["category"] or "").lower() == args.category.lower()]
            for m in sorted(rows, key=lambda m: (m["cost"] if m["cost"] is not None else 9e9))[:args.limit]:
                print(f"{'~' if m['dynamic'] else ' '}${(m['cost'] if m['cost'] is not None else -1):8.4f}  {m['name']:46} {m['desc'][:70]}")
        else:
            from collections import Counter
            print(f"{len(rows)} enabled models")
            for cat, n in Counter(m["category"] for m in rows).most_common():
                print(f"  {n:4}  {cat}")
        return 0
    if act == "find":
        for m in muapi.find(" ".join(rest), category=args.category, family=args.family, max_usd=args.max_usd, limit=args.limit):
            print(f"{'~' if m['dynamic'] else ' '}${(m['cost'] if m['cost'] is not None else -1):8.4f}  {m['name']:44} [{m['category']}] needs {', '.join(m['required'][:4])}\n            {m['desc'][:100]}")
        return 0
    if act == "inspect" and rest:
        m = muapi.get(rest[0])
        if not m:
            print(f"unknown model {rest[0]!r}")
            return 1
        print(f"{m['name']}  [{m['category']}]  ${m['cost']} {'(varies with the request)' if m['dynamic'] else ''}\n{m['desc']}\n")
        for f in muapi.params(m["name"]):
            print(f"  {'*' if f['required'] else ' '} {f['name']:22} {str(f['type']):9} default={f['default']!r:12} {('options ' + str(f['enum'])[:60]) if f['enum'] else ''} {f['description'][:60]}")
        print("\n  * = required")
        return 0
    if act == "estimate" and rest:
        e = muapi.estimate(rest[0], _muapi_payload(args, upload=False))
        print("no price available" if e is None else f"${e:.4f}")
        return 0 if e is not None else 1
    if act == "run" and rest:
        name = rest[0]
        payload = _muapi_payload(args, upload=bool(args.yes))
        est = muapi.estimate(name, payload)
        print(f"{name}: estimated {'unknown' if est is None else f'${est:.4f}'}; spent today ${ledger.usd_total():.2f} of the ${safety.ceiling():.2f} ceiling")
        if not args.yes:
            print("dry run: nothing was spent. Add --yes to run it.")
            return 0
        out = muapi.run(name, payload, args.out, max_usd=args.max_usd, label=args.label)
        print(f"done: ${out['usd']:.4f}, wallet {out['balance']}, {out['seconds']} s")
        for f in out["files"]:
            print("  file:", f)
        for t in out["text"]:
            print("  text:", t[:2000])
        for d in out["data"]:
            print("  data:", json.dumps(d)[:800])
        return 0
    if act == "result" and rest:
        out = muapi.result(rest[0], args.out)
        print(json.dumps({k: v for k, v in out.items() if v}, indent=1)[:3000])
        return 0
    if act == "balance":
        bal = muapi.balance()
        print("no key or unreachable" if bal is None else f"wallet ${bal:.2f}")
        print(f"spent today ${ledger.usd_total():.2f} of the ${safety.ceiling():.2f} daily ceiling; desk used ${ledger.used('muapi', muapi.UNIT):.2f} of ${float(muapi.cfg()['daily_usd']):.2f}")
        return 0
    if act == "snapshot":
        rows = muapi.catalog(refresh=True)
        n = muapi.write_snapshot(rows)
        ref = Path(config.STUDIO) / ".claude" / "skills" / "muapi" / "references" / "catalog.md"
        ref.parent.mkdir(parents=True, exist_ok=True)
        ref.write_text(muapi.digest(rows), encoding="utf-8")
        print(f"snapshot: {n} models -> {muapi.SNAPSHOT.relative_to(config.STUDIO)} and {ref.relative_to(config.STUDIO)}")
        return 0
    if act == "doctor":
        bal = muapi.balance()
        rows = muapi.catalog()
        print(f"  {'OK ' if muapi.available() else 'ERR'} MUAPI_API_KEY {'set' if muapi.available() else 'missing'}")
        print(f"  {'OK ' if bal is not None else '..  '} wallet {'$%.2f' % bal if bal is not None else 'unknown'}")
        print(f"  {'OK ' if rows else 'ERR'} catalog {len(rows)} models; snapshot {'present' if muapi.SNAPSHOT.exists() else 'MISSING (run `muapi snapshot`)'}")
        print(f"  {'OK ' if not safety.paused() else 'ERR'} {'running' if not safety.paused() else 'PAUSED: ' + str(safety.paused())}")
        print(f"  ..  limits: desk ${float(muapi.cfg()['daily_usd']):.2f}/day, ${float(muapi.cfg()['per_call_usd']):.2f}/call; studio ceiling ${safety.ceiling():.2f}/day")
        return 0 if muapi.available() and rows else 1
    print("usage: muapi catalog|find <words>|inspect <model>|estimate <model>|run <model>|result <id>|balance|snapshot|doctor")
    return 2


def cmd_pause(args) -> int:
    from faceless import safety
    if args.resume:
        print("resumed" if safety.resume() else "was not paused")
    elif args.reason:
        safety.pause(" ".join(args.reason))
        print("PAUSED: no paid calls, no publishing, `daily`/`make` refuse. `python -m faceless pause --resume` to continue.")
    else:
        print(f"paused: {safety.paused()}" if safety.paused() else f"running; spent ${ledger.usd_total():.2f} of the ${safety.ceiling():.2f} daily ceiling")
    return 0


def cmd_skills(args) -> int:
    """Lint every skill: the skills are the scheduled routines' instructions, so a stale one is a production bug."""
    from faceless import skilllint
    res = skilllint.lint_all()
    print(skilllint.report(res))
    bad = skilllint.failures(res)
    print(f"\n{len(res)} skills, {bad} failure(s)")
    return 1 if bad else 0


def cmd_context(args) -> int:
    """Is the Markdown map (CLAUDE.md routing, workspace CONTEXT.md files, skills) still true? Reads only; never edits."""
    from faceless import contextlint
    res = contextlint.check()
    print(contextlint.report(res))
    return 1 if any(l == "fail" for l, _ in res) else 0


def cmd_monid(args) -> int:
    """The Monid desk: discover, inspect, price and run pay-per-use data endpoints under the studio's spend limits (dry run unless --yes)."""
    from faceless import monid, safety
    act, rest = args.action, args.rest
    if act == "find" and rest:
        for r in monid.discover(" ".join(rest), args.limit):
            p = r.get("price") or {}
            print(f"{r['provider']}{r['endpoint']}  {p.get('type')} ${monid._num(p.get('amount', p.get('value')))}\n    {str(r.get('description'))[:110]}")
        return 0
    if act == "inspect" and len(rest) == 2:
        i = monid.inspect(rest[0], rest[1])
        print(json.dumps({k: i.get(k) for k in ("id", "description", "price", "inputSchema", "notes")}, indent=1)[:4000])
        return 0
    if act == "run" and len(rest) == 2:
        payload = json.loads(args.input or "{}")
        est = monid.estimate(monid.inspect(rest[0], rest[1]), args.results)
        print(f"{rest[0]}{rest[1]}: worst case {'unknown (pass --results N)' if est is None else f'${est:.4f}'}; spent today ${ledger.usd_total():.2f} of the ${safety.ceiling():.2f} ceiling")
        if not args.yes:
            print("dry run: nothing was spent. Add --yes to run it.")
            return 0
        out = monid.run(rest[0], rest[1], payload, results=args.results, max_usd=args.max_usd, label=args.label)
        print(f"done: ${out['usd']:.4f}, wallet {out['balance']}\n  file: {out['file']}\n  output: {json.dumps(out['output'])[:1200]}")
        return 0
    if act == "result" and rest:
        print(json.dumps(monid.result(rest[0]), indent=1, default=str)[:3000])
        return 0
    if act == "balance":
        bal = monid.balance()
        print("no key or unreachable" if bal is None else f"wallet ${bal:.2f}")
        print(f"desk used ${ledger.used('monid', monid.UNIT):.2f} of ${float(monid.cfg()['daily_usd']):.2f} today")
        return 0
    print("usage: monid find <words> | inspect <provider> <endpoint> | run <provider> <endpoint> --input '{...}' [--results N] [--yes] | result <id> | balance")
    return 1


def cmd_brain(args) -> int:
    """The Brain: transcripts in, notes out (skill faceless-brain)."""
    from faceless import brain
    a, rest = args.action, args.rest
    if a == "ingest" and rest and args.file:
        print(brain.ingest(rest[0], Path(args.file).read_text(encoding="utf-8"), args.method, args.speaker or "", args.title or ""))
        return 0
    if a == "check":
        bad = brain.check()
        for k, v in bad.items():
            print(k, "->", "; ".join(v))
        print(f"{len(brain.notes())} note(s), {len(bad)} with problems")
        return 1 if bad else 0
    if a == "index":
        print(f"{brain.index()} note(s) indexed in brain/INDEX.md")
        return 0
    if a == "search" and rest:
        for h in brain.search(" ".join(rest)):
            print(f"{h['score']:>3}  {h['note']}  {h['line'][:100]}")
        return 0
    if a == "watch":
        for v in brain.watch():
            print(v["url"], v["channel"], v["title"][:80])
        return 0
    if a == "fetch" and rest and args.paid:
        text = brain.fetch_paid(rest[0])
        out = Path(config.STUDIO) / "state" / "brain" / "raw" / f"{rest[0]}.txt"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        print(out)
        return 0
    if a == "status":
        print(json.dumps(brain.status(), indent=1))
        return 0
    print("usage: brain ingest URL --file PATH --method exa|owner|tokconnect|transcriptx|muapi | check | index | search WORDS | watch | fetch VIDEO_ID --paid | status")
    return 1


def cmd_flint(args) -> int:
    """Flint, the free extra hands: status (measured success rates) | ask TEXT | seeds [-n N] [--pillar P] [--dry-run]. Never on the critical path."""
    from faceless import flint
    from faceless.providers import ProviderError, ProviderUnavailable
    try:
        if args.action == "status":
            print(json.dumps(flint.status(), indent=1))
        elif args.action == "ask" and args.rest:
            print(flint.ask(" ".join(args.rest), task="cli-ask"))
        elif args.action == "seeds":
            res = flint.seeds(args.n, args.pillar, dry_run=args.dry_run)
            for r in res["rows"]:
                print(f"- [{r['pillar']}] {r['topic']}  | {r['hook']}")
            print(f"asked {res['asked']}, returned {res['returned']}, phrase-clean {res['phrase_clean']}, kept {res['kept']}, written {res['written']}")
        else:
            print("usage: flint status | ask TEXT | seeds [-n N] [--pillar P] [--dry-run]")
            return 2
    except (ProviderError, ProviderUnavailable) as e:
        print(f"flint: {e}")
        return 1
    return 0


def cmd_marketing(args) -> int:
    """The weekly marketing brief (reads only), or move an experiment / close an owner-queue item."""
    from faceless import marketing
    a, rest = args.action, args.rest
    if a == "done" and rest:
        print("closed:", marketing.mark_done(rest[0])["ask"][:120])
    elif a == "start" and rest:
        print("running:", marketing.set_experiment(rest[0], "running")["id"])
    elif a == "result" and len(rest) >= 2:
        print(marketing.set_experiment(rest[0], rest[1], " ".join(rest[2:]))["id"], rest[1])
    else:
        print(marketing.write_brief())
    return 0


def cmd_metrics(args) -> int:
    """Read back what the last 14 days of videos earned (48-hour and 7-day snapshots) and record it for the scorer and the weekly brief."""
    from faceless import metrics
    if args.csv:
        print(metrics.to_csv(), end="")
        return 0
    if not args.pull:
        print(json.dumps(metrics.summary(), indent=1))
        return 0
    res = metrics.pull()
    print(f"{res['checked']} video(s) read, {res['snapshots']} snapshot(s) recorded, {res['rows']} scorer row(s) written")
    for p in res["problems"]:
        print("PROBLEM:", p)
    return 2 if res["problems"] else 0


def cmd_listing(args) -> int:
    """Etsy and Gumroad listing packs: build (images, video, copy, checklist) or check (the gauntlet only)."""
    from faceless import listing
    if args.action == "build":
        res = listing.build(args.product, video=not args.no_video)
        print(listing.report(res))
        return 0 if all(r["passed"] for r in res.values()) else 1
    if args.action == "check":
        bad = 0
        for pid, gates in listing.check(args.product).items():
            ok = listing.passed(gates)
            bad += not ok
            print(f"{'PASS' if ok else 'FAIL'}  {pid}: {sum(g.ok for g in gates)}/{len(gates)} gates")
            for g in gates:
                if not g.ok:
                    print(f"        {'hard' if g.hard else 'soft'}: {g.name}: {g.detail}")
        return 1 if bad else 0
    print("usage: listing build|check [product|all] [--no-video]")
    return 2


def cmd_shop(args) -> int:
    """Storefront connections and Gumroad drafts: status | plan | push [--yes] | sales."""
    from faceless import shop
    if args.action == "status":
        for r in shop.status():
            print(f"{r['state']:12} {r['rail']}: {r['detail']}" + (f"\n{'':13}next: {r['next']}" if r["next"] else ""))
        return 0
    if args.action in ("plan", "push"):
        res = shop.push(args.product if args.product != "all" else None, run=bool(args.yes) and args.action == "push")
        for r in res:
            print(f"{r['product']:28} {r['action']}  ({r['name']})")
        if args.action == "push" and not args.yes:
            print("dry run: nothing was created. Add --yes to create DRAFT products (they are never published).")
        return 0
    if args.action == "sync-urls":
        r = shop.sync_urls(apply=bool(args.yes))
        for pid, (old, new) in r["changed"].items():
            print(f"{pid}: {old} -> {new}")
        print(("updated studio.toml" if args.yes else "dry run; add --yes to write studio.toml") if r["changed"] else "shop_urls already match Gumroad")
        for pid in r["not_live"]:
            print(f"not live on Gumroad: {pid}")
        for pid in r["live_not_offered"]:
            print(f"live on Gumroad but not in shop_urls (going live in the offers is the owner's yes): {pid}")
        return 0
    if args.action == "refresh":
        if not args.yes:
            print("dry run. Add --yes to update the existing Gumroad product's name, copy, covers and thumbnail (never publishes).")
            return 0
        print(shop.refresh(args.product))
        return 0
    if args.action in ("draft", "publish"):
        pid = args.product if args.product != "all" else "daily-quiet-money-planner"
        if args.action == "draft":
            if not args.yes:
                print("dry run. Add --yes to create DRAFT listings on every rail that is ready (nothing goes live).")
                return 0
            for r in shop.draft_all(pid):
                print(f"{r.get('rail', ''):8} {r.get('product', pid)}  {r['action']}  {r.get('why', '')}")
            return 0
        rail = args.rail
        if not rail:
            raise SystemExit("usage: shop publish <product> --rail gumroad|etsy --yes")
        ok, why = shop.approval(pid, rail)
        if not ok or not args.yes:
            print(("refused: " + why) if not ok else "approved. Add --yes to set it live.")
            return 1 if not ok else 0
        print(shop.publish(pid, rail))
        return 0
    if args.action == "sales":
        fresh = shop.sales(args.days)
        print(f"{len(fresh)} new sale(s) recorded in analytics/sales.jsonl")
        return 0
    print("usage: shop status|plan|push|draft|publish|sales [product] [--rail gumroad|etsy] [--yes] [--days N]")
    return 2


def cmd_etsy(args) -> int:
    """Etsy rail: status | auth [--code CODE] | plan PRODUCT | draft PRODUCT --yes."""
    from faceless import etsy
    pid = args.product or "daily-quiet-money-planner"
    if args.action == "status":
        print(json.dumps(etsy.status(), indent=1))
    elif args.action == "auth":
        if args.code:
            print(json.dumps(etsy.finish_auth(args.code, args.state), indent=1))
        else:
            print("Open this link signed in to the Etsy shop, approve, then copy the `code` from the address bar and run `python -m faceless etsy auth --code <code>`:\n" + etsy.auth_url())
    elif args.action == "plan":
        print(json.dumps(etsy.plan(pid), indent=1))
    else:
        if not args.yes:
            print("dry run. Add --yes to create an inactive DRAFT listing (nothing goes live).")
            return 0
        print(json.dumps(etsy.create_draft(pid), indent=1, default=str))
    return 0


def cmd_keys(args) -> int:
    from faceless import keys
    rows = keys.check(only=args.service)
    print(json.dumps(rows, indent=1) if args.json else keys.render(rows))
    return 0


def cmd_songs(args) -> int:
    """Song desk: `songs` writes today's packs (idempotent; --force rewrites) | `songs status`."""
    from faceless import songs
    if args.action == "status":
        st = songs.status(args.day)
        print(f"{st['day']}: {st['packs']}/{st['wanted']} song packs ready: " + (", ".join(st["titles"]) or "none"))
        return 0 if st["packs"] >= st["wanted"] else 1
    try:
        res = songs.build_day(args.day, force=args.force)
    except Exception as e:  # noqa: BLE001 - provider and pause errors are reported, not raised
        print("songs refused:", e)
        return 1
    print(f"{res['day']}: {res['made']}/{res['wanted']} song packs in music/packs/{res['day']}/")
    for s in res["songs"]:
        print(f"  {s['slot']}. {s['title']} ({s['lane']}) - {s['hook_line']}")
    for p in res["problems"]:
        print("  problem:", p)
    return 0 if res["made"] >= res["wanted"] else 1


def cmd_phone(args) -> int:
    """Phone lane (skill faceless-phone): `phone status|queue|stage|next|done|pull|inbound|collect|approve|requeue|park|reply|heartbeat` (jobs for the owner's phone)."""
    from faceless import phone
    a, day = args.args, args.day
    act = a[0] if a else "status"
    if act == "status":
        print(json.dumps(phone.status(day), indent=1))
    elif act == "queue":
        d = day or config.today_utc().isoformat()
        flow = Path(args.flow) if args.flow else (phone.flow_from_vibe(args.vibe) if args.vibe else None)
        print(json.dumps(phone.queue_day(d, flow, fiverr=not args.no_fiverr), indent=1))
        if args.stage:
            print(json.dumps(phone.stage(d, push=not args.no_push), indent=1))
    elif act == "stage":
        print(json.dumps(phone.stage(day or config.today_utc().isoformat(), push=not args.no_push), indent=1))
    elif act == "next":
        job = phone.next_job(day)
        if not job:
            print(json.dumps({"next": None, **phone.status(day)}, indent=1))
            return 0
        files = phone.fetch(job) if args.fetch or args.push else []
        on_phone = phone.push(job, files) if args.push and files else []
        if args.push and job["kind"] == "flow_image":
            phone.snapshot(job)
        print(json.dumps({"job": job, "local_files": [str(f) for f in files], "on_phone": on_phone, "device_dir": phone.DEVICE_DIR}, indent=1, ensure_ascii=False))
    elif act == "done":
        label = None if args.ai_label is None else args.ai_label == "yes"
        print(json.dumps(phone.record(a[1], a[2], url=args.url or "", note=args.note or "", ai_label=label), indent=1))
    elif act == "inbound":
        print(json.dumps(phone.inbound(a[1], [Path(f) for f in a[2:]], push=not args.no_push), indent=1))
    elif act == "pull":
        print(json.dumps(phone.pull(a[1], push_branch=not args.no_push), indent=1))
    elif act == "collect":
        print(json.dumps(phone.collect(day), indent=1))
    elif act == "approve":
        print(f"approved: {phone.approve(a[1])}")
    elif act == "park":
        try:
            print(json.dumps(phone.park_missing(refresh=not args.no_push)))
        except (OSError, RuntimeError, subprocess.SubprocessError) as e:
            print(f"refused: {e}", file=sys.stderr)
            return 1
    elif act == "requeue":
        try:
            r = phone.requeue(a[1], note=args.note or "")
            print(json.dumps(r))
            if not r["runs"]:
                print(f"{r['id']} stays held: {r['why']}", file=sys.stderr)
                return 2
        except (OSError, ValueError, IndexError) as e:
            print(f"refused: {e}", file=sys.stderr)
            return 1
    elif act == "heartbeat":
        print(json.dumps(phone.heartbeat(a[1] if len(a) > 1 else "", reachable=not args.unreachable, note=args.note or ""), indent=1))
    elif act == "reply":
        d = day or config.today_utc().isoformat()
        job = phone.add("fiverr_reply", d, a[1], {"thread": a[1], "draft": Path(args.draft).read_text(encoding="utf-8")})
        print(f"queued {job['id']}; the owner reads it, then: python -m faceless phone approve {job['id']}" if job else "already queued or sent")
    else:
        print(cmd_phone.__doc__)
        return 1
    return 0


def cmd_comics(args) -> int:
    """Comics: `comics [--day D] [--n 5] [--reference IMG] [--theme TEXT]` draws the day's picture posts into distribution/comics/<day>/."""
    from faceless import comics
    try:
        print(comics.build(args.day, args.n, Path(args.reference) if args.reference else None, args.theme or ""))
    except Exception as e:
        print("comics refused:", e)
        return 1
    return 0


def cmd_songvideo(args) -> int:
    """Song video: `songvideo IMAGE AUDIO "Title" OUT.mp4 [--draft] [--grade dusk|warm|deep]` | `songvideo --poster IMAGE "Title" OUT.jpg`."""
    from pathlib import Path

    from faceless import songvideo
    if args.poster:
        image, title, out = args.args[:3]
        print(songvideo.poster(Path(image), title, Path(out), grade=args.grade, portrait=args.portrait, focus=args.focus))
        return 0
    image, audio, title, out = args.args[:4]
    info = songvideo.make(Path(image), Path(audio), title, Path(out), grade=args.grade, draft=args.draft, portrait=args.portrait, pan=(args.pan_from, args.pan_to))
    print(f"{info['video']}: {info['seconds']}s {info['size']}{' (draft)' if info['draft'] else ''}")
    return 0


def cmd_songpost(args) -> int:
    """Song post: `songpost --day D` writes POST.md for every song of a day | `songpost PACK_DIR VIDEO [--at ISO] [--apply]` (dry run unless --apply)."""
    from pathlib import Path

    from faceless import config, songpost
    if not args.args:
        day = args.day or config.today_utc().isoformat()
        bad = 0
        for pj in songpost.pack_dir_posts(day):
            copy = songpost.write_pack(pj)
            print(f"{pj.parent.name}: {copy['title']}" + (f"  PROBLEMS: {'; '.join(copy['problems'])}" if copy["problems"] else ""))
            bad += bool(copy["problems"])
        return 1 if bad else 0
    pj = Path(args.args[0]) / "pack.json"
    video = Path(args.args[1]) if len(args.args) > 1 else Path("")
    try:
        res = songpost.publish(pj, video, apply=args.apply, publish_at=args.at)
    except Exception as e:  # noqa: BLE001 - quota, pause and channel refusals are reported, not raised
        print("songpost refused:", e)
        return 1
    print(json.dumps(res, indent=1))
    return 0 if not res["problems"] else 1


def cmd_offer(args) -> int:
    """Offers: coverage and profile links | --batch [DAY] (make sure every passed video has its pack and row) | check TEXT | mark VIDEO pinned."""
    from faceless import offer
    if args.batch is not None:
        day = datetime.now(timezone.utc).strftime("%Y-%m-%d") if args.batch in ("today", "") else args.batch
        res = offer.batch(day)
        print(f"{res['day']}: {res['videos']} passed video(s), {res['with_offer']} with an offer, {res['written']} written now")
        for p in res["problems"]:
            print("  problem:", p)
        return 0 if not res["problems"] and res["with_offer"] == res["videos"] else 1
    if args.action == "check":
        text = " ".join(args.args)
        try:                                                          # a whole draft file: offer check path/to/draft.md
            is_file = len(args.args) == 1 and Path(args.args[0]).is_file()
        except OSError:                                               # long text is not a path
            is_file = False
        if is_file:
            text = Path(args.args[0]).read_text(encoding="utf-8")
        bad = offer.violations(text)
        print("clean" if not bad else "refused:\n  " + "\n  ".join(bad))
        return 0 if not bad else 1
    if args.action == "mark":
        if len(args.args) != 2:
            print("usage: offer mark VIDEO_ID draft|pinned")
            return 2
        try:
            row = offer.mark(args.args[0], args.args[1])
        except (KeyError, ValueError) as e:
            print(e)
            return 1
        print(f"{row['video_id']}: {row['status']}")
        return 0
    st = offer.status()
    print(f"offers on {st['videos']} video(s): {st['draft']} waiting to be pinned, {st['pinned']} pinned, {st['link_missing']} without a link")
    print("mix:", ", ".join(f"{k} x{v}" for k, v in sorted(st["by_slug"].items())) or "none yet")
    print("paid offers live:", ", ".join(st["paid_live"]) or "none (the free checklist leads every video until [offer] shop_urls has a live listing)")
    print("hub page:", st["hub"] or "NOT SET ([site] base_url)")
    print("put these in each profile's link field:")
    for p, u in st["profile_links"].items():
        print(f"  {p:10} {u}")
    return 0


def cmd_distribute(args) -> int:
    """Where a finished video can go from here: every rail with its state and the owner's next step (nothing is posted or paid for)."""
    from faceless import distribute
    rows = distribute.status(live=args.live)
    print(distribute.as_json(rows) if args.json else distribute.render(rows))
    return 0


def cmd_preflight(args) -> int:
    """Can today's run succeed? One traffic light per check; exit 1 on any fail (2 on warn with --strict)."""
    from faceless import preflight
    checks = preflight.run(wallet=not args.offline)
    if args.json:
        print(json.dumps([c.__dict__ for c in checks], indent=1))
    else:
        print(preflight.report(checks))
    return preflight.exit_code(checks, args.strict)


def cmd_intake(args) -> int:
    """Look at outside tools without installing or running them: allowlisted metadata, a red-flag scan, one dossier each."""
    from faceless import intake
    if args.apply:
        folder = Path(args.apply)
        counts = intake.apply_verdicts(folder)
        (folder / "decisions.md").write_text(intake.verdict_table(intake.load_verdicts(folder)), encoding="utf-8")
        intake.refresh_registers(folder)
        print(f"ticked and explained {counts['dossiers']} dossiers ({counts['ids_without_dossier']} ids without one); wrote {folder / 'decisions.md'} and refreshed "
              f"channel/empire/RESOURCES.md and repo-farm/registry.md")
        return 0
    if not args.items:
        print("give at least one link or install line, or --apply FOLDER to record verdicts.json into the dossiers")
        return 2
    rows = intake.run(args.items, out_dir=args.out)
    for r in rows:
        high = [c for sev, c, _ in r["flags"] if sev == "high"]
        stars = (r.get("facts") or {}).get("stars")
        print(f"{r['kind']:7} {r['name'][:46]:46} " + (f"{stars:>6} stars  " if stars is not None else " " * 14) + (f"HIGH: {', '.join(high)}" if high else r.get("note", "no high flags") if r["kind"] == "web" else "no high flags"))
    first = next((r["file"] for r in rows if r.get("file")), None)
    if first:
        print(f"\ndossiers in {Path(first).parent} (index.md lists them); each ends with a verdict box for the reviewer")
    return 0


def cmd_ci(args) -> int:
    """CI as GitHub sees it: a clean export of what a commit would contain, a scrubbed environment, the same steps as ci.yml."""
    from faceless import cilocal
    return cilocal.run(only=args.only, keep=args.keep)


def cmd_watchdog(args) -> int:
    """The dead-man's switch: reads only the repo. Prints the findings; --out writes them as Markdown for the workflow's issue step."""
    from faceless import watchdog
    findings = watchdog.evaluate()
    body = watchdog.render_md(findings)
    if args.out:
        Path(args.out).write_text(body, encoding="utf-8")
    if args.json:
        print(json.dumps(findings, indent=1))
    else:
        print(f"{watchdog.summary(findings)}\n\n{body}")
    return 1 if watchdog.failing(findings, args.fail_on) else 0


def cmd_forecast(_args) -> int:
    from faceless import forecast
    print(forecast.report())
    return 0


def cmd_memory(args) -> int:
    from faceless import memory
    if args.rebuild or not memory.DB.exists():
        print(f"indexed {memory.build()} scripts")
    for r in memory.search(" ".join(args.query), pillar=args.pillar, status=args.status, n=args.n):
        print(f"{r['day']} {r['pillar']:10} {r['status']:9} {r['score'] or '-':>4}  {r['title']}\n    {r['match']}")
    return 0


def cmd_keywords(args) -> int:
    from faceless import keywords
    if args.backlog:
        from faceless.pipeline import ideate
        used = {h.lower() for h in ideate.history_texts()}
        items = [i for i in ideate.load_backlog() if i["topic"].lower() not in used][: args.backlog]
        for i in items:
            d = keywords.demand(i["topic"])
            print(f"{d['score']:>2}  {i['pillar']:10} {i['topic']}" + (f"  <- {d['phrases'][0]}" if d["phrases"] else ""))
        return 0
    d = keywords.demand(" ".join(args.text))
    print(f"demand score {d['score']} (autocomplete phrases sharing 2+ words; 0 = no search signal)")
    for p in d["phrases"]:
        print("  -", p)
    return 0


def cmd_composio(args) -> int:
    from faceless.providers import composio_tools as ct
    if args.action == "status":
        conns = ct.connected_toolkits()
        print(f"Composio user: {ct.user_id()}")
        print("Connected:", ", ".join(f"{k} ({v})" for k, v in conns.items()) or "nothing yet")
        return 0
    if args.action == "connect":
        if args.target in ct.connected_toolkits():
            print(f"{args.target} is already connected for {ct.user_id()}.")
            return 0
        req = ct.connect(args.target)
        print(f"Open this link to connect {args.target}:\n{req.redirect_url}")
        if args.wait:
            acct = req.wait_for_connection()
            print(f"Connected: {getattr(acct, 'id', acct)} (status {getattr(acct, 'status', '?')})")
        return 0
    if args.action == "call":
        res = ct.execute(args.target, json.loads(args.args or "{}"))
        print(json.dumps(res, indent=2, default=str)[: args.max_chars])
        return 0
    return 1


def cmd_site(args) -> int:
    from faceless import site
    if args.action == "build":
        print(json.dumps(site.build(), indent=2))
    else:
        print(json.dumps(site.indexnow(), indent=2))
    return 0


def cmd_aeo(args) -> int:
    from faceless import aeo
    rows = aeo.track(engines=args.engines.split(",") if args.engines else None)
    print(json.dumps(aeo.summary(rows), indent=2, ensure_ascii=False))
    return 0


def cmd_brand(_args) -> int:
    from faceless import brand
    bg = brand.generate_background()
    print(json.dumps(brand.build(bg), indent=2))
    return 0


def cmd_podcast(args) -> int:
    """The weekly audio edition: build the episode for the week ending on --week (default yesterday), or show the latest."""
    from faceless import podcast
    if args.action == "build":
        r = podcast.build(args.week, music=not args.no_music)
        print(f"{r['items']} stories" + (f", {r['seconds']:.0f} s: {r['file']}\nnotes: {r['notes']}" if r.get("file") else f": {r.get('reason')}"))
        return 0
    weeks = sorted(p.name for p in podcast.OUT.glob("*") if (p / "EPISODE.md").exists()) if podcast.OUT.exists() else []
    print("episodes: " + (", ".join(weeks) or "none built yet"))
    return 0


def cmd_client(args) -> int:
    """Draft the owner's reply to a client (Fiverr gig or the Web3 service): discovery first, the owner's prices only, nothing sent."""
    from pathlib import Path

    from faceless import clientdesk
    msg = Path(args.file).read_text(encoding="utf-8") if args.file else args.message
    if not msg.strip():
        raise SystemExit('usage: client reply --channel fiverr|web3 [--gig studio|brand-kit] "message" (or --file thread.txt)')
    r = clientdesk.reply(msg, args.channel, args.gig if args.channel == "fiverr" else None)
    print(r["reply"] or "(no draft)")
    print("\nstill to learn: " + (", ".join(r["missing"]) or "nothing"))
    if r["problems"]:
        print("HELD, fix before sending: " + "; ".join(r["problems"]))
    return 0 if r["ready"] else 1


def cmd_frontcover(args) -> int:
    """Front covers for the products: build (all or one) | check | sheet (the series at three sizes: the squint and grid tests)."""
    from faceless import frontcover
    if args.action == "sheet":
        print(frontcover.sheet())
        return 0
    res = frontcover.build(args.product or None)
    bad = 0
    for pid, r in res.items():
        fails = [n for n, ok, _ in r["gates"] if not ok]
        bad += bool(fails)
        print(f"{'PASS' if not fails else 'FAIL'}  {pid}: {len(r['gates']) - len(fails)}/{len(r['gates'])} checks -> {r['folder']}" + (f"  failing: {fails}" if fails else ""))
        if args.action == "check":
            for n, ok, d in r["gates"]:
                print(f"      {'ok  ' if ok else 'FAIL'} {n}: {d}")
    return 1 if bad else 0


def cmd_overview(args) -> int:
    """The command center's projection: real state in, state/overview.json out (reads everything else)."""
    from faceless import overview
    doc = overview.write()
    print(json.dumps(doc, indent=1, ensure_ascii=False) if args.json else overview.summary(doc) + f"\nwrote {overview.OUT.relative_to(Paths.root)}")
    return 0


def cmd_dashboard(args) -> int:
    """Render the command center page from a fresh overview into site/command-center/ (gitignored, never deployed)."""
    from faceless import dashboard
    r = dashboard.write(out=Path(args.out) if args.out else None)
    print(f"wrote {r['dir']} ({r['bytes'] / 1024:.1f} KB, as of {r['generatedAt']}). Show it on the phone: python -m faceless serve")
    return 0


def cmd_serve(args) -> int:
    """Serve the command center on the LAN (or behind Tailscale) with a token. GET only; writes nothing."""
    from faceless import serve
    if args.init_token:
        print(serve.init_token())
        return 0
    return serve.run(args.host, args.port, show_url=args.show_url, invert=args.qr_invert, base_url=args.base_url)


def cmd_dm(args) -> int:
    """The DM desk: draft the owner's messages, record what happened. It never sends."""
    from faceless import dmdesk
    if args.action == "log":
        if len(args.rest) != 2:
            print("usage: python -m faceless dm log <draft_id> <sent|replied|clicked|bought|dead> [--handle @name] [--notes text]")
            return 2
        try:
            print(json.dumps(dmdesk.log(args.rest[0], args.rest[1], handle=args.handle or "", notes=args.notes or "")))
        except ValueError as e:
            print(f"refused: {e}")
            return 1
        return 0
    if args.action == "status":
        print(json.dumps({"funnel": dmdesk.funnel(), "follow_ups": dmdesk.follow_ups(), "weekly": dmdesk.weekly()}, indent=1))
        return 0
    try:
        r = dmdesk.draft(args.n, Path(args.prospects) if args.prospects else None)
    except dmdesk.DeskRefused as e:
        print(f"refused: {e}")
        return 1
    print(f"{len(r['drafts'])} drafts" + (" (already written today)" if r["already"] else "") + f": {r['path']}. Nothing was sent; you send by hand.")
    for s in r["skipped"]:
        print(f"  skipped {s['handle_hash'] or 'a draft'}: {s['why']}")
    for d in r["drafts"]:
        print(f"\n--- {d['id']} {d.get('handle') or ''} ({d['why']})\n{d['first']}\n    after sending: python -m faceless dm log {d['id']} sent" + ("" if d.get("handle") else " --handle @theirhandle"))
    return 0


def cmd_money(args) -> int:
    """The daily money brief: three owner actions, today's DMs, follow-ups due, what changed, what could not be done."""
    from faceless import moneybrief
    b = moneybrief.write()
    print(json.dumps(b, indent=1, ensure_ascii=False) if args.json else moneybrief.markdown(b) + f"\nwrote outbound/brief/{b['day']}.md and channel/empire/INCOME-RAILS.md")
    return 0


def cmd_receipts(args) -> int:
    """Receipts: the only proof of income. `add` records one real receipt; with no action, the month's summary."""
    from faceless import receipts
    if args.action == "add":
        if args.rail is None or args.gross is None:
            print("usage: python -m faceless receipts add --rail gumroad|etsy|fiverr|service|affiliate|other --gross 17 [--fee 2.99] [--product id] [--ref order-number] [--day YYYY-MM-DD]")
            return 2
        try:
            print(json.dumps(receipts.add(args.rail, args.gross, args.fee, args.product or "", args.ref or "", args.day, args.note or "")))
        except ValueError as e:
            print(f"refused: {e}")
            return 1
        return 0
    print(json.dumps(receipts.summary(), indent=1))
    return 0


def cmd_cash(args) -> int:
    """The money desk: every rail, its state, what the agent did, and the owner's next steps ranked by how soon they can pay (reads only)."""
    from faceless import cash
    d = cash.write()
    print(json.dumps(d, indent=1) if args.json else cash.markdown(d))
    return 0


def cmd_site_stats(args) -> int:
    """What the website did (O15): pageviews, calculator uses and shop clicks from PostHog; appends analytics/site.jsonl."""
    from faceless import sitestats
    from faceless.providers import ProviderUnavailable
    try:
        print(json.dumps(sitestats.pull(args.days), indent=1))
    except ProviderUnavailable as e:
        print("site-stats:", e)
        return 1
    return 0


def cmd_edition(args) -> int:
    """Second-language editions of passed Shorts (local packs; never posted to the English channel)."""
    from faceless import edition
    if args.job == "status":
        print(json.dumps(edition.status(), indent=1))
        return 0
    ids = [args.job] if args.job else edition.day_jobs(args.day or config.today_utc().isoformat())[: args.max]
    bad = 0
    for jid in ids:
        try:
            r = edition.make(jid, args.lang)
            print(f"{'PASS' if r['passed'] else 'HELD'} {r['lang']} {r['score']} {r['title']}  ->  {r['folder']}")
            bad += not r["passed"]
        except (ValueError, FileNotFoundError) as e:
            print(f"SKIP {jid}: {e}")
            bad += 1
    return 1 if bad else 0


def cmd_ypp(args) -> int:
    """The road to the YouTube Partner Program: --pull records today's snapshot (live subscribers), then the progress report."""
    from faceless import ypp
    if args.pull:
        ypp.pull()
    r = ypp.report()
    print(json.dumps(r, indent=1) if args.json else ypp.text(r))
    return 0


def cmd_collab(args) -> int:
    """Collaboration notes for small finance podcasts: run (find, research, draft, gate; sends nothing) | status | show SLUG | outcome SLUG EVENT."""
    from faceless import collab
    if args.action == "run":
        r = collab.run(args.limit)
        print(json.dumps(r, indent=1))
        print(f"drafts: {collab.DRAFTS} (send them yourself; record each with `collab outcome <slug> sent`)")
        return 0
    if args.action == "show":
        path = collab.DRAFTS / f"{args.slug}.md"
        print(path.read_text(encoding="utf-8") if path.exists() else f"no draft {args.slug} here (drafts are not kept between sessions)")
        return 0 if path.exists() else 1
    if args.action == "outcome":
        print(json.dumps(collab.record(args.slug, args.event)))
        return 0
    print(json.dumps(collab.status(), indent=1))
    return 0


def cmd_concepts(args) -> int:
    """Studio mode: one client brief becomes a labelled sheet of concept directions (the owner refines the pick)."""
    from faceless import concepts
    try:
        if args.samples:
            for r in concepts.samples():
                print(f"{r['folder']}: {r['directions']} directions via {', '.join(r['providers'])}")
            return 0
        r = concepts.make(args.brief, args.kind, args.n, client=args.client, hq=args.hq)
    except concepts.Refused as e:
        print("refused:", e)
        return 1
    print(f"{r['directions']} directions via {', '.join(r['providers'])}\nsheet: {r['sheet']}\nfolder: {r['folder']} (DELIVERY.md is the note to send)")
    return 0


def cmd_longform(args) -> int:
    """The weekly long-form: the week's most viewed Shorts re-cut into one 16:9 episode with chapters, or show the latest."""
    from faceless import longform
    if args.action == "build":
        r = longform.build(args.week, most=args.max, music=not args.no_music)
        print(f"{r['items']} stories" + (f", {r['seconds']:.0f} s: {r['file']}\nnotes: {r['notes']}" if r.get("file") else f": {r.get('reason')}"))
        return 0
    if args.action == "post":
        try:
            r = longform.post(args.week, apply=args.apply, publish_at=args.at)
        except Exception as e:  # noqa: BLE001 - quota, pause and channel refusals are reported, not raised
            print("longform post refused:", e)
            return 1
        print(json.dumps(r, indent=1))
        return 1 if r.get("problems") or r.get("reason") else 0
    weeks = sorted(p.name for p in longform.OUT.glob("*") if (p / "EPISODE.md").exists()) if longform.OUT.exists() else []
    print("episodes: " + (", ".join(weeks) or "none built yet"))
    return 0


def cmd_hq(args) -> int:
    """One snapshot of the whole business for the owner's HQ dashboard; reads only."""
    from faceless import hq
    s = hq.snapshot()
    if args.out:
        from faceless.fsutil import write_atomic
        write_atomic(Path(args.out), json.dumps(s, indent=1, ensure_ascii=False))
        print(f"wrote {args.out}")
    print(json.dumps(s, indent=1, ensure_ascii=False) if args.json else hq.summary(s))
    return 0


def cmd_outbound(args) -> int:
    """The service desk's outbound engine: the daily hunt for clients of the Web3 video + KOL service. It never contacts anyone."""
    from faceless import outbound
    act, rest = args.action, args.rest
    if act == "run":
        r = outbound.run(candidate_limit=args.candidates, card_limit=args.cards, package_limit=args.packages)
        print(outbound.report_md(r))
        print(f"report: channel/services/web3-video/reviews/batch-{r['day']}.md")
        return 0
    if act == "status":
        p = outbound.pipeline()
        print("leads:     " + (", ".join(f"{k} {v}" for k, v in sorted(p["leads"].items())) or "none yet"))
        print("waiting on the owner: " + (", ".join(p["packages_waiting"]) or "nothing"))
        print("outcomes:  " + (", ".join(f"{k} {v}" for k, v in sorted(p["outcomes"].items())) or "none recorded"))
        for job, slugs in p["models"].items():
            print(f"models {job}: " + (", ".join(slugs) or "UNRESOLVED (see service-scoring)"))
        return 0
    if act == "candidates":
        for c in outbound.candidates(args.candidates):
            print(f"{c['name'][:34]:34} {c['category'][:14]:14} ${c['tvl_usd']:>14,}  {c['x_handle']}")
        return 0
    if act == "lead" and rest:
        card = outbound.load_lead(rest[0])
        print(json.dumps(card, indent=1)[:6000] if card else f"no lead card for {rest[0]}")
        return 0
    if act == "package" and rest:
        pkg = outbound.load_package(rest[0])
        if not pkg:
            print(f"no package for {rest[0]}")
            return 1
        print(f"{pkg['name'] if 'name' in pkg else pkg['slug']} - {pkg['channel']} via {pkg['contact']['route']}  (gates: {pkg['gates']['verdict']})")
        if pkg["first_touch"].get("subject"):
            print(f"Subject: {pkg['first_touch']['subject']}")
        print("\n" + pkg["first_touch"]["body"] + "\n")
        for f in pkg["followups"]:
            print(f"--- step {f['step']}, +{f['days_after']}d\n{f['body']}\n")
        return 0
    if act == "outcome" and len(rest) >= 2:
        row = outbound.record(rest[0], rest[1], note=" ".join(rest[2:]) or None)
        print(f"recorded: {row['slug']} {row['event']}")
        return 0
    if act == "queue":
        d = outbound.desk()
        print(f"{d['ready']} ready, {d['review']} to review" + (f" ({d['short_of_floor']} short of the daily {outbound.cfg()['ready_min_per_day']}: no message is padded in)" if d["short_of_floor"] else ""))
        for r in d["queue"][: args.limit]:
            print(f"[{r['tier']:6}] {r['slug'][:30]:30} fit {r['fit']}  {r['angle'] or '-'}  {r['channel']}" + (f"  ({'; '.join(r['why'])})" if r["why"] else ""))
        return 0
    if act == "next":
        d = outbound.desk()
        if not d["queue"]:
            print("the queue is empty")
            return 0
        return cmd_outbound(argparse.Namespace(action="package", rest=[d["queue"][0]["slug"]], limit=0, candidates=None, cards=None, packages=None))
    if act == "reject" and rest:
        outbound.record(rest[0], "rejected", note=" ".join(rest[1:]) or None)
        print(f"rejected: {rest[0]}")
        return 0
    if act == "promote" and rest:
        print("promoted angles: " + ", ".join(outbound.promote(rest[0])))
        return 0
    if act == "review":
        r = outbound.review()
        print(f"sent {r['sent']} - {r['note']}")
        print("events: " + (", ".join(f"{k} {v}" for k, v in r["counts"].items()) or "none"))
        for key, cells in r["per"].items():
            if cells:
                print(f"{key}: " + ", ".join(f"{k} {c['positive']}/{c['sent']}" for k, c in sorted(cells.items())))
        return 0
    print("usage: faceless outbound run|status|candidates|review|lead <slug>|package <slug>|outcome <slug> <event> [note]")
    return 2


def main(argv: list[str] | None = None) -> int:
    config.load_keys()
    p = argparse.ArgumentParser(prog="faceless", description="Faceless Studio engine")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("doctor", help="check tools, fonts, keys").set_defaults(fn=cmd_doctor)
    m = sub.add_parser("make", help="produce one video")
    m.add_argument("--pillar", required=True, choices=[x.id for x in config.load()["pillars"]])
    m.add_argument("--topic")
    m.add_argument("--script", help="path to a hand-written script JSON (skips the LLM)")
    m.add_argument("--slot", type=int, default=0)
    m.add_argument("--voice", choices=["edge", "elevenlabs", "gemini"])
    m.add_argument("--no-judge", action="store_true")
    m.add_argument("--no-publish", action="store_true")
    m.add_argument("--skip-preflight", action="store_true", help="start even if the machine cannot finish a video (not recommended)")
    m.set_defaults(fn=cmd_make)
    d = sub.add_parser("daily", help="produce the day's batch (resumes: only fills slots without a finished video)")
    d.add_argument("--count", type=int)
    d.add_argument("--extra", type=int, default=0, help="make N more now; they bank into the next free posting slots")
    d.add_argument("--pillar", choices=[x.id for x in config.load()["pillars"]], help="series for every new slot (with --extra)")
    d.add_argument("--no-judge", action="store_true")
    d.add_argument("--no-publish", action="store_true")
    d.add_argument("--skip-preflight", action="store_true", help="start even if the machine cannot finish a video (not recommended)")
    d.set_defaults(fn=cmd_daily)
    sub.add_parser("status", help="today's jobs and spend").set_defaults(fn=cmd_status)
    sc = sub.add_parser("scout", help="rank the next best opportunities; --act tops up topic backlogs")
    sc.add_argument("--act", action="store_true", help="do the safe auto actions (backlog top-up) too")
    sc.add_argument("--import", dest="import_file", help="JSON list of external findings from web research")
    sc.set_defaults(fn=cmd_scout)
    sub.add_parser("strategy", help="rewrite channel/STRATEGY.md from the latest numbers (the weekly scout does this too)").set_defaults(fn=cmd_strategy)
    sub.add_parser("empire", help="run the empire gauntlet: rank the income portfolio, kill the bad ideas, list what the owner unlocks").set_defaults(fn=cmd_empire)
    kt = sub.add_parser("kit", help="repurposing kit per packaged video (thread, LinkedIn, carousel, pin, newsletter item, audio)")
    kt.add_argument("target", nargs="?", help="post day YYYY-MM-DD or job id (default: today); with --issue, the last day of the week")
    kt.add_argument("--issue", action="store_true", help="compile the week's newsletter items into one issue")
    kt.set_defaults(fn=cmd_kit)
    fl = sub.add_parser("flow", help="Flow lane: today's 3-prompt shot list for the owner's Google Flow session, or inbox status")
    fl.add_argument("action", nargs="?", choices=["shotlist", "status"], default="shotlist")
    fl.add_argument("--day", help="YYYY-MM-DD (default today)")
    fl.set_defaults(fn=cmd_flow)
    ce = sub.add_parser("cineedit", help="cinematic edit of a Flow clip: speed ramps into the hit, adaptive grade, grain, brand, end card")
    ce.add_argument("clip")
    ce.add_argument("--impact", type=float, default=None, help="seconds into the SOURCE clip where the peak lands (not needed with --brand-only)")
    ce.add_argument("--brand-only", action="store_true", help="leave the cut as made and add only the Quiet Money mark and end card")
    ce.add_argument("--out", help="output path (default <clip>-edit.mp4)")
    ce.add_argument("--card", default="QUIET MONEY", help="end-card line")
    ce.set_defaults(fn=cmd_cineedit)
    ga = sub.add_parser("gigart", help="Fiverr gig gallery images (1280x769 hero, what-you-get, proof) for the brand-kit and studio gigs")
    ga.set_defaults(fn=cmd_gigart)
    cc = sub.add_parser("craftcheck", help="assess a finished reel against every craft lesson so far; advisory, never blocks, records what to fix next")
    cc.add_argument("video")
    cc.add_argument("--report", help="the build report JSON from faceless.reel.build (act starts, CTA, narration timings)")
    cc.set_defaults(fn=cmd_craftcheck)
    sub.add_parser("products", help="build the spreadsheet products, recalculate them in LibreOffice, check against Python math, write listings").set_defaults(fn=cmd_products)
    pl = sub.add_parser("planner", help="the Daily Planner product: `build` the PDFs, `check` the gauntlet, `ingest <folder>` the owner's pictures, `clean` the handle off them, `inventory`, `cover`, `posters-make` (typeset the studio's twelve wellness posters)")
    pl.add_argument("action", choices=["build", "check", "ingest", "clean", "inventory", "cover", "posters-make"])
    pl.add_argument("folder", nargs="?", help="ingest: the folder with the owner's pictures")
    pl.add_argument("--size", choices=["Letter", "A4", "both"], default="both")
    pl.add_argument("--days", type=int, help="build only the first N days (a quick test)")
    pl.add_argument("--start", type=int, default=1, help="ingest: the day number of the first picture")
    pl.add_argument("--box", help="clean: x0,y0,x1,y1 as fractions of the picture, when the handle is somewhere unusual")
    pl.set_defaults(fn=cmd_planner)
    pn = sub.add_parser("panel", help="put one decision brief to several models through OpenRouter, several runs each, and tally their answers (a person adjudicates)")
    pn.add_argument("brief", help="a text file that tells the models to answer in JSON with a choice")
    pn.add_argument("--models", required=True, help="comma-separated OpenRouter model ids")
    pn.add_argument("--runs", type=int, default=3)
    pn.add_argument("--label")
    pn.set_defaults(fn=cmd_panel)
    sub.add_parser("autoresponder", help="write the 7-day Money Reset email sequence (numbers computed, ready to import)").set_defaults(fn=cmd_autoresponder)
    bk = sub.add_parser("brandkit", help="build a client brand kit (avatar, banner, watermark, share image, favicons, logo, BRAND.md) for the Fiverr service")
    bk.add_argument("name", nargs="?", help="channel name (1-24 characters)")
    bk.add_argument("--tagline", default="")
    bk.add_argument("--palette", default="gold", help="gold | mint | coral | sky | violet | lime")
    bk.add_argument("--niche", default="")
    bk.add_argument("--pills", default="", help="comma list of up to 4 topic words for the banner")
    bk.add_argument("--out", help="output folder")
    bk.add_argument("--samples", action="store_true", help="(re)build the four gallery samples and GIG.md")
    bk.set_defaults(fn=cmd_brandkit)
    qq = sub.add_parser("qa", help="calibrate the semantic QA gates (Clef) on cached images and finished scripts; spends free neurons")
    qq.add_argument("--images", type=int, default=40)
    qq.add_argument("--scripts", type=int, default=30)
    qq.set_defaults(fn=cmd_qa)
    mu = sub.add_parser("music", help="the music library: list tracks, or --build the missing ones (Lyria RealTime, free tier, about 90 s each)")
    mu.add_argument("--build", action="store_true")
    mu.add_argument("--limit", type=int, help="build at most N tracks")
    mu.set_defaults(fn=cmd_music)
    po = sub.add_parser("policy", help="policy watchdog: fetch the watched rule pages and report changes; --record ID FILE saves text fetched another way")
    po.add_argument("--record", nargs=2, metavar=("ID", "FILE"))
    po.set_defaults(fn=cmd_policy)
    va = sub.add_parser("variety", help="sameness audit of the last N videos (YouTube's inauthentic-content risk); writes analytics/variety.md")
    va.add_argument("-n", type=int, default=20)
    va.set_defaults(fn=cmd_variety)
    mx = sub.add_parser("mix", help="offense / defense split of the unused backlog and the daily mix rules (channel/CONTENT-MIX.md)")
    mx.set_defaults(fn=cmd_mix)
    fl = sub.add_parser("flint", help="Flint, the free extra hands (side work only, never the daily path): status | ask TEXT | seeds [-n N] [--pillar P] [--dry-run]")
    fl.add_argument("action", choices=["status", "ask", "seeds"])
    fl.add_argument("rest", nargs="*")
    fl.add_argument("-n", type=int, default=12)
    fl.add_argument("--pillar", default="escape")
    fl.add_argument("--dry-run", action="store_true")
    fl.set_defaults(fn=cmd_flint)
    br = sub.add_parser("brain", help="the Brain: ingest URL --file PATH --method M | check | index | search WORDS | watch | fetch VIDEO_ID --paid | status")
    br.add_argument("action", choices=["ingest", "check", "index", "search", "watch", "fetch", "status"])
    br.add_argument("rest", nargs="*")
    br.add_argument("--file")
    br.add_argument("--method", default="owner", choices=["exa", "owner", "tokconnect", "transcriptx", "muapi"])
    br.add_argument("--speaker")
    br.add_argument("--title")
    br.add_argument("--paid", action="store_true")
    br.set_defaults(fn=cmd_brain)
    pc = sub.add_parser("podcast", help="the weekly audio edition: build [--week YYYY-MM-DD] [--no-music] | status")
    pc.add_argument("action", nargs="?", default="status", choices=["build", "status"])
    pc.add_argument("--week", help="the last day of the week to build (default: yesterday)")
    pc.add_argument("--no-music", action="store_true")
    pc.set_defaults(fn=cmd_podcast)
    cl = sub.add_parser("client", help="draft your reply to a client: client reply --channel fiverr|web3 [--gig studio|brand-kit] \"message\" | --file thread.txt")
    cl.add_argument("action", choices=["reply"])
    cl.add_argument("message", nargs="?", default="")
    cl.add_argument("--channel", default="fiverr", choices=["fiverr", "web3"])
    cl.add_argument("--gig", default="studio", choices=["studio", "brand-kit"])
    cl.add_argument("--file")
    cl.set_defaults(fn=cmd_client)
    fc = sub.add_parser("frontcover", help="portrait front covers (1600x2560) for the products, with the thumbnail, squint and grid checks: build|check|sheet [product]")
    fc.add_argument("action", nargs="?", default="build", choices=["build", "check", "sheet"])
    fc.add_argument("product", nargs="?", default="")
    fc.set_defaults(fn=cmd_frontcover)
    ov = sub.add_parser("overview", help="the command center's projection: real state in, state/overview.json out (reads only)")
    ov.add_argument("--json", action="store_true")
    ov.set_defaults(fn=cmd_overview)
    db = sub.add_parser("dashboard", help="render the command center page into site/command-center/ from a fresh overview")
    db.add_argument("--out", help="another folder to write the page into")
    db.set_defaults(fn=cmd_dashboard)
    sv = sub.add_parser("serve", help="serve the command center to the phone over Wi-Fi or Tailscale (token required; POST /action runs allowlisted commands)")
    sv.add_argument("--host", help="address to bind (default: this machine's LAN address; 127.0.0.1 behind `tailscale serve`)")
    sv.add_argument("--port", type=int, default=8787)
    sv.add_argument("--init-token", action="store_true", help="make QM_DASH_TOKEN once and save it in ~/.config/quiet-money/env (not printed)")
    sv.add_argument("--show-url", action="store_true", help="also print the address with the token in it")
    sv.add_argument("--base-url", help="the address the phone uses when something sits in front (https://<machine>.<tailnet>.ts.net)")
    sv.add_argument("--qr-invert", action="store_true", help="draw the QR code for a light terminal")
    sv.set_defaults(fn=cmd_serve)
    dmp = sub.add_parser("dm", help="the DM desk: draft (default) | log <draft_id> <status> | status. Drafts only; the owner sends by hand")
    dmp.add_argument("action", nargs="?", default="draft", choices=["draft", "log", "status"])
    dmp.add_argument("rest", nargs="*")
    dmp.add_argument("--prospects", help="CSV: handle,name,context,last interaction,segment (drafts then go to a gitignored file)")
    dmp.add_argument("-n", type=int, default=10)
    dmp.add_argument("--handle")
    dmp.add_argument("--notes")
    dmp.set_defaults(fn=cmd_dm)
    mo = sub.add_parser("money", help="the daily money brief: 3 owner actions, today's DMs, follow-ups, what changed -> outbound/brief/<day>.md")
    mo.add_argument("--json", action="store_true")
    mo.set_defaults(fn=cmd_money)
    rc = sub.add_parser("receipts", help="receipts, the only proof of income: summary (default) | add --rail R --gross N [--fee N --product ID --ref ORDER]")
    rc.add_argument("action", nargs="?", default="summary", choices=["summary", "add"])
    rc.add_argument("--rail")
    rc.add_argument("--gross", type=float)
    rc.add_argument("--fee", type=float)
    rc.add_argument("--product")
    rc.add_argument("--ref")
    rc.add_argument("--day")
    rc.add_argument("--note")
    rc.set_defaults(fn=cmd_receipts)
    ca = sub.add_parser("cash", help="the money desk: every revenue rail, its state, and your next 30 minutes ranked by how soon it pays (reads only)")
    ca.add_argument("--json", action="store_true")
    ca.set_defaults(fn=cmd_cash)
    ss = sub.add_parser("site-stats", help="what the website did (PostHog, cookieless): pageviews, calculator uses, shop clicks [--days 7]")
    ss.add_argument("--days", type=int, default=7)
    ss.set_defaults(fn=cmd_site_stats)
    ed = sub.add_parser("edition", help="second-language edition of a passed Short (same pictures and voice; local pack, never posted to the "
                                        "English channel): edition JOB_ID --lang es|pt | edition --day D [--max 5] | edition status")
    ed.add_argument("job", nargs="?", default="")
    ed.add_argument("--lang", default="es", choices=["es", "pt"])
    ed.add_argument("--day")
    ed.add_argument("--max", type=int, default=5)
    ed.set_defaults(fn=cmd_edition)
    yp = sub.add_parser("ypp", help="the road to the YouTube Partner Program: progress per tier, pace, estimated dates (--pull records a snapshot)")
    yp.add_argument("--pull", action="store_true")
    yp.add_argument("--json", action="store_true")
    yp.set_defaults(fn=cmd_ypp)
    co = sub.add_parser("collab", help="collaboration notes for small finance podcasts, drafted for the owner to send: "
                                       "run [--limit 5] | status | show SLUG | outcome SLUG sent|replied|declined|collab|no_reply")
    co.add_argument("action", nargs="?", default="status", choices=["run", "status", "show", "outcome"])
    co.add_argument("slug", nargs="?", default="")
    co.add_argument("event", nargs="?", default="")
    co.add_argument("--limit", type=int, default=None)
    co.set_defaults(fn=cmd_collab)
    cs = sub.add_parser("concepts", help="studio mode (Fiverr): a brief becomes a sheet of 6-12 concept directions: "
                                         "concepts \"<brief>\" --kind logo|character|art [--n 8] [--client NAME] | --samples")
    cs.add_argument("brief", nargs="?", default="")
    cs.add_argument("--kind", default="logo", choices=["logo", "character", "art"])
    cs.add_argument("--n", type=int, default=8)
    cs.add_argument("--client", default="")
    cs.add_argument("--samples", action="store_true", help="rebuild the gig gallery sheets")
    cs.add_argument("--hq", action="store_true", help="paid tiers: draw with Muapi first (about half a cent a picture, under its daily cap)")
    cs.set_defaults(fn=cmd_concepts)
    lf = sub.add_parser("longform", help="the weekly 16:9 episode (Money Rules Weekly): build [--week YYYY-MM-DD] [--max 7] [--no-music] | "
                                         "post [--week D] [--apply] [--at ISO] (builds if needed, uploads once per week) | status")
    lf.add_argument("action", nargs="?", default="status", choices=["build", "post", "status"])
    lf.add_argument("--apply", action="store_true", help="post: really upload (dry run without it)")
    lf.add_argument("--at", help="post: schedule it public at this UTC time (2026-10-25T14:00:00Z); default public now")
    lf.add_argument("--week", help="the last day of the week to build (default: yesterday)")
    lf.add_argument("--max", type=int, default=7, help="most stories in the episode")
    lf.add_argument("--no-music", action="store_true")
    lf.set_defaults(fn=cmd_longform)
    hqp = sub.add_parser("hq", help="one snapshot of the whole business for the HQ dashboard (reads only); --json for the document it reads")
    hqp.add_argument("--json", action="store_true")
    hqp.add_argument("--out", help="also write the JSON snapshot to this path")
    hqp.set_defaults(fn=cmd_hq)
    ob = sub.add_parser("outbound", help="service desk: run (the daily client hunt) | status | candidates | review | lead <slug> | package <slug> | outcome <slug> <event>")
    ob.add_argument("action", choices=["run", "status", "candidates", "review", "lead", "package", "outcome", "queue", "next", "reject", "promote"])
    ob.add_argument("rest", nargs="*")
    ob.add_argument("--candidates", type=int, help="how many projects to screen")
    ob.add_argument("--cards", type=int, help="how many lead cards to research")
    ob.add_argument("--packages", type=int, help="how many outreach packages to queue")
    ob.add_argument("--limit", type=int, default=40, help="queue: how many rows to show")
    ob.set_defaults(fn=cmd_outbound)
    mk = sub.add_parser("marketing", help="the weekly marketing brief (reads only; writes analytics/brief-<day>.md) | done <U01> | start <X1> | result <X1> won|killed [note]")
    mk.add_argument("action", nargs="?", default="brief", choices=["brief", "done", "start", "result"])
    mk.add_argument("rest", nargs="*")
    mk.set_defaults(fn=cmd_marketing)
    me = sub.add_parser("metrics", help="--pull reads back what the last 14 days of videos earned (48-hour and 7-day snapshots, read-only); --csv exports the snapshots; bare shows median 48-hour views by pillar")
    me.add_argument("--pull", action="store_true")
    me.add_argument("--csv", action="store_true")
    me.set_defaults(fn=cmd_metrics)
    mo = sub.add_parser("monid", help="Monid desk (pay-per-use data endpoints): find <words> | inspect <provider> <endpoint> | run <provider> <endpoint> --input JSON [--yes] | result <id> | balance")
    mo.add_argument("action", choices=["find", "inspect", "run", "result", "balance"])
    mo.add_argument("rest", nargs="*")
    mo.add_argument("--input", help="JSON body for run")
    mo.add_argument("--results", type=int, help="how many results a per-result endpoint may return (sets the worst-case price)")
    mo.add_argument("--max-usd", type=float, dest="max_usd", help="raise the per-call limit for this call")
    mo.add_argument("--limit", type=int, default=8)
    mo.add_argument("--label", help="name for the saved result")
    mo.add_argument("--yes", action="store_true", help="actually run and spend")
    mo.set_defaults(fn=cmd_monid)
    mp = sub.add_parser("muapi", help="Muapi desk: catalog | find <words> | inspect <model> | estimate <model> | run <model> [--yes] | result <id> | balance | snapshot | doctor")
    mp.add_argument("action")
    mp.add_argument("rest", nargs="*")
    mp.add_argument("--set", action="append", metavar="KEY=VALUE", help="a request field; a local image or video path is uploaded for you")
    mp.add_argument("--json", help="a JSON file with the request fields")
    mp.add_argument("--out", help="folder for downloaded results (default production/cache/muapi)")
    mp.add_argument("--yes", action="store_true", help="actually spend (run is a dry run without it)")
    mp.add_argument("--max-usd", type=float, help="raise the per-call limit for this one call")
    mp.add_argument("--category")
    mp.add_argument("--family")
    mp.add_argument("--label")
    mp.add_argument("--limit", type=int, default=15)
    mp.add_argument("--refresh", action="store_true")
    mp.set_defaults(fn=cmd_muapi)
    pz = sub.add_parser("pause", help="kill switch: `pause <reason>` stops paid calls and publishing, `pause --resume` continues, bare `pause` shows the state")
    pz.add_argument("reason", nargs="*")
    pz.add_argument("--resume", action="store_true")
    pz.set_defaults(fn=cmd_pause)
    sub.add_parser("context", help="check CLAUDE.md routing, the workspace CONTEXT.md files and the skills still agree (reads only)").set_defaults(fn=cmd_context)
    sub.add_parser("skills", help="lint every skill (format rules from Anthropic's skill guide, plus: every command and file a skill names must exist)").set_defaults(fn=cmd_skills)
    ls = sub.add_parser("listing", help="Etsy and Gumroad listing packs: `listing build [product|all]` makes images, video, copy and a checklist; `listing check` runs the listing gauntlet")
    ls.add_argument("action", choices=["build", "check"])
    ls.add_argument("product", nargs="?", default="all")
    ls.add_argument("--no-video", action="store_true")
    ls.set_defaults(fn=cmd_listing)
    et = sub.add_parser("etsy", help="the Etsy rail: `etsy status`, `etsy auth` (one-time login), `etsy plan`, `etsy draft --yes` (inactive draft, never live)")
    et.add_argument("action", choices=["status", "auth", "plan", "draft"])
    et.add_argument("product", nargs="?")
    et.add_argument("--code")
    et.add_argument("--state")
    et.add_argument("--yes", action="store_true")
    et.set_defaults(fn=cmd_etsy)
    sh = sub.add_parser("shop", help="storefronts: `shop status` (what is connected, the owner's next step), `shop plan`, `shop push --yes` (DRAFT products on Gumroad, never published), `shop sales`")
    sh.add_argument("action", choices=["status", "plan", "push", "draft", "publish", "sales", "sync-urls", "refresh"])
    sh.add_argument("--rail", choices=["gumroad", "etsy"])
    sh.add_argument("product", nargs="?", default="all")
    sh.add_argument("--yes", action="store_true")
    sh.add_argument("--days", type=int, default=30)
    sh.set_defaults(fn=cmd_shop)
    ych = sub.add_parser("yt-channel", help="the YouTube channel page as code: description, keywords, banner, series playlists (`--apply` makes the live channel match studio.toml)")
    ych.add_argument("--apply", action="store_true")
    ych.set_defaults(fn=cmd_yt_channel)
    yv = sub.add_parser("yt-verify", help="read back every video scheduled on YouTube in the last 14 days: still there, processed, public on time (exit 2 on any problem); prints views and likes")
    yv.set_defaults(fn=cmd_yt_verify)
    yc = sub.add_parser("yt-comments", help="post the first comment on YouTube videos that have gone public (YouTube takes none while a video is scheduled)")
    yc.set_defaults(fn=cmd_yt_comments)
    ky = sub.add_parser("keys", help="which key of each service works and what is left on it (free, read-only; values are never printed)")
    ky.add_argument("service", nargs="?", default=None)
    ky.add_argument("--json", action="store_true")
    ky.set_defaults(fn=cmd_keys)
    sg = sub.add_parser("songs", help="the song desk: 3 original songs a day as Suno style prompts, lyrics and cover-image prompts (`songs status`, `--day D`, `--force`)")
    sg.add_argument("action", nargs="?", default="make", choices=["make", "status"])
    sg.add_argument("--day", default=None)
    sg.add_argument("--force", action="store_true")
    sg.set_defaults(fn=cmd_songs)
    sv = sub.add_parser("songvideo", help="a song and a picture become a 16:9 music video (1920x1080; --portrait for 1080x1920) (grade, bloom, pan, particles, grain, waveform, wordmark): `songvideo IMAGE AUDIO TITLE OUT.mp4 [--draft]`, `--poster IMAGE TITLE OUT.jpg`")
    sv.add_argument("args", nargs="+")
    sv.add_argument("--poster", action="store_true")
    sv.add_argument("--draft", action="store_true")
    sv.add_argument("--portrait", action="store_true", help="1080x1920 for Shorts and Reels (default is 16:9, 1920x1080)")
    sv.add_argument("--grade", default="deep", choices=["dusk", "warm", "deep"])
    sv.add_argument("--focus", type=float, default=0.5)
    sv.add_argument("--pan-from", type=float, default=0.0)
    sv.add_argument("--pan-to", type=float, default=1.0)
    sv.set_defaults(fn=cmd_songvideo)
    ph = sub.add_parser("phone", help="jobs for the owner's own phone (skill faceless-phone): `phone status|queue [--stage] [--flow F|--vibe SLUG]|stage|next [--fetch] [--push]|done ID posted|made|drafted|held|failed [--ai-label yes|no]|pull ID|inbound ID FILES|collect|approve ID|requeue ID|park|reply THREAD --draft F|heartbeat DEVICE [--unreachable]`")
    ph.add_argument("args", nargs="*"); ph.add_argument("--day"); ph.add_argument("--flow"); ph.add_argument("--vibe"); ph.add_argument("--stage", action="store_true")
    ph.add_argument("--no-push", action="store_true"); ph.add_argument("--no-fiverr", action="store_true"); ph.add_argument("--fetch", action="store_true"); ph.add_argument("--push", action="store_true")
    ph.add_argument("--url"); ph.add_argument("--note"); ph.add_argument("--ai-label", choices=("yes", "no")); ph.add_argument("--draft"); ph.add_argument("--unreachable", action="store_true")
    ph.set_defaults(fn=cmd_phone)
    cm = sub.add_parser("comics", help="the funny picture-post series (five a day, for the channel's Posts tab): `comics [--day D] [--n 5] [--reference IMG] [--theme T]`")
    cm.add_argument("--day"); cm.add_argument("--n", type=int, default=5); cm.add_argument("--reference"); cm.add_argument("--theme")
    cm.set_defaults(fn=cmd_comics)
    sp = sub.add_parser("songpost", help="YouTube copy for a song (SEO, AEO, GEO, one tracked link, AI disclosure): `songpost --day D` writes POST.md for each pack, `songpost PACK_DIR VIDEO [--at ISO] [--apply]` uploads only with --apply")
    sp.add_argument("args", nargs="*")
    sp.add_argument("--day", default=None)
    sp.add_argument("--at", default=None, help="UTC time to go public, e.g. 2026-10-13T15:30:00Z")
    sp.add_argument("--apply", action="store_true")
    sp.set_defaults(fn=cmd_songpost)
    of = sub.add_parser("offer", help="the call to action on every video: coverage and profile links, `--batch [today|DAY]` writes missing packs and ledger rows, `check TEXT` runs the claim check, `mark VIDEO pinned`")
    of.add_argument("action", nargs="?", default="status", choices=["status", "check", "mark"])
    of.add_argument("args", nargs="*")
    of.add_argument("--batch", nargs="?", const="today", default=None, metavar="DAY")
    of.set_defaults(fn=cmd_offer)
    ds = sub.add_parser("distribute", help="distribution rails: posting, profile links, offers, email list, products, measurement, with each one's state and the owner's next step; `--live` also checks the hub page is published")
    ds.add_argument("--live", action="store_true")
    ds.add_argument("--json", action="store_true")
    ds.set_defaults(fn=cmd_distribute)
    pf = sub.add_parser("preflight", help="can today's run succeed? traffic lights for tools, keys, spend, kill switch, disk, state, freshness, skills, leaked secrets")
    pf.add_argument("--strict", action="store_true", help="exit 2 when something only warns")
    pf.add_argument("--offline", action="store_true", help="skip the wallet call")
    pf.add_argument("--json", action="store_true")
    pf.set_defaults(fn=cmd_preflight)
    it = sub.add_parser("intake", help="look at outside tools safely (repos, npm/PyPI packages, install lines): metadata + red flags + a verdict box; nothing is cloned, installed or run")
    it.add_argument("items", nargs="*", help="GitHub URLs, install lines such as 'npx tool', 'pip install tool', or other links (listed, not fetched)")
    it.add_argument("--out", help="folder for the dossiers (default repo-farm/intake/<day>)")
    it.add_argument("--apply", metavar="FOLDER", help="record FOLDER/verdicts.json into its dossiers (ticks the box, adds the decision) and write decisions.md")
    it.set_defaults(fn=cmd_intake)
    ci = sub.add_parser("ci", help="run CI as GitHub sees it (clean export, no keys, runner tools only) before you push")
    ci.add_argument("--only", choices=["tests", "skills", "imports", "site"], help="run one step")
    ci.add_argument("--keep", action="store_true", help="keep the exported folder even when everything passes")
    ci.set_defaults(fn=cmd_ci)
    wd = sub.add_parser("watchdog", help="dead-man's switch: is the operation alive? reads only the repo (the scheduled workflow opens an issue when it is not)")
    wd.add_argument("--out", help="write the findings as Markdown to this file")
    wd.add_argument("--json", action="store_true")
    wd.add_argument("--fail-on", choices=["critical", "warn"])
    wd.set_defaults(fn=cmd_watchdog)
    sub.add_parser("forecast", help="the math: next batch cost, monthly cost, and assumption-labeled revenue ladder").set_defaults(fn=cmd_forecast)
    me = sub.add_parser("memory", help="search everything we've made (scripts, outcomes, failed gates)")
    me.add_argument("query", nargs="*")
    me.add_argument("--pillar")
    me.add_argument("--status", help="published | held | failed | packaged")
    me.add_argument("-n", type=int, default=5)
    me.add_argument("--rebuild", action="store_true", help="re-index first (automatic if no index yet)")
    me.set_defaults(fn=cmd_memory)
    kw = sub.add_parser("keywords", help="YouTube search demand for a topic or title (free autocomplete)")
    kw.add_argument("text", nargs="*", help="topic or title to check")
    kw.add_argument("--backlog", type=int, default=0, help="score the next N unused backlog topics instead")
    kw.set_defaults(fn=cmd_keywords)
    i = sub.add_parser("ideas", help="pull/generate the next topic for a pillar")
    i.add_argument("--pillar", required=True)
    i.add_argument("--n", type=int, default=1)
    i.set_defaults(fn=cmd_ideas)
    cc = sub.add_parser("caption-check", help="measure caption drift against the speech in a finished video (hand-built ones too)")
    cc.add_argument("media")
    cc.add_argument("ass")
    cc.add_argument("--max", type=float, default=0.35)
    cc.set_defaults(fn=cmd_caption_check)
    g = sub.add_parser("gauntlet", help="re-run all gates on a finished job")
    g.add_argument("job")
    g.add_argument("--no-judge", action="store_true")
    g.set_defaults(fn=cmd_gauntlet)
    ho = sub.add_parser("host", help="the recurring host (one face, one voice, once a week): status | voice | character | line | clip | anchor")
    ho.add_argument("action", choices=["status", "voice", "character", "line", "clip", "anchor"])
    ho.add_argument("text", nargs="?", help="clip: the spoken line (default: the decision layer's pick); anchor: the video to take the voice from")
    ho.add_argument("--apply", action="store_true", help="clip: actually generate (spends money)")
    ho.add_argument("--force", action="store_true", help="voice: make a new profile even if one exists")
    ho.add_argument("--max-usd", type=float, default=2.5)
    ho.set_defaults(fn=cmd_host)
    pbl = sub.add_parser("post-backlog", help="schedule made, passed videos that never reached YouTube on today's remaining slots (dry run unless --apply)")
    pbl.add_argument("--n", type=int, default=5)
    pbl.add_argument("--apply", action="store_true")
    pbl.set_defaults(fn=cmd_post_backlog)
    rt = sub.add_parser("retry", help="pick one failed, held or unfinished video job up again (packages; never uploads)")
    rt.add_argument("job")
    rt.add_argument("--no-judge", action="store_true")
    rt.add_argument("--skip-preflight", action="store_true", help="start even if the machine cannot finish a video (not recommended)")
    rt.set_defaults(fn=cmd_retry)
    cw = sub.add_parser("crew", help="mission control: `crew board | plan | dispatch <mission> | report <mission> done|blocked \"note\" | ask <job-tag> \"request\"`")
    cw.add_argument("rest", nargs=argparse.REMAINDER)
    cw.set_defaults(fn=cmd_crew)
    xp = sub.add_parser("x", help="the X desk: `x` (a draft per finished video -> outbound/x/), `x status`, `x log <job> posted --url U`. Never posts")
    xp.add_argument("rest", nargs=argparse.REMAINDER)
    xp.set_defaults(fn=cmd_x)
    ag = sub.add_parser("agent", help="the team board: `agent beat <agent> <status> --task ...` (every agent reports here), `agent board`, `agent gauges`")
    ag.add_argument("rest", nargs=argparse.REMAINDER)
    ag.set_defaults(fn=cmd_agent)
    spk = sub.add_parser("speak", help="the command center reads out loud in Quinton's voice: `speak summary|next` (Fish Audio, cached; the key stays here)")
    spk.add_argument("what", nargs="?", default="summary", choices=["summary", "next"])
    spk.set_defaults(fn=cmd_speak)
    ins = sub.add_parser("instruments", help="the instrument panel: `instruments` (reading) | `--json` (the snapshot) | `--for <agent>` (an agent's pre-flight) | `--probe` (check keys)")
    ins.add_argument("--json", action="store_true")
    ins.add_argument("--for", dest="agent")
    ins.add_argument("--probe", action="store_true")
    ins.add_argument("--fast", action="store_true")
    ins.set_defaults(fn=cmd_instruments)
    pr = sub.add_parser("prospect", help="the prospect machine: `prospect` (collect, sort, draft through the DM desk) | `status` | `add --handle @x --text \"...\"`. Never contacts anyone")
    pr.add_argument("rest", nargs=argparse.REMAINDER)
    pr.set_defaults(fn=cmd_prospect)
    tb = sub.add_parser("toolbox", help="find a reviewed tool in the local Awesome REA catalog: `toolbox find \"need\" [--target app]` | `show <id>` | `sync` | `status`")
    tb.add_argument("rest", nargs=argparse.REMAINDER)
    tb.set_defaults(fn=cmd_toolbox)
    pb = sub.add_parser("publish", help="(re)publish a packaged job")
    pb.add_argument("job")
    pb.add_argument("--force", action="store_true", help="publish even though the gauntlet did not pass (human-reviewed)")
    pb.set_defaults(fn=cmd_publish)
    cp = sub.add_parser("composio", help="connected apps via Composio: status | connect <toolkit> | call <TOOL_SLUG>")
    cp.add_argument("action", choices=["status", "connect", "call"])
    cp.add_argument("target", nargs="?", help="toolkit slug (connect) or tool slug (call)")
    cp.add_argument("--args", help="JSON arguments for call")
    cp.add_argument("--wait", action="store_true", help="block until the connect link is completed")
    cp.add_argument("--max-chars", type=int, default=4000)
    cp.set_defaults(fn=cmd_composio)
    sub.add_parser("brand", help="(re)generate the brand kit in channel/brand-kit").set_defaults(fn=cmd_brand)
    ae = sub.add_parser("aeo", help="probe AI answer engines: are we recommended/cited? (writes analytics/aeo.jsonl)")
    ae.add_argument("--engines", help="comma list from gpt,claude,gemini,perplexity")
    ae.set_defaults(fn=cmd_aeo)
    st = sub.add_parser("site", help="Money Rules Library website: build | indexnow")
    st.add_argument("action", choices=["build", "indexnow"])
    st.set_defaults(fn=cmd_site)
    args = p.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
