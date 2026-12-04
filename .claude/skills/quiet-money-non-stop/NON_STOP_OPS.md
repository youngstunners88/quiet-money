# Quiet Money — Non-Stop Operating Spec

**Status:** Mandatory. Load at the start of every content / phone / render / batch session.  
**Owner rule:** Idle time is a defect. We optimized for continuous motion. This file exists so the rule never has to be repeated.

## Core Law

**The pipeline never sits idle while work remains.**

If there are jobs, renders, prompts, captions, downloads, or staged media waiting, at least one thread must be advancing them. Waiting for “confirmation,” polite narration, or single-threaded blocking is forbidden.

## Non-Negotiable Rules

1. **Always have the next job ready before the current one finishes.**  
   While a render, upload, or Flow generation is running, the next prompts / captions / media stage must already be in progress.

2. **Phone lane is single-device, not single-threaded overall.**  
   One phone job at a time is required. Everything else (script retries, Flow prompts for the next batch, caption writing, media staging, status checks) must run in parallel.

3. **Zero idle gaps between phone jobs.**  
   The moment a job is marked `posted`, `held`, or `failed`, the next action is immediately:
   ```bash
   python -m faceless phone next --push
   ```
   No status essays. No “waiting for you.” Just the next job.

4. **Text-input circuit breaker is permanent** (already in faceless-phone skill):
   - Type once → wait 1.5–2.0 s → act.
   - Maximum 2 attempts on the same field.
   - 3rd attempt → `held --note "text-input-loop"` and advance.
   - Never clear a field just typed into.

5. **Report format only**  
   Use the compact thread style. No long validation paragraphs.
   ```
   [THREAD X] job=ID action=... result=posted|held|failed|rendering next=ID or next-action
   ```

6. **Kill switches are the only valid stop.**  
   Legitimate stops: `state/PAUSE` exists, owner kill switch, real account risk (login wall, verification, missing AI-label switch).  
   Everything else is not a reason to idle.

7. **Throughput is the metric.**  
   Videos in queue → continuous motion until the queue is empty or deliberately paused.  
   3 videos in several hours is a failure state. Continuous advancement is the designed state.

## Required Session Startup

Every Claude Code / agent session that touches content, phone, Flow, or rendering must:

1. Read this file (or the skill that points to it).
2. Read current `phone status` and open job list.
3. Identify the longest-blocking current action and immediately start parallel work behind it.
4. Never begin a session in “observe and narrate” mode.

## Parallel Workstreams (always keep at least two alive)

| Stream | Responsibility |
|--------|----------------|
| Phone | Current `phone next` job only |
| Flow / stills | Next batch prompts while phone or render is busy |
| Script / caption | Retries, next titles, next captions |
| Render / export | Current video render + prep for the following one |
| Status | Lightweight `phone status` / queue health every few minutes |

If only one stream is moving, the session is under-optimized.

## Failure Modes That Are Forbidden

- Sitting on one image while the rest of the queue waits
- Type → clear → type loops
- Finishing a job and then waiting for human acknowledgement
- Single-threaded “I’ll do the phone first, then the next thing later”
- Long status updates instead of the next concrete action

## Success Signal

The system is operating correctly when:

- Multiple threads are live
- Phone jobs advance the moment the previous one is closed
- Renders and Flow generations overlap with preparation of the next items
- The only time the system is quiet is when the queue is genuinely empty or the kill switch is on

---

**This is the permanent operating mode.**  
Do not ask for permission to keep moving. Keep moving.
