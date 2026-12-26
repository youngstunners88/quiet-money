---
name: faceless-tiktok-repost
description: Give TikTok posts that almost nobody was shown (under 10 views) a second run on a different weekday, once each, from the full-quality original. Use when the owner says repost, repost the low-view or dead videos, give old videos another chance, or asks which posts got no views, and to fill spare posting slots.
metadata:
  author: quiet-money
  version: 1.0.0
  code: tools/tt_repost.py
---

# Second run for posts nobody saw

## Why
Owner, 2026-12-24: "the ones that have less than 10 views you need to repost them. I have found that they sometimes shine on different days." The numbers fit: of 362 posts,
63 had under 10 views, 9 had 10 to 69, and 290 had 70 or more. A post is either shown to people or it is not, so a low count says little about the video itself.

## Rules
1. **Under 10 views, at least 3 days old, once.** A post gets one second run, ever. If that fails too, the idea needs a new video, not a third upload.
2. **A different weekday** from the first run. `next` enforces it. Move the hour too when there is a choice.
3. **Never a post TikTok removed**, nor one with the same theme. Removed posts are not public, so `scan` cannot list them; do not add one by hand.
4. **The words are checked again.** Old posts were made before the 2026-12-02 removals. `hear` transcribes each one and lints it. A flagged one is on hold until someone
   reads what it says. Risky spoken line: hold it, or make a new video. A new caption never fixes a spoken line.
5. **Best file.** The original, found by length and picture. TikTok's own copy is only 576 pixels wide: use it only when there is no original, and say so.
6. **Fresh caption**: no "link in bio", no paid product, no side hustle, five hashtags at most, no broken words. AI-generated label ON.
7. **It shares the daily cap** (`studio.toml`, five a day) and the four-minute gap. New work goes first; reposts fill what is left. Two or three a day, not a wall of them.
8. **Leave the first post up.** Deleting is the owner's call.
9. Out-of-date news, one-off events and other people's contact details are not reposted.
10. A new removal, strike or warning stops all reposts. Tell the owner.

## Steps
```bash
R=".venv/bin/python tools/tt_repost.py"
$R scan            # list the channel, queue what is under 10 views (state/repost/queue.json)
$R fetch           # download each one, find the original
$R hear            # transcribe and lint
$R ready ID [--caption FILE]     # cleared after reading title, words and caption
$R hold ID "why"                 # never
$R next 5          # what can go today
$R stage ID        # prepares file and caption, prints the exact post command
```
1. Run the command `stage` prints. It stops before Post. For a video that stops at the preview, tap Next twice and rerun it with `--page-only --hold`.
2. Look at the screen: @quiet.money28, right cover, whole caption, AI label on, public. Tap Post (a carousel: same command with `--confirm`).
3. Check the profile for a violation badge, then `$R done ID`.
4. Three days later `$R report` compares first and second run and averages by weekday. When a weekday has ten or more reposts behind it, put new posts there too.

`fetch` needs `yt-dlp`; `hear` uses the local Whisper in `~/tools/voice-assistant`. Both are free and run on this computer.
