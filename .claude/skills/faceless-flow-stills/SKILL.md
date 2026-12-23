---
name: faceless-flow-stills
description: Make every still for one or more Shorts in Google Flow (Image mode, 0 credits, Nano Banana 2.1) across up to three Flow accounts at once - two browser-pane tabs plus the phone - and drop them where the pipeline uses them before any paid image model. Use when the owner says "use Flow for the images", "re-render with Flow", "all 3 flows", or when stills must not come from Muapi/Cloudflare.
---

# Flow stills, three lanes in parallel

**One Flow project a day per Google account (owner, 2026-12-22).** Reopen today's project; open a new one only when there is none yet today. Never one per image, video or batch.
**Nano Banana 3 first; when Flow says its limit is reached, Nano Banana 2.1 for the rest of the day**, in the same project. The loop that renders and posts each video as soon as its stills are done is `quiet-money-non-stop`.

Owner rule (2026-11-01): stills for re-renders come from Flow, not Muapi; never the FLUX 4B model ([[feedback-never-flux-4b]]). Flow Image mode costs 0 credits.

## How the pipeline takes them
`faceless/pipeline/visuals.py` uses `production/cache/flow/<day>/<job id>/beatNN.jpg` for a beat before calling any image generator. Job ids are `<UTC day>-s<slot>-<pillar>-<slug(title)>`, so plan and render on the same UTC day with the same slot.

## Lane 0: the script lane (`quiet-flow`), free by default
`quiet-flow` MCP server (`faceless/flow_mcp.py` over `faceless/flow_cloud.py` and `tools/flow_cdp.js`). A fixed Playwright script drives Flow in a browser that holds the owner's Google sign-in: today's project (opened by the first run of the day, reopened by every later one; `python -m faceless.flow_cloud project` shows it), checks the chip says 9:16 x1 and the panel says "Generating will use 0 credits", one prompt at a time, downloads each original (768x1376, `=s0`). About 30 s a still. Where the browser comes from is `[flow_cloud] backend`:
- **`local` (default, $0).** Runs on a machine of the owner's (the home host in `tools/phone-host`, or the PC). Either a Chromium profile at `[flow_cloud] profile_dir` (outside the repo) signed in once: `python -m faceless.flow_cloud login` opens a window, the owner signs in to Google there, it closes itself when Flow shows "New project". Or the owner's own Chrome started with `--remote-debugging-port=9222` and `FLOW_CDP=http://127.0.0.1:9222`: the script opens its own tab and closes only that tab. No key, no cap (nothing is paid); each run is ledgered at $0 as `flow-local`, and state/PAUSE still stops it. The driver uses installed Google Chrome when there is one (a profile signed in with Chrome is readable only by Chrome); `FLOW_CHANNEL` overrides it, `FLOW_CHANNEL=chromium` forces Playwright's own browser. It declines Flow's cookie banner and sets Image, 9:16 and x1 itself. Proven on the owner's PC 2026-12-03: two 1080x1920 stills, 0 credits.
  - **Setup once per machine:** Node 18+ and the `playwright` npm package, which the repo does not ship (no package.json): `PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1 npm i playwright` in the repo or the home folder (Node finds `~/node_modules`). `flow_status` reports `driver` and names this fix when it is missing. Then `login`. Run from an up-to-date checkout of main.
  - **Never open the profile folder in a normal Chrome window.** Doing so rewrites its cookies and signs the script out until `login` is run again (happened 2026-12-03). The profile is the script's only; the owner's everyday Chrome stays separate.
- **`tinyfish` (paid, opt-in).** Only for a cloud session with no machine of the owner's reachable: a TinyFish profile session (`[flow_cloud] profile_id`) gives a cloud browser at $0.002 a minute (about $0.001 a still), capped by `[flow_cloud] daily_usd`; never saved, always cancelled. Switching `backend` to `tinyfish` or raising its cap needs the owner's yes (rule 10).
- `flow_status` first: backend, signed in yes/no (or key yes/no and spend vs cap), paused. CLI: `python -m faceless.flow_cloud status`.
- `flow_plan {"plan": "channel/flow/stills/plan-<name>.json"}` or `flow_stills {"name", "prompts"}` start a background job and return its id at once (MCP calls time out at 60 s; a batch takes minutes). Poll `flow_job {"job"}`. Plan stills land in `production/cache/flow/<day>/<job>/`, one-offs in `production/cache/flow-adhoc/<name>/`. A rerun resumes.
- Errors: `signed-out` means the sign-in expired: run `login` again on that machine (local), or the owner signs in again on TinyFish's setup page (tinyfish). Never handle a password. `project did not open`: today's project was deleted or moved; open the right one in that browser and run `python -m faceless.flow_cloud project ADDRESS`. `not-free` or `settings not Image 9:16 x1`: stop, never pay, look at Flow's settings.
- Do NOT use the TinyFish *agent* (`run_web_automation`) for Flow. Measured 2026-12-03: 46 steps, about $0.75 for one still, 5 minutes, and it returned a share link that needs a login.
- Still LOOK at a contact sheet (`tools/stills_sheet.py`) before rendering.
- If the script lane fails, fall back to the browser pane or the phone below.

## Steps (browser pane and phone)
1. **Plan.** `PYTHONPATH=. .venv/bin/python tools/flow_stills_plan.py channel/flow/stills/plan-<name>.json SCRIPT.json:PILLAR:SLOT ...` writes every beat that needs a picture (card beats are skipped), its exact prompt and target file.
2. **Lanes.** The owner opens Flow in the browser pane with two accounts (tabs `seed` and `tab-1`); the phone app is the third account. Split the videos: about half per browser tab, one video to the phone (a background agent drives it over adb; see the phone notes below).
3. **Browser tabs.** Open today's project in each tab (one per account; a new one only if there is none yet today), set Image, 9:16, x1 (check "0 credits"). Install a helper with `javascript_tool`: `window.__rows=[[key, prompt-without-suffix]...]`, `window.__SUF` (the shared style suffix), `window.__put(i)` (focus `.ProseMirror`, `execCommand('selectAll')`, `execCommand('insertText', ...)`, push key to `window.__sub`), and `window.__collect()` (when no "NN%" is on the page, pair the new `flow-content.google/image/` tiles, reversed DOM order, with the pending keys).
   - The generate button needs a REAL click: synthetic `.click()`/`dispatchEvent` is ignored (untrusted events). Use `find "Start generation"` once per tab for its ref, then per prompt: `__put(i)` + `computer left_click ref`.
   - Five prompts per tab per `browser_batch` (25 actions max), both tabs in the same batch, wait about 30 s, `__collect()` both. Four to five concurrent generations per tab work; a round of ten stills takes about 40 s.
   - Keys are `s<slot>b<NN>`. Read `window.__map` back compactly (strip the URL host and KeyName) and rebuild the URLs.
4. **Save.** `.venv/bin/python tools/flow_save.py PLAN.json MAP.json SHEET.jpg`: curl each signed CDN URL (no login needed), Lanczos 768x1376 to 1080x1920 with a light unsharp, write the beat file, build a contact sheet. LOOK at the sheet: every picture must match its key's prompt (catches a mapping slip) and show no text, logos or mangled hands.
5. **Render.** `faceless make --pillar P --slot SLOT --script S.json --no-publish` (two at a time in the background). Beats with a Flow still cost nothing.

## Gotchas
- The page's CSP blocks fetching scripts from localhost: paste helpers directly, keep them compact (shared suffix, short keys).
- Downloads from the browser pane do not reach disk; the 2K "upscaled" menu option is not reachable that way. Use the 1K CDN URL.
- Menu misclicks can hit "Move to trash"; an "Undo" toast appears (find "Undo", click it).
- Phone lane: Flow app, today's project (a new one, only if there is none yet today, defaults to Image); set 9:16 x1; never Video, never the "AI credits" link, never add accounts. `adb shell input text` breaks on ( ) ' " & ; characters. Pull the downloaded file, resize as above.

## Phone lane notes (2026-11-01 run, 12/12 stills)
- If `adb devices` lists nothing: `adb kill-server; adb start-server`.
- Settings chip reads "Image x1"; the prompt box sits about 150 px above "Add media". The keyboard autocorrects words while `input text` types ("no logo" became "no logos"); harmless, but check.
- Download: More options > Download > 1K (original size, preselected). Files land in /sdcard/Download as `<digits>_<digits>.jpg`, 768x1376.
- Find the new image by the ordered tile labels ("<short title>, 1 item", newest top-left); only about 6 tiles are visible, so counts do not work. The UI dump can lag right after Generate.
- The owner may use the phone mid-run: check that Flow is in the foreground before each tap and pause if not.
- A phone lane runs at roughly 4 minutes per still; give it the smallest share.

## Run notes 2026-11-02 (the phone was the only lane that survived)
- The PC browser pane lost its Google sign-in when it closed overnight; Flow showed the sign-in page and Claude in Chrome was not connected. Never enter credentials: fall back to the phone lane.
- The Gemini API image models (incl. `gemini-nano-banana-2.1`) return 429 on the free key; they are paid-only.
- Phone lane: ONE agent for the whole batch, all beats, about 30 to 95 s per still (49 stills in about 80 min). Give it the plan JSON, tell it to message "main" after each video so rendering can start on finished videos while the phone continues.
- Render each finished video immediately (`faceless make --pillar P --slot N --script S.json --no-publish`, two at a time), look at a stills contact sheet (`tools/stills_sheet.py SLOT OUT.jpg`) and pack it (`tools/pack_queue.py DAY SLOT NAME`).
- Fix before posting: the gauntlet's judge_hook (rewrite beat 1 with a number and a "you"), a hard first-frame fail (a near-black first still: lift it with gamma 0.5), and ignore the self-duplicate flag (the script matches its own saved copy).
- Posting: portrait lock (`adb shell cmd window fixed-to-user-rotation enabled; adb shell wm user-rotation lock 0`), delete old pushed copies in /sdcard/Download/QuietMoney so each new video has one gallery tile.
