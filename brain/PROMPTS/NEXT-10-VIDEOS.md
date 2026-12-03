# Next session: 10 new Shorts that cannot be mistaken for anything we have made

Paste everything below the line into a new Claude Code session on `youngstunners88/quiet-money`. Written 2026-12-03 from the
state of `main` at `a317892`, the TikTok account, the phone receipts and the handoff on `fix/cloudflare-account-owned-token`.

---

You are running Quiet Money (read `CLAUDE.md` first, every word; it was updated on 2026-12-02 with the
`faceless-tiktok-keep-posting` route). Your job this session: make **10 new Shorts** for TikTok that are **controversial,
dynamic and unlike anything the channel has already made**, each with a **striking, distinct cover and thumbnail**, then
queue them on the phone lane. Work like the CEO the owner asked for: decide, build, verify, ship, report.

## 0. Read before you touch anything (in this order)

1. `CLAUDE.md` (rules 1-18; rule 18: TikTok only, no YouTube uploads of any kind).
2. `.claude/skills/faceless-tiktok-keep-posting/SKILL.md`: **the account is one strike-cluster away from a ban.**
3. `.claude/skills/faceless-tiktok-policy/SKILL.md` and `faceless/ttpolicy.py` (`LEXICON`).
4. `.claude/skills/faceless-cover-science/SKILL.md`, `.claude/skills/faceless-visual-charge/SKILL.md`,
   `.claude/skills/faceless-visual-range/SKILL.md`, `.claude/skills/faceless-rhythm/SKILL.md`, `.claude/skills/faceless-craft/LESSONS.md`.
5. The other agents' work, on branch `fix/cloudflare-account-owned-token` (not merged):
   `git fetch origin fix/cloudflare-account-owned-token` then read `docs/HANDOFF-2026-12-03.md`,
   `docs/CLAUDE_CODE_THUMBNAILS_PROMPT.md`, `analytics/research/buffett-2026-12-03.md`. Do not redo what it already did.
6. Appendix A of this file: every title already shipped (189 videos). Appendix B: the themes that are closed.

## 1. Where things stand (facts as of 2026-12-03)

- **TikTok account:** `@quiet.money28` (not `@quietmoneyrule`; that handle is YouTube only). 113 followers, 794 likes.
  TokConnect has no credits left; do not buy any. Per-video views need the app (phone) or the owner.
- **Removals:** 8 videos removed since 2026-10-27, plus an account strike on 2026-12-02 (the side-business/tax video,
  `2026-12-02-s2`). TikTok warned that **3 more similar strikes can ban the account**. Nearly every removal was about
  **income, ownership, quitting a job, royalties/rent as pay, tax strategies or payout figures**. TikTok never names the rule;
  the pattern is an inference, and no check can promise a video stays up.
- **YouTube:** no uploads, no scheduling, no retries (rule 18). Do not run `daily` or `make` without `--no-publish`:
  `[publish].mode` is still `youtube` and the uploader has no guard of its own. Never change `[publish].mode`.
- **What has worked (channel/STRATEGY.md, small samples):** concrete titles with a number or a named person/object beat
  abstract ones (the best Shorts: George Foreman's $138M, "a 1993 Volvo"). Titles with "hidden, silent, brain, direction" had
  a median of 2 views. Endings did not invite replies: one comment per ~1.7K views.
- **Thumbnails do not exist for Shorts.** `render.py` makes a 1080x1920 `cover.jpg` with the hook on yellow blocks: the same
  template on every video, so the grid looks identical. No 16:9 thumbnail, nothing in the pack, nothing chosen on TikTok.
  This is the owner's complaint and part of this session's job (section 5).
- **Engine lessons from 2026-12-02 (all fixed on main unless noted):**
  - `--no-publish` skips the local pack too. After a batch, write the packs yourself with
    `faceless.providers.publish.local_pack(job, json.load(job.dir/"meta.json"))` and store the result in
    `job.artifacts["publish"]["local"]`. Then `python -m faceless offer --batch today`.
  - When the free Cloudflare pool is spent, image QA silently stops (`images.json` rows have no `qa`). Look at every still
    yourself: a contact sheet per video. Garbled AI lettering and faces got through last time.
  - The `math` pillar prints the series name "The Math They Hide" on its cards, and "they hide" is a **block** word in the
    lint. Do not use pillar `math` for TikTok work (the keep-posting skill says the same). Use `psychology`, `myth`, `story`, `playbook`.
  - The `escape` pillar's backlog is mostly income/ownership/quit-your-job topics: **do not use `escape` at all** this session.
  - Retries after a script edit: re-voice with `faceless.pipeline.voice.run(job, script)`, set the job `held`, then
    `python -m faceless retry <job_id>` (it re-renders and re-gates from disk).

## 2. What "controversial" means on this account

The owner wants videos that are **really controversial, out of this world, dynamic**. On this account that means
**a sharp, arguable opinion about how people spend, decide and behave around money**, the kind of take that makes a viewer
want to argue in the comments. It never means the themes that got the account struck.

**Allowed and wanted (the heat comes from the opinion, not from a payout):**
- Social money fights: splitting the bill, tipping screens, lending to family, who pays on dates, joint vs separate accounts,
  wedding and gift costs, kids' birthday-party inflation, keeping up with friends.
- Culture and marketing exposed with sources: invented traditions (for example the diamond-ring "salary rule" from an
  advertising campaign), shrinkflation, fake "sale" pricing around the holidays, gift-card money never spent, extended
  warranties, "pink tax" pricing differences, delivery-app menu markups, buy-now-pay-later on everyday food.
- Uncomfortable psychology: why people judge others' spending, why we hide purchases from partners, why "treat yourself"
  became a script, why we pay more to avoid a phone call.
- December is the moment: gift-giving economics (Joel Waldfogel's "deadweight loss of Christmas" research), holiday
  debt, Secret Santa price caps, returns.
- Named public figures **only** from a research brief in `channel/research/` (rule 8), framed as a story about a choice,
  never as "how they got paid".

**Never (any one of these can cost the account):**
- Earnings figures or promises, "$X a month/year", passive income, side-hustle income, royalties, rent, equity or
  "ownership" as the way out of a job, quitting a job, "true wealth", "financial freedom", "while you sleep".
- Tax strategies, write-offs, loopholes. Investment returns or compound-growth projections (no "8% for 30 years").
- "They hide", "they don't want you to know", "guaranteed", "risk-free", "get rich", "easy money".
- Gambling and sports betting (TikTok treats it as regulated content; not worth the risk).
- Unsourced true stories. No source, no video. Shaming a private person. Faces of real people (rule 3).
- Re-uploading a removed file, or reposting a removed topic with new words.

Make it controversial **with the take, the framing and the hook**: "Splitting the bill evenly is how the frugal friend pays
for everyone's steak" is controversial and safe. "Your boss doesn't want you to know this income trick" is neither.

## 3. Pick 10 topics that are new (the duplicate check is not optional)

1. Brainstorm at least 25 candidates from section 2. Use free research first: `python -m faceless monid find "<words>"`
   (capped), Exa search, `python -m faceless brain search "<words>"`. Use what is trending in December.
2. For **every** candidate: `python -m faceless memory "<core words>"` and read the hits. Then compare against
   Appendix A and Appendix B. Reject a candidate if an earlier video makes the same point, even in other words.
3. Score the survivors on: (a) how hard people will argue about it, (b) a visual idea nobody on the channel has used,
   (c) a source you can cite, (d) lint risk. Keep 10. **No two of the 10 share a theme, a pillar look or a hook opening.**
   Mix: at least 3 psychology, 2 myth, 2 story (sourced), 1-2 playbook, and no math or escape.
4. After the scripts exist, run the engine's own check across the 10 and the last 150 videos (the embedding check from
   `faceless/embed.py`, centered, as used in `faceless/variety.py`). Anything at 0.55 or above to an earlier script is
   replaced, not argued with. Within the 10, every pair below 0.35.
5. Write the 10 picks and the reasons into `script-lab/ideas/next-10-<date>.md` before writing scripts.

Optional 11th: the Buffett estate story on `fix/cloudflare-account-owned-token` is researched, scripted and voiced. Use it only
if its script passes the lint: it contains per-child and per-year dollar figures that the new rules block ("$26.3M/yr").
Rewrite those lines around **control versus cash**, re-voice it, and keep every sourced fact from the brief. Do not run a bare
`make` on that topic.

## 4. Scripts: dynamic, not documentary

- Write each script as JSON (`source: "human"`, the shape of `script-lab/fixed/s7.json`) and render with
  `python -m faceless make --pillar <p> --script <file> --voice edge --no-publish`. Writing it yourself keeps the words you checked.
- **Hook (first 1.5 s):** the controversial claim itself, said flatly, in 12 words or fewer. On-screen hook text: 2-5 words,
  must make sense alone. No "Why..." openers (they underperform), no "hidden/silent/brain".
- **Shape:** claim, then the evidence (one sourced number or fact), then the turn (the thing most people get wrong), then one
  thing the viewer can do with their own money this week. Re-hook every 3-4 beats with a question or a turn (`loop_plan` gate).
- **Ending that starts a fight:** end on a direct either/or question the viewer can answer in one word ("Even split or pay
  what you ate? Pick one."). Comments are the scarcest signal on the account.
- 180-225 spoken words, 61-72 s. Every number from `faceless/moneymath.py` or the research brief (rule 1). Disclaimers stay.
- Before rendering: `python -m faceless.ttpolicy <script.json> <caption.txt>` must exit 0. Fix the words, never override.

## 5. Covers and thumbnails that stop the scroll (the owner's main complaint)

Every one of the 10 gets two images, designed in code from the video's own best still (never AI lettering, never paid):

- **`cover.jpg`, 1080x1920**, what TikTok shows in the profile grid. The phone lane selects it as the TikTok cover.
- **`thumbnail.jpg`, 1280x720, under 2 MB**: build it as specified in `docs/CLAUDE_CODE_THUMBNAILS_PROMPT.md` on the
  handoff branch (`thumbnail_image()` in `faceless/pipeline/render.py`, carried by `local_pack`, a `thumbnail` gauntlet gate,
  tests). Bring that work onto your branch rather than redoing it differently.

Design rules (from the cover-science skill, applied hard):
- **One subject, huge.** A single object or silhouette filling at least 40% of the frame, never a wide moody scene.
- **2-4 words** on the cover, never the full hook. Biggest type that fits; set in code; a single accent word in colour.
- **Ten different looks.** No two covers share a palette, a type treatment or a composition. Retire the yellow-block-on-every-video
  template for these 10: give `cover_image` a per-video style (palette from the look pack in `faceless/prompts.py`, type
  position top/middle/bottom, block vs outline vs knockout). Keep the brand mark small and consistent so the grid still reads as one channel.
- **The squint and grid test:** put the 10 covers side by side at 120 px wide, plus the last 9 posted covers, in one contact
  sheet. If any two can be confused, or any one is unreadable, redo it. Look at the sheet yourself before moving on.
- The cover claim must be a claim the video actually makes (no clickbait the script does not deliver).

Stills: free first. Google Flow on **Nano Banana 2 Lite** works at 0 credits (Pro is capped on this account; 2.1 is paid-only).
Stills must sit at `production/cache/flow/<day>/<job-id>/beatNN.jpg` **before** the visuals stage or Muapi is billed anyway.
Otherwise the engine's own provider chain applies, within the $3/day ceiling (rule 10). For energy, use the visual-charge rules
(scale, weather, night, edge, impossible angles) and give each video a different look pack from visual-range.

## 6. Verify like the owner will

For each video, before it counts as done:
1. Gauntlet score 80 or more and no hard-gate failure (rule 6). Held ones get fixed or replaced, not shipped.
2. A contact sheet of every still: no faces, no garbled text, nothing that contradicts the narration.
3. Frames at 0.5 s, 3 s, middle and end: the hook box shows every word, captions are not clipped.
4. `python -m faceless.ttpolicy` exit 0 on script and caption. At most five hashtags. No paid-product line, no "link in bio"
   on these 10 (keep-posting skill). The AI-generated label is required on every post (rule 4).
5. The cover/thumbnail grid test in section 5 passed.

## 7. Ship

1. Packs: `local_pack` for each (see section 1), then `python -m faceless offer --batch today`.
2. `python -m faceless phone queue --day <day> --stage --no-fiverr`, then `python -m faceless phone status`: the 10 must be
   the TikTok jobs at the head of the queue. The lane posts at most 5 TikToks a day.
3. Posting follows `faceless-tiktok-keep-posting` to the letter: one at a time, about four minutes apart, check the profile
   after each, **stop everything at the first new removal or warning** and tell the owner once.
4. Commit state, scripts, reports and pack text (never media). Run `python -m faceless ci` before pushing code. Open a PR,
   merge it when CI is green (rule 12).

## 8. Report (short, in this order)

The 10 titles with pillar, score and the one-line controversial claim; the cover contact sheet; what was rejected as a repeat
and what it repeated; anything held and why; spend from `python -m faceless status`; the phone queue state; and one line
on any risk you took and why.

---

## Appendix B: closed themes (do not make another video on these)

Closed because they are saturated (3+ videos each):
subscriptions, free trials, app/Roku/Amazon/PayPal charges; raises and lifestyle creep; car loans and new cars; mortgages,
"your house is not an asset", rent vs buy; the $5 coffee / daily habit compounding; starting early vs late / compound interest;
credit card debt payoff and 0% transfers; emergency funds; tax refunds; impulse buying and late-night spending; decoy, anchoring,
"free" and fake original prices; sunk cost, loss aversion, status quo, endowment, hot hand, moral licensing, present bias,
choice overload, scarcity; secret-millionaire janitor/secretary/nurse/IRS-auditor stories; lottery winners and celebrities who
lost fortunes (Nicolas Cage, Eike Batista, Leonard Tose, "$315M"); medical bills; bank and overdraft fees; budgeting rules
(50/30/20, envelopes, index card, one-page snapshot); negotiating bills; the "circle you keep" and "smartest person in the room".

Closed because they are risky on TikTok now (the removal pattern):
paycheck replacement, "four ways to earn", cash-flow quadrant, quitting a job, the Rule of 100 and first clients, side-hustle
income and sales logs, equity and ownership deals (LeBron/Beats, Foreman, David Choe, Jay-Z, toy royalties, retained rights,
fast food owning the land, duplex/tenants pay the mortgage), tax and write-offs, investment return projections.

## Appendix A: every title shipped so far (189 videos, 2026-10-01 to 2026-12-02)

Regenerate any time with:
`python -c "from faceless.state import all_jobs; [print(j.day, j.pillar, j.artifacts.get('title') or j.topic, sep=' | ') for j in sorted(all_jobs(), key=lambda j: j.id) if j.status in ('packaged', 'published')]"`

```
2026-10-01 | story | The Janitor Who Secretly Died With $8 Million
2026-10-01 | math | The $6,000 credit card mistake that takes 21 years
2026-10-01 | psychology | Why a raise never makes you feel richer
2026-10-01 | myth | Why Renting Isn't Throwing Money Away
2026-10-01 | playbook | Automate Your Savings In 10 Minutes
2026-10-02 | math | The 10-Year Delay That Costs $400,130
2026-10-02 | psychology | Why your brain treats tax refunds like free money
2026-10-02 | psychology | Why 'Was $200, Now $99' Makes You Spend More
2026-10-02 | playbook | The 48-Hour Rule That Stops Impulse Buys
2026-10-02 | escape | The Side Income Math That Replaces Your Paycheck
2026-10-02 | escape | Why Your House Isn't Actually an Asset
2026-10-02 | escape | The exact number that buys your freedom
2026-10-02 | story | The Secretary Who Quietly Built an $8.2M Fortune
2026-10-02 | escape | The Circle That Controls Your Net Worth
2026-10-02 | escape | The Exact Math To Quit Your Job Forever
2026-10-02 | escape | The 10,000 Shot Rule For Your First Customers
2026-10-02 | escape | The 4 Paths to Wealth (And Why Only 2 Set You Free)
2026-10-02 | story | The $180 Stock That Made $7 Million
2026-10-03 | story | Why Earning $300M Wasn't Enough to Save Him
2026-10-04 | math | The Hidden Cost of Your $5 Habit
2026-10-04 | myth | The Budgeting Rule That Lets You Spend Guilt-Free
2026-10-04 | escape | Why Deal Flow Beats Any Salary
2026-10-04 | story | The IRS Auditor Who Died With $22 Million
2026-10-04 | math | The Slow Leak of Cash Under the Mattress
2026-10-05 | psychology | How One Free Gift Bankrupted a Famous Philosopher
2026-10-05 | escape | Stop Selling Your Hours
2026-10-05 | math | The $500 Millionaire Math
2026-10-05 | psychology | Why the new car feeling fades in weeks
2026-10-05 | myth | Why Saving What's Left Keeps You Broke
2026-10-06 | playbook | Build a $1,000 Emergency Fund in 30 Days
2026-10-06 | story | The Billionaire Who Drove a 1993 Volvo
2026-10-06 | psychology | Why Your Brain Hates Your Future Self
2026-10-06 | myth | The House Myth That Costs You Fortunes
2026-10-06 | playbook | How to Negotiate Your Bills in One 10-Minute Call
2026-10-07 | escape | The Billion-Dollar Debt Trap
2026-10-07 | math | The Subscription Creep Costing You Thousands
2026-10-07 | myth | The Timing Myth That Destroys Wealth
2026-10-07 | playbook | Stop Overdraft Fees With 3 Bank Alerts
2026-10-07 | escape | Why Another Course Won't Free You
2026-10-08 | story | Why Skipping Your Daily Coffee Won't Make You Rich
2026-10-08 | psychology | Why Your Cards Keep You Broke
2026-10-08 | playbook | The No-Spend Weekend That Actually Feels Fun
2026-10-08 | escape | Why You Abandon Your Best Money Ideas Too Soon
2026-10-08 | story | The 1932 Envelope Trick That Beats Budgeting Apps
2026-10-09 | math | Why the Last 10 Years Make You Rich
2026-10-09 | myth | Why Penny Pinching Won't Make You Rich
2026-10-09 | escape | The Math of Leverage: How Debt Wipes People Out
2026-10-09 | story | When Paper Money Broke a Country
2026-10-09 | math | The Hidden $300,000 Car Trap
2026-10-10 | psychology | The Brutal Cost of Impressing Strangers
2026-10-10 | escape | The Rule of 100: How to Land Your First Clients
2026-10-10 | math | The $6,000 Credit Card Trap
2026-10-10 | psychology | Why Loss Aversion Triggers Panic Selling
2026-10-10 | myth | The Emergency Fund Myth That Destroys Finances
2026-10-11 | ledger | The 1% Management Fee Trap
2026-10-11 | ledger | Whole Life Insurance vs Term and Invest
2026-10-11 | playbook | The 15-Minute Bank Move You Need Today
2026-10-11 | story | When $315 Million Ruined a Life
2026-10-11 | psychology | Why Tired Brains Buy Stuff at Night
2026-10-11 | myth | The Mortgage Payoff Trap
2026-10-11 | playbook | Write Your Money Rules On One Index Card
2026-10-12 | host | Welcome to Quiet Money: meet Quinton
2026-10-12 | ledger | Why the 50/30/20 Rule Fails in High-Cost Cities
2026-10-12 | ledger | The 10% Raise Trap That Leaves You Broke
2026-10-12 | myth | Why Wealth Isn't an Income Problem
2026-10-12 | playbook | Kill This Hidden Bank Fee Today
2026-10-12 | escape | The Value Equation Math for Income Growth
2026-10-13 | math | The 0% Interest Trap That Back-Charges Your Purchase
2026-10-13 | myth | The College Degree ROI Trap
2026-10-13 | escape | The Math to Replace Your Paycheck Forever
2026-10-13 | story | The $100M Fortune That Froze Its Owner
2026-10-14 | playbook | Wipe Out Hidden App Store Charges Right Now
2026-10-14 | psychology | Why You Keep Paying for Things You Don't Use
2026-10-14 | escape | The $10,000 Offer Shift
2026-10-14 | math | The Real HYSA Yield After Taxes and Inflation
2026-10-15 | math | The Price Tag Hidden Behind Your Monthly Life
2026-10-15 | math | Why Starting Late Costs More Than Starting Small
2026-10-15 | myth | Why Holding Cash Guarantees You Lose Money
2026-10-15 | escape | The Rule of 100: How Volume Beats Talent
2026-10-15 | story | How a 19-Year-Old Blew £9.7 Million in 8 Years
2026-10-15 | psychology | The Decoy Effect: Why You Buy the Most Expensive Option
2026-10-16 | ledger | The Raise Math Nobody Teaches You
2026-10-16 | story | The $180 Move That Crushed Wall Street
2026-10-16 | math | The Front-Loaded Mortgage Shock
2026-10-16 | myth | Why Avoiding Credit Cards Costs You More
2026-10-17 | escape | Why Your Paycheck Carries the Highest Tax
2026-10-17 | psychology | Why You Irrationally Overvalue Things You Own
2026-10-17 | playbook | How to Kill Hidden PayPal Billing Authorizations
2026-10-18 | escape | How to Build a Personal Monopoly
2026-10-18 | story | How Nicolas Cage Blew $150 Million
2026-10-18 | myth | The Brand-New Trap Nobody Realizes
2026-10-18 | playbook | Drop Your Grocery Bill by 20% Today
2026-10-19 | escape | The Asset vs Liability Cash Flow Trap
2026-10-19 | math | The 84-Month Car Loan Trap
2026-10-19 | psychology | How Status Quo Bias Quietly Drains Your Bank Account
2026-10-19 | playbook | The Hidden Amazon Prime Charges Draining Your Account
2026-10-19 | escape | The Hidden Direction of Your Cash Flow
2026-10-20 | story | The $5.4 Million Lottery Curse That Left a Winner Broke
2026-10-20 | psychology | The Scarcity Trap That Keeps You Broke
2026-10-20 | myth | The Insurance Myth Bleeding Your Bank Account
2026-10-20 | escape | How the Rule of 100 Eliminates Luck in Business
2026-10-20 | math | The Silent Wealth Killer of Subscription Bundles
2026-10-21 | host | The Quiet Money Daily Planner: what's inside
2026-10-21 | story | The Billionaire Who Secretly Gave Away $8 Billion
2026-10-21 | psychology | The Fake Original Price Trap That Drains Your Wallet
2026-10-21 | playbook | How to Lower Your Medical Bill in 3 Steps
2026-10-21 | myth | The True Cost of Buying a House
2026-10-21 | story | The $18 Million Lottery Winner Who Gave It All Away
2026-10-22 | playbook | Cancel Hidden Roku Add-On Channels in 3 Steps
2026-10-22 | escape | The Cashflow Quadrant Shift: Moving to Passive Income
2026-10-22 | story | The Artist Who Paid Expensive Meals With Simple Doodles
2026-10-22 | math | Why Your Student Loan Balance Keeps Growing
2026-10-23 | psychology | The Hot-Hand Fallacy: Why One Win Triggers Ruin
2026-10-23 | myth | The $5 Coffee Myth Trapping Your Paycheck
2026-10-23 | math | The Bi-Weekly Mortgage Hack That Erases 8 Years
2026-10-23 | psychology | Why You Research Expensive Things Before Buying Them
2026-10-24 | escape | The Paycheck Replacement Equation: Yield vs Portfolio
2026-10-24 | myth | Why Your Budget Fails (And How to Fix It)
2026-10-24 | story | The Nurse Who Died With $9 Million
2026-10-25 | playbook | Cancel Hidden App Trials in 3 Steps
2026-10-25 | escape | The Net Cash Flow Test for Paycheck Independence
2026-10-26 | story | How George Foreman Turned a Kitchen Appliance Into $138M
2026-10-26 | playbook | How to Cancel Credit Card Protection Fees in 15 Minutes
2026-10-26 | escape | Why Being the Smartest Person in the Room Keeps You Broke
2026-10-26 | myth | The Gold Myth That Drains Long-Term Wealth
2026-10-27 | myth | Why Staying at One Company Costs You 50% in Income
2026-10-27 | story | The Graffiti Artist Who Chose Risk Over Cash
2026-10-27 | psychology | Why 'Free' Makes You Spend $50 Extra
2026-10-27 | playbook | Stop Getting Blindsided By Bills You Knew Were Coming
2026-10-28 | math | The Silent Inflation Cash Devaluation
2026-10-28 | math | The Brutal Math of Starting at 20 vs 30
2026-10-28 | psychology | Why You Waste Tax Refunds (And How to Stop)
2026-10-29 | escape | Why Your Next Raise Won't Set You Free
2026-10-29 | myth | The Cost-Per-Use Rule That Saves Thousands
2026-10-30 | escape | Why Buying Cash Flow Beats Starting from Zero
2026-10-30 | myth | The Checking Account Cash Trap
2026-10-30 | story | How a Billionaire Lost His NFL Team at Blackjack
2026-10-30 | math | The 0% Balance Transfer Fee Math
2026-10-31 | story | LeBron Passed on a Reported $15M for a Pizza Stake
2026-10-31 | story | The $35 Billion Illusion: How Eike Batista Lost It All
2026-10-31 | math | The $5 Daily Habit That Costs You $226,000
2026-10-31 | psychology | Why You Rewrite Your Money Memories
2026-10-31 | playbook | Write Your Asset Column in 10 Minutes
2026-11-01 | myth | Your Credit Limit Is Not Your Money
2026-11-01 | psychology | The Moral Licensing Trap That Drains Your Wallet
2026-11-01 | playbook | The One-Page Audit to Boost Your Paycheck
2026-11-02 | story | The 1930s Grocery Habit That Cuts Your Bill in Half
2026-11-02 | psychology | Why You Keep Throwing Good Money After Bad
2026-11-02 | playbook | The Real Cost of Every Purchase in Hours
2026-11-02 | escape | The 3-Step Method to Turn Free Work Into Real Income
2026-11-03 | playbook | The One-Page Monthly Money Snapshot
2026-11-03 | escape | Plan Your Exit Before Day One
2026-11-03 | myth | Why a Pay Cut Can Make You Richer Than a Promotion
2026-11-03 | story | How LeBron Made $30M From Beats
2026-11-04 | psychology | Why Your Brain Chooses $50 Now Over $100 Next Year
2026-11-04 | escape | Why Making Things Harder Makes Better Buyers
2026-11-04 | story | Why $45k Beats $150k For Early Retirement
2026-11-04 | story | The $5 Million Play for Future Masters
2026-11-05 | escape | One Sale Is Luck. Ten Sales Are a Business.
2026-11-05 | playbook | Side Hustle Money: The One Rule That Saves You
2026-11-06 | myth | The Budgeting Myth That Keeps People Broke
2026-11-06 | math | The Math That Doubles Prices While You Sleep
2026-11-06 | psychology | Why $5 a Day Is Draining Your Wealth
2026-11-06 | playbook | The Simple Sales Log That Keeps Your Side Hustle Money
2026-11-06 | escape | Why Small Business Owners Pay Themselves Last
2026-11-07 | story | The $7 Daily Shortcut Costing You $489,000
2026-11-07 | psychology | Why Having Too Many Options Keeps You Broke
2026-11-07 | playbook | The 7-Day Money Restart (3 Steps)
2026-11-09 | psychology | Why Your Worst Money Decisions Happen After 9 PM
2026-11-11 | myth | Why Having Zero Debt Isn't Enough
2026-11-11 | psychology | Why Unpaid Bills Hit Different: The Credit Trap
2026-11-11 | playbook | How to Erase Medical Bills Using IRS Tax Rules
2026-11-11 | story | The Golden Entertainer Who Died Broke
2026-11-11 | psychology | Why You Avoid Moves to Avoid Regret
2026-11-11 | myth | The Hourly Rate Cap vs Royalty Model
2026-11-13 | math | The $50 Dinner Habit That Costs $298,072
2026-11-13 | playbook | Check Your Backup Card Before It Fails You
2026-11-13 | escape | The Four Buckets of Income: Why Wages Cap Your Life
2026-11-13 | myth | Why Driving a New Car Keeps You Poor
2026-12-02 | story | Why You Pay for Things You Never Use
2026-12-02 | psychology | Why One Money Mistake Becomes Your Permanent Label
2026-12-02 | myth | Why a Side Business Beats a W-2 Paycheck
2026-12-02 | escape | Trading Hourly Wages for Equity Ownership
2026-12-02 | story | How One Contract Change Created $40 Million in Passive Income
2026-12-02 | math | The Duplex Math That Lets Tenants Pay Your Mortgage
2026-12-02 | math | Turn Everyday Cash-Back Into A Six-Figure Asset
2026-12-02 | psychology | The Raise Split Rule That Keeps Your Wealth Growing
2026-12-02 | story | Why Fast Food Giants Own Real Estate First
2026-12-02 | story | The $0 Fight That Made Millions in Retained Rights
```
