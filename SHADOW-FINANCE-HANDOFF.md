# SHADOW FINANCE: START HERE (desktop Claude Code)

**Read first:** `.claude/skills/quiet-money-non-stop/NON_STOP_OPS.md` (never idle, two streams always) and `.claude/skills/faceless-shadow-batch/SKILL.md` (this batch's rules).

## The rules in one breath
- **NO MUAPI.** Not for pictures, not for judging. Pictures come from Google Flow on the phone (0 credits). Never run `faceless make` for these, never `finish --allow-missing`.
- Education only, no real faces, AI label on, TikTok only (rule 18). Every video ends on a teaser for the next part.
- Ten new topics, none made before (checked against 340 past scripts).

## What is already done (in git)
- 10 scripts: `script-lab/final/_seed-shadow-NN-*.json` (voice lines, callouts, an image prompt per beat).
- 10 voiceovers (reference mp3 + word timings): `production/voiceovers/shadow-finance/`.
- Research brief with sources: `channel/research/shadow-finance-teen-sa-africa-2026-12-04.md`.
- Flow prompts, ready in the phone queue under day label **2026-12-05** (114 pictures, 9:16): `channel/flow/stills/phone-prompts-shadow-finance-2026-12-04.json`.
- Full text of every voiceover and image prompt, readable: `script-lab/shadow-finance-2026-12-04.md`.

## What you do, in this order (run the streams in parallel)

**Stream A, phone (one job at a time):**
```bash
git pull
python -m faceless phone status
python -m faceless phone next --day 2026-12-05 --push     # the next Flow picture; follow .claude/skills/faceless-phone references/recipes.md
python -m faceless phone done <ID> made                     # then immediately phone next again
python -m faceless phone pull <ID>                          # and `phone collect` puts files at production/cache/flow/<day>/<job>/beatNN.jpg
```
The phone's daily cap is 30 Flow pictures (`[phone] max_per_day.flow_image` in studio.toml). 114 pictures = 4 days at the cap; raise it only if the owner says so. Do the videos in slot order (31 first) so videos complete one by one.

**Stream B, render (as soon as one video has all its pictures):**
```bash
python tools/stage_voiced.py voice channel/flow/stills/plan-shadow-finance-2026-12-04.json <SLOT>   # re-records the free Edge voice if voice.wav is missing
python tools/stills_sheet.py <SLOT> /tmp/sheet.jpg                                                   # LOOK at it: match the prompt, no text, no mangled hands
python tools/stage_voiced.py finish channel/flow/stills/plan-shadow-finance-2026-12-04.json <SLOT>    # render, gauntlet, pack; refuses if a still is missing
```

**Stream C, post:** passed packs go to TikTok through the phone lane (`phone queue --stage`, then `phone next --push`), AI label ON, one at a time.

**Stream D, status:** `python -m faceless status` and the ledger every few minutes. The `muapi` line must stay at zero.

Known false alarms: the gauntlet `originality` flag can match the script's own saved copy; `platform_wording` can flag "free Money" from the auto-added offer line (leave the offer line, rule 13).

## The ten videos
| Slot | Part | Title | Job id | Voiceover (length) | Pictures go to |
|---|---|---|---|---|---|
| 31 | 1 | Starbucks Holds $1.75 Billion of Your Money | `2026-12-04-s31-math-starbucks-holds-1-75-billion-of` | `production/voiceovers/shadow-finance/shadow-01-starbucks-bank.mp3` (64 s) | `production/cache/flow/2026-12-04/2026-12-04-s31-math-starbucks-holds-1-75-billion-of/beatNN.jpg` (11 pictures; the other beats are code-drawn cards) |
| 32 | 2 | The Airline That Borrowed Billions Against Its Miles | `2026-12-04-s32-story-the-airline-that-borrowed-billio` | `production/voiceovers/shadow-finance/shadow-02-airline-miles-loan.mp3` (72 s) | `production/cache/flow/2026-12-04/2026-12-04-s32-story-the-airline-that-borrowed-billio/beatNN.jpg` (13 pictures; the other beats are code-drawn cards) |
| 33 | 3 | Three Teenagers Built Millions and Machines | `2026-12-04-s33-story-three-teenagers-built-millions-a` | `production/voiceovers/shadow-finance/shadow-03-teen-founders.mp3` (72 s) | `production/cache/flow/2026-12-04/2026-12-04-s33-story-three-teenagers-built-millions-a/beatNN.jpg` (11 pictures; the other beats are code-drawn cards) |
| 34 | 4 | Buy, Borrow, Die: How the Wealthy Avoid Selling | `2026-12-04-s34-story-buy-borrow-die-how-the-wealthy-a` | `production/voiceovers/shadow-finance/shadow-04-buy-borrow-die.mp3` (68 s) | `production/cache/flow/2026-12-04/2026-12-04-s34-story-buy-borrow-die-how-the-wealthy-a/beatNN.jpg` (14 pictures; the other beats are code-drawn cards) |
| 35 | 5 | How a Rental Loses Money on Paper and Still Wins | `2026-12-04-s35-math-how-a-rental-loses-money-on-pape` | `production/voiceovers/shadow-finance/shadow-05-rental-paper-loss.mp3` (66 s) | `production/cache/flow/2026-12-04/2026-12-04-s35-math-how-a-rental-loses-money-on-pape/beatNN.jpg` (10 pictures; the other beats are code-drawn cards) |
| 36 | 6 | Sell a Loser, Cancel a Winner's Tax Bill | `2026-12-04-s36-playbook-sell-a-loser-cancel-a-winner-s-t` | `production/voiceovers/shadow-finance/shadow-06-tax-loss-harvest.mp3` (68 s) | `production/cache/flow/2026-12-04/2026-12-04-s36-playbook-sell-a-loser-cancel-a-winner-s-t/beatNN.jpg` (14 pictures; the other beats are code-drawn cards) |
| 37 | 7 | From the 1913 Land Act to Who Owns Homes Now | `2026-12-04-s37-story-from-the-1913-land-act-to-who-ow` | `production/voiceovers/shadow-finance/shadow-07-land-act-to-title-deed.edge.mp3` (28 s) | `production/cache/flow/2026-12-04/2026-12-04-s37-story-from-the-1913-land-act-to-who-ow/beatNN.jpg` (10 pictures; the other beats are code-drawn cards) |
| 38 | 8 | The Tax Rule That Erases $500,000 of Home Profit | `2026-12-04-s38-myth-the-tax-rule-that-erases-500-000` | `production/voiceovers/shadow-finance/shadow-07-land-act-to-title-deed.mp3` (64 s) | `production/cache/flow/2026-12-04/2026-12-04-s38-myth-the-tax-rule-that-erases-500-000/beatNN.jpg` (13 pictures; the other beats are code-drawn cards) |
| 39 | 9 | There Is a Tax Bracket That Charges You Zero | `2026-12-04-s39-math-there-is-a-tax-bracket-that-char` | `production/voiceovers/shadow-finance/shadow-08-home-sale-exclusion.mp3` (67 s) | `production/cache/flow/2026-12-04/2026-12-04-s39-math-there-is-a-tax-bracket-that-char/beatNN.jpg` (9 pictures; the other beats are code-drawn cards) |
| 40 | 10 | Africa Skipped the Bank and Built a Money System | `2026-12-04-s40-escape-africa-skipped-the-bank-and-buil` | `production/voiceovers/shadow-finance/shadow-09-zero-gains-bracket.mp3` (66 s) | `production/cache/flow/2026-12-04/2026-12-04-s40-escape-africa-skipped-the-bank-and-buil/beatNN.jpg` (9 pictures; the other beats are code-drawn cards) |

If the UTC day has moved on, the job ids still say 2026-12-04: finish with the plan file as written, do not re-plan (the picture folders are named from it).
