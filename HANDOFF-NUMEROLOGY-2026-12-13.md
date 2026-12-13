# Hand-off: the numerology package, 10 videos (written 2026-12-13)

**Paste everything below the line into Claude Code on the owner's computer, in the quiet-money checkout.**

---

You are taking over production of ten Quiet Money videos written in a cloud session on 2026-12-13. The scripts, the image prompts, the voice-over text and reference voice takes, and the research for every claim are already in the repo. Your job: make the stills, build each video, gauntlet it, and pack it for TikTok. Read `CLAUDE.md` first: rules 1 to 18 bind you. Rule 18 applies: **TikTok only, never YouTube.**

## Read first (in this order)
1. `production/flow-pack/numerology-10-2026-12-13.md`: the pack. Order, the rules, and per video the three hook options, the money takeaway, the full voice-over, and one image prompt per beat.
2. `channel/research/numerology-10-2026-12-13.md`: every fact with its source, and the list of items to re-check locally.
3. The scripts: `script-lab/fixed/num-01.json` to `num-10.json` (each with a `.caption.txt`).
4. The reference voice takes: `production/voice/numerology-2026-12-13/num-NN.mp3` with `num-NN.words.json` (word timings) and `num-NN.txt`.
5. Skills: `faceless-flow-stills` (the Flow lanes), `faceless-tiktok-policy` (caption and picture checks), `faceless-tiktok-keep-posting`, `faceless-gauntlet`.

## What changed from the Google Doc, and why (do not undo without the owner)
- Videos 6 to 10 were replaced with new topics: the 1933 gold order, the 1920 Ponzi promise, rent-to-own arithmetic, the coin-counter fee, Franklin's 1748 "credit is money".
- Videos 1 to 5 keep their topics but make only true claims. The doc asked for numerology and zodiac material presented as cause, with no caveats. Rule 1 and rule 2 forbid that. If the owner wants the original framing, that is a decision for the owner, not for the build.
- No script states a figure the research brief does not source.

## Steps
1. `git pull`. Run `python -m faceless preflight` (can today's run succeed?) and `python -m faceless status`.
2. For each video `num-01` to `num-10`, in order (videos 1 to 3 stay sequential):
   a. Build it: `python -m faceless make --pillar <pillar> --script script-lab/fixed/num-NN.json`. The pillar is in the JSON (`myth`, `story`, `math`, `psychology`, `playbook`).
   b. The engine makes its own voice-over from the `say` lines through its voice chain (Edge first). The MP3 in `production/voice/` is the reference take for listening; do not swap the engine's voice without the owner's say-so.
   c. For a hand-built video, run `python -m faceless caption-check <video> <captions.ass>`. It is required.
   d. Generate the stills on Google Flow, one per beat, from the image prompts in the pack (`faceless-flow-stills`). Keep the look: `cinematic vintage film still, 35mm Kodak Portra grain, warm amber and teal grade, shallow depth of field, moody natural light`.
   e. Re-run the gates: `python -m faceless gauntlet <job_id>`. A video needs a score of 80 or more and no hard-gate failure. Otherwise it is held for review, never shipped.
3. Packaging: TikTok only. Use the caption in each `.caption.txt`. Each description already carries the education line and the AI label. The engine adds the one offer link on every video; never remove it (rule 13).
4. Do not upload, schedule or retry anything on YouTube (rule 18).
5. If a video fails, `python -m faceless retry <job_id>` packages it again; it never uploads.

## Checks before you post anything (non-negotiable)
- No real person is shown by face (rule 3). The Forer students, the founders and the Ponzi investors are objects, hands and rooms only. If a Flow still shows a face, re-make that beat.
- The AI disclosure label is on (rule 4).
- The description keeps "Education only, not financial or investment advice" (rule 2).
- Re-check the items listed at the end of `channel/research/numerology-10-2026-12-13.md` before the video goes out.

## Report back
Reply with a table: job id, score, held or passed, and for any held video the one reason. Do not claim a video is ready until its gauntlet has passed.
