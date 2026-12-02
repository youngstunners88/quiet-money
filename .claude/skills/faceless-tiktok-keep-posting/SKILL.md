---
name: faceless-tiktok-keep-posting
description: Post the owner's TikTok videos to the end without stopping to ask, while keeping out the content that got videos removed. Use when the owner says post, post them all, post the videos, keep posting, or run the phone for TikTok, and before writing any script that will go to TikTok.
metadata:
  author: quiet-money
  version: 1.0.0
  code: faceless/ttpolicy.py
---

# Keep posting, without earning strikes

## Why
On 2026-12-02 the account showed 8 removed videos since 2026-10-27 and TikTok warned that 3 more similar strikes could ban it. Nearly all were about income, ownership,
quitting a job or a business payout. TikTok names no rule, so the pattern is an inference. No check can promise a video stays up.

## Standing orders (owner, 2026-12-02)
1. "Post" means post. Do not ask whether to go on, and do not wait a day on your own initiative.
2. A video that fails the check is **rewritten, re-rendered and posted**. It is not a reason to stop, and the failed version is never posted.
3. Render in the background and post each video as it is ready. Start the next one without waiting for the owner.
4. Say a risk once, in one line, then carry on. Report at the end: what went up, what was rewritten, what could not go.
5. This does not cover appeals, deleting posts, spending money or typing a password. Those stay with the owner.

## Videos that already exist
When the owner says to post videos that are already made, post those. Do not re-render or swap them for rewrites. Change only the caption (no paid-product line, five hashtags
at most), post **one at a time**, wait about four minutes after each, look at the profile, and stop at the first new removal. If the risk is serious, say it in one line as you start.
This overrides rules 2 and 3 above.

## The only reasons to stop
- A **new** removal, strike or warning (Inbox -> System notifications). Stop all posting and tell the owner once.
- A login, captcha, payment or permission screen, or the phone is gone.
- The **AI-generated content** switch cannot be found or does not turn on.

## Content rules
Check script and caption: `python -m faceless.ttpolicy script.json caption.txt` (exit 1 = rewrite). It reads the hook, spoken lines, on-screen text and caption.
- Never: earnings figures or promises, passive income, royalties or rent as a way to get paid, "true wealth", ownership as the way out of a job,
  quitting a job, tax "strategies" or write-off claims, "they hide", guaranteed anything.
- Never an unsourced or unnamed true story. No source, no video.
- Safe shape: budgeting, spending habits, fees, "what to check before you sign". Simple arithmetic on the viewer's own money, no investment returns.
- No paid-product line and no "link in bio" on a rewrite. Use pillar `psychology` (pillar `math` prints "THE MATH THEY HIDE" on its cards).
- At most five hashtags. A changed caption does not fix a risky spoken line: change the script and render again. Never re-upload a removed file.

## Steps
1. Look at Account status once before the batch.
2. Check every video. Rewrite the failures into `script-lab/fixed/` and render:
   `python -m faceless make --pillar psychology --script script-lab/fixed/X.json --voice edge --no-judge --no-publish`.
3. Look at frames of each render (cut-off text, wrong headers).
4. Per video: `tools/tt-phone-flow.py DAY NAME prep`, `open`, `fill` (`TT_NO_PROMO=1` when nothing of ours is promoted). Never let a script press Post unchecked:
   screenshot first and check the cover, the exact caption and the AI switch. TikTok changes its screens; if a step lands somewhere unexpected, look before tapping.
5. Tap Post, wait for the upload, record `python -m faceless phone done ID posted --ai-label yes`, then check the profile for a violation badge.
6. A new removal: add what it said to `LEXICON` in `faceless/ttpolicy.py` with a test.
