---
name: faceless-shadow-batch
description: Make a batch of 10 new Shorts with NO Muapi: check every topic against the whole archive first, research and verify the numbers, write the scripts and the image prompts, record the voiceovers with the free Edge voice, queue the pictures for Google Flow on the owner's phone (Non-Stop), and leave one handoff file that Claude Code on the desktop follows to finish the videos. Use when the owner says next ten videos, Shadow Finance, make the prompts and voiceovers for desktop, or "do not use Muapi".
metadata:
  author: quiet-money
  version: 1.0.0
  first-run: 2026-12-04 (Shadow Finance, slots 31-40)
---

# Ten Shorts, no Muapi: write here, picture on the phone, finish on the desktop

Load `quiet-money-non-stop` first and obey it: keep two streams moving, never idle while work remains, close one phone job and start the next.

## Hard rules (the owner was angry about each of these)
1. **Muapi is removed completely** (CLAUDE.md rule 19; code-enforced by `providers.http()` and `tests/test_no_muapi.py`). Never use it for pictures, judging or anything else in this batch (owner, 2026-12-04: "we are not using muapi"). `studio.toml` has it out of `[images] chain` and `[qa] fallback_judge = false`; do not add it back. Never run `make` for a batch (it renders with the image chain). Never run `finish --allow-missing` (it pays for missing stills). Pictures come from Flow only.
2. **No repeats.** Before choosing topics list every past title (`script-lab/final/*.json` titles, `python -m faceless memory "<words>"`) and drop any topic the channel has made. The first Shadow Finance draft repeated seven old videos (1% fee, 401k match, inflation, mortgage, card rewards, rule of 72, asset vs liability) and was thrown out.
3. **Every number true, from a source.** Search the web (Exa, TinyFish, WebSearch) for each figure, write a brief in `channel/research/` (rule 8: facts about real people only from a brief), and say "about", "reported" or "United's own estimate" where the source does. Never claim a figure that was not found; say so in the brief instead.
4. Education, never advice; no real face (silhouettes, hands, objects, places); AI label on; no guru words; TikTok wording lint (`faceless/ttpolicy.py`) clean.
5. Spend check at the end: `python -m faceless status` and the ledger line for `muapi` must read zero for the batch.

## The steps (run the streams in parallel)
1. **Topics + research** (stream: script). Ten topics, each an "uncomfortable truth" ending on a named teaser for the next part; the last one points to the next season. Mix pillars (math, story, myth, playbook, psychology, escape).
2. **Scripts**: JSON per `script-lab/CONTEXT.md`, saved as `script-lab/final/_seed-<series>-NN-<slug>.json`. 175-200 spoken words, 10-14 beats, every beat a concrete `visual` (hard single light, deep shadow, no faces, no text), callouts under four words. Lint: `ttpolicy.scan`.
3. **Voiceovers** (stream: render): `PYTHONPATH=. python3 tools/stage_voiced.py voice <plan.json> <slot>` records through the engine's free Edge voice (house voice AndrewMultilingual) and leaves each job at `voiced`. Reference mp3s with word timings sit in `production/voiceovers/<series>/` (the house rate is fast; pace is fitted so each lands at 61-72 s).
4. **Plan the stills**: `PYTHONPATH=. python3 tools/flow_stills_plan.py channel/flow/stills/plan-<name>.json script:pillar:slot ...` (job ids carry the UTC day; the titles feed the ids, so re-run the plan after any title change).
5. **Phone queue** (stream: Flow): convert the plan to rows `{name, prompt, dest, aspect "9:16"}` and `python -m faceless phone queue --day <label> --no-fiverr --flow rows.json`. Use its own day label so the jobs do not wait behind the old backlog; the phone's cap is 30 `flow_image` a day (`[phone] max_per_day.flow_image`), so 114 pictures take four days unless the owner raises it. The desktop runs `python -m faceless phone next --day <label> --push`, follows `faceless-phone` recipes (Flow app, Image, 9:16, x1, 0 credits), `phone done ID made`, then `phone pull`/`collect` puts each file at its `dest` under `production/cache/flow/<day>/<job>/beatNN.jpg`.
6. **Handoff file** at the repo root (`<SERIES>-HANDOFF.md`) so the desktop finds everything: the order of work, the exact commands, every video's job id, slot, voiceover file, picture folder and prompt file, and the rules above. Add a row to the CLAUDE.md routing table.
7. **Finish on the desktop** (never here): `python tools/stage_voiced.py finish <plan.json> <slot>` once a video's pictures are on disk (it refuses a video with stills missing). Look at the contact sheet (`tools/stills_sheet.py`) before posting; then pack and queue TikTok through the phone lane (rule 18: TikTok only).

## Known false alarms (from the 2026-12-04 run)
- Gauntlet `originality` can fire at ~0.75 on a script's own saved copy: compare with `ideate.history_texts()` before believing it.
- `platform_wording` can flag "free Money" in the auto-added offer line; the line stays (rule 13), fix the pack text not the offer.
- `first_frame_visible`: a near-black first still kills the hook; lift it (gamma 0.5) or regenerate.

## What went wrong the first time (so it does not happen again)
Ten videos were rendered with `faceless make`, whose image chain called Muapi ($0.37, 52 pictures, plus $0.0002 judge calls) before it was caught. They were deleted. A render is a desktop job after the pictures exist, not a cloud shortcut.
