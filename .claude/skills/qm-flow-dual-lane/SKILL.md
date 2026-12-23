---
name: qm-flow-dual-lane
description: The standard way Quiet Money makes Flow stills - the desktop app's browser pane and the phone Flow app generating at the same time from one shared queue, layered on the nonstop rule, with TikTok posting slotted between phone batches. Load for every carousel or still batch, and when the owner says run Flow and the phone together, both lanes, pane and phone, non-stop images, or make the images.
metadata:
  author: quiet-money
  version: 1.1.0
  code: tools/flow_queue.py, tools/flow_phone_lane.py, tools/flow_pane_receiver.py, tools/tt-carousel-post.py
  owner-order: 2026-12-09, "working on your flow pane and the phone flow simultaneously and layer it with the nonstop skill. I want this to be the way we do these images everytime"
---

# Dual Flow lane (pane + phone), non-stop

Load with `quiet-money-non-stop` (~/open-device-mcp/nonstop). That rule says never sit idle; this skill says how for images.
Format and look rules stay in `qm-carousel`.

## Owner's rules (2026-12-22)
- **One Flow project a day per Google account (owner, 2026-12-22).** Reopen today's project; open a new one only when there is none yet today. Never one per image, video or batch.
- **Nano Banana 3 first; when Flow says its limit is reached, Nano Banana 2.1 for the rest of the day**, in the same project.
- **Each video or carousel moves on alone**: stills done and checked, it renders (or is built) at once, and it is posted as soon as it is ready, while both
  lanes make the next one. Never wait for the whole batch. For videos, `rolling.py PLAN next` (~/open-device-mcp/nonstop) prints each next step.

## Layers (all moving at once)
| Layer | Who runs it | Never waits for |
|---|---|---|
| Phone Flow | `tools/flow_phone_lane.py`, background | the pane, builds |
| Pane Flow | the agent, in the built-in browser | the phone |
| Build and review | the agent, whenever a carousel has 7 stills | the rest of the batch |
| Post | `tt-carousel-post.py`, between phone batches | stills of later carousels |
| Docs, specs, proofreading | the agent, in any gap | anything |

## Start
1. `carousel.py lint` every spec, **proofread every slide line against the research brief** (2026-12-09: two nonsense subs
   passed lint), then `carousel.py plan specs/*.json -o .tmp/plan.json`.
2. Phone: Flow app on today's project, Image, 9:16, x1; the model sheet must read **0 AI credits**.
   Start `python3 tools/flow_phone_lane.py .tmp/plan.json` in the background (it types the full prompt, 3 at a time).
3. Pane: `flow.google.com`, today's project, Image, 9:16, **x1** (it defaults to x2), must read **0 credits**.
   Start `python3 tools/flow_pane_receiver.py .tmp/plan.json` in the background; it prints the port and token.
   Phone and pane may be signed in to different Google accounts; that is why they share files, not projects.

## Pane loop
1. `python3 tools/flow_queue.py .tmp/plan.json claim pane 3` (both lanes take from this queue, so no beat is made twice).
2. For each: click the prompt box, type the prompt, press Return. Wait for the tiles to finish.
3. Save: the pane's own Download never reaches disk, so the page sends its image to the receiver. With the javascript
   tool, keys listed newest tile first:
   ```js
   window.qmSave = async (keys) => { const imgs=[...document.querySelectorAll('img')].filter(i=>i.src.includes('/asb/')); const out=[];
     for (let n=0;n<keys.length;n++){ const img=imgs[n];
       const blob = await (await fetch(img.src.replace(/=[^=\/]*$/,'')+'=s0')).blob();
       const p = await fetch('http://127.0.0.1:8765/save?token=TOKEN&key='+keys[n],{method:'POST',body:blob});
       out.push(keys[n]+' <- '+img.closest('[aria-label]')?.getAttribute('aria-label')+' : '+await p.text()); }
     return out; };
   await qmSave(['s221b03','s221b02','s221b01'])
   ```
   Read each returned tile label against its beat. A failed tile shifts the order: never save by position after a failure.

## Pane brake (hit on 2026-12-09)
After about two dozen stills sent in bursts of 6, with page scripts reading and saving them, Flow failed every new tile with
**"We noticed some unusual activity ... browser extensions that modify the page may cause issues."** That is Google's bot
check. When it shows:
- Stop the pane lane at once. Do not press retry, reload to dodge it, change accounts or disguise anything.
- `flow_queue.py PLAN release KEY...` for its beats, stop the receiver, let the phone lane finish the queue.
- Tell the owner. The pane lane comes back in a later session, never by working around the message.
**A new project does not clear it** (tested the same day, 13:19): in a fresh project the owner opened, the very first
prompt failed with the same message, before any page script ran. Treat the flag as lasting for the day at least. While it
lasts the phone runs alone. In a later session, try one prompt by hand first; only if it succeeds, run the pane at most
3 at a time, one save helper, no probing scripts. Whether that stays under the check is **not yet tested**.
The same message or any captcha on the phone stops that lane too.

## Phone handoff
- One phone driver at a time. The lane holds `.tmp/phone.lock` per batch and waits while `.tmp/POSTING` exists.
- `tt-carousel-post.py ID` creates `.tmp/POSTING`, waits for the batch to end, fills the post and **holds before Post**.
  Look at `<ID>_pre.png` and `<ID>_more.png`, then `tt-carousel-post.py ID --confirm`. After a STOP delete `.tmp/POSTING`.
- `touch .tmp/PHONE_PAUSE` stops the lane after its batch; delete it and restart to resume.
- A batch with a failed tile is thrown away and retried one prompt at a time (a failed tile shifts the tile order).

## Gates before every post
1. Account on screen is **@quiet.money28**.
2. No removal or strike newer than the ones the owner already knows about (Inbox > System notifications).
3. The full caption is in the field (`uiautomator dump`), the AI-generated switch is on, no Music Usage dialog.
4. `python -m faceless.ttpolicy caption.txt` is clean: no "link in bio", paid product, "side hustle" or pinned comment
   (`caption_tail: ""` in the spec).
5. Posting needs the owner's go-ahead in the current chat. A relayed one does not count.

## Real stops
`state/PAUSE`, login / captcha / verification / payment screen, the "unusual activity" message, a new strike, the phone
disconnects, or the AI-generated switch is missing. Never tap Upgrade or Promote ("Spend ... get views").

## Phone traps (2026-12-09)
- **A long project slows the phone app; stay in it anyway** (owner, 2026-12-22: one project a day). On 2026-12-09, at ~60 tiles, the app sat at 137% CPU,
  `adb input text` dropped characters and a batch took 6+ minutes instead of about 2. Close the app fully, reopen the same project (not yet measured), and
  let the pane take more of the queue.
- A prompt draft survives closing the sheet and Ctrl+A does nothing: `clear_field()` deletes with repeated DEL/FORWARD_DEL.
  Without it a failed retry appends to the damaged text and every later prompt is garbage.
- The lane compares the whole field to the prompt, not just its tail, and retries 3 times before it stops.
- Review agents catch what lint cannot: wrong-country scenes (a camel in a US bond story), a face smudge, figures that
  read as drowning or despair (the account has a strike), and hooks that imply the wrong thing. Run one on every batch.

## Subagents (owner asked for multi-agent orchestration)
Brief each agent with its lane, the files it may touch, and the stop rules. They never post; the main session does, after
looking at the pre-Post screenshots. A pane agent must obey the pane brake above. A review agent writes `.tmp/ready/<id>`
only for carousels it is satisfied with, and the main session still looks at the sheet before posting.

## Measured on 2026-12-09
Both lanes together: 14 stills in the first 6 minutes (before the pane was blocked). Phone alone in a fresh project: 3 stills
about every 12 seconds of generation plus ~90 s of typing and downloading. Ten 6-slide carousels (70 stills) took about 2h40.
Phone coordinates (1080x2400): Create (540,2220), submit arrow (950,1412), tiles (270,790) (810,790) (270,1743),
tile menu (945,213), Download (646,942), confirm 1K (705,1542).
