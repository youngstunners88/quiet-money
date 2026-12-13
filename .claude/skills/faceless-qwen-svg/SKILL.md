---
name: faceless-qwen-svg
description: Qwen-SVG (QwenLM/Qwen-SVG, research release, arXiv 2612.15631) as a candidate vector-drawing lane for Quiet Money explainers and motion cards. Use when the owner names the Qwen-SVG repo, asks to "use it in the build", or someone wants SVG scenes with timed motion or synthesized sound. Covers what it is, what we have verified, the intake gate it must pass before any install, and the test that decides whether it earns a place.
metadata:
  author: quiet-money
  version: 0.1.0
  status: trial-pending-intake
---

# Qwen-SVG: a candidate for the vector lane

## What it is (from the repo's README, read 2026-12-13)

- Repository: `QwenLM/Qwen-SVG`, default branch `main`, created 2026-12-08, about 3,000 stars, 125 forks.
- Paper: "Qwen-SVG: Unified Vision-Language-Audio Generation via Pure Code Representation", arXiv `2612.15631` (2026).
- The idea: one SVG file holds a picture, its motion, its on-screen text and its sound. Four custom element families:
  - **CodeImage**: shapes as `<path>`, colour as gradients, parts grouped so each can be edited.
  - **CodeVideo**: timed motion through SMIL-style or CSS `@keyframes` transforms.
  - **CodeLanguage**: editable text (`<text>`) and stroke-traced glyphs (`ink`, `median` paths).
  - **CodeAudio**: quantized cosine coefficients per window (`<cosine at=... bins=...>`) and a noise envelope. A JavaScript decoder in the browser turns these into a waveform and decodes speech or music.
- Viewing needs a browser: the scene renders, and the audio decoder runs in JavaScript. Autoplay may be blocked until a click.

## What we have verified

- The README content above, read through the public web. Nothing else.
- We could **not** read the repository's code, install script, licence file or model weights. This session's GitHub access covers `youngstunners88/quiet-money` only, so `QwenLM/Qwen-SVG` returned HTTP 403. Its licence is unknown until someone reads it.
- We have not found a hosted endpoint, API key or model file for it in the environment. The key list does not include a Qwen SVG service.

## Intake gate (required before anything is installed or run)

This is an outside repository, so `faceless-intake` and `/repo-farm/registry.md` apply in full. Before any install:

1. Read the repo the safe way: LICENCE, the install and build scripts, every `postinstall`, every network call, and the model download. Do not run it on the owner's machine.
2. Record the verdict in `repo-farm/registry.md` under PARKED or TRIAL, with the licence and the date.
3. Only then decide whether it gets a trial in the vector lane.

## Where it could fit

- **Vector explainers**: the explainer look (one drawn world, diagrams timed to words). CodeVideo's timed transforms could draw a diagram that builds with the voice. Compare with `faceless-explainer` and `faceless-hyperframes` before choosing.
- **Not for**: the daily five. Nothing here changes the production path. It is a lane, and it never blocks a day's batch.
- **Money and rules still apply**: rule 1 (every number true), rule 3 (no real person's face), rule 14 (timeouts and atomic writes on any network or file code we add).

## The trial test (decides keep or park)

Pick one explainer script from `script-lab/fixed/`, draw it as a single Qwen-SVG file, and render it to MP4 with a headless browser. Keep it only if all of these hold:

1. The render is at least 1080x1920, runs 61 to 72 seconds, and has audible speech from CodeAudio.
2. The gauntlet scores it 80 or more with no hard-gate failure, the same bar as every other video.
3. The build needs no key, no paid call and no new long-running service.
4. A second person can rebuild it from the repo in one command.

If it fails any of the four, park it in `repo-farm/registry.md` with the reason. Do not keep trying variants.

## Status

Trial pending intake. No install, no build step and no pipeline change has been made. The skill exists so the next session starts from the facts above and does not re-read the README from scratch.
