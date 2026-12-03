# Task for Claude Code (web) — paste this into a new session

Repository: `youngstunners88/quiet-money`
Branch: `fix/cloudflare-account-owned-token` (already pushed; contains the work described below)
Read first, in this order: `CLAUDE.md`, `docs/HANDOFF-2026-12-03.md`, `docs/CLAUDE_CODE_THUMBNAILS_PROMPT.md`.

---

Do these in order. Stop and report rather than guess.

1. **Thumbnails.** Follow `docs/CLAUDE_CODE_THUMBNAILS_PROMPT.md` exactly. Short version of the gap:
   `faceless/pipeline/render.py` builds a 1080×1920 `cover.jpg`; `faceless/providers/publish.py`
   `local_pack()` copies it but no thumbnail; `upload_post()` sends no thumbnail field. Add
   `thumbnail_image()` (1280×720, <2 MB, JPEG, ≤6 words, type set in code — never AI lettering),
   carry it through the pack, call `ytchannel.set_thumbnail()` where the platform allows and record a
   refusal in the result instead of failing the upload, and add a `thumbnail` gate to `faceless/gauntlet.py`.
   Mirror `faceless/longform.py:382`, which already does this for long-form.

2. **The Buffett video.** Already done, do not redo: research (`analytics/research/buffett-2026-12-03.md`),
   script (`script-lab/drafts/buffett-estate-2026-12-03.json`), voiceover
   (`production/output/2026-12-03/2026-12-03-s99-story-warren-buffett-left-his-three-ki/voice.wav`, 63.51 s).
   When rendering, pass `--script script-lab/drafts/buffett-estate-2026-12-03.json` so the words and the
   existing voice stand. Do **not** run a bare `make` on this topic: it rewrites the script and the voice with it.

3. **Flow stills.** 33 stills exist in the Flow project
   https://flow.google.com/project/cdb6b69d-51ff-4606-9c6a-4e4e3f638b92 (prompts in
   `state/phone/prompts/buffett-2026-12-03.json`). They are **not** in the repo. For the renderer to use them
   instead of Muapi they must land at `production/cache/flow/<day>/<job-id>/beatNN.jpg` **before** the visuals
   stage runs; `faceless/pipeline/visuals.py:98` reads that path first. The job id only exists once the job is
   created, so: create the job, then place the stills, then run the visuals stage. Downloading them is a manual
   browser step — if you cannot do it, say so.

4. **Report** what you changed (file:line), the test count from `pytest -q tests`, what you could not do and why.

## Hard rules

- Do not publish anything. Do not post to TikTok or YouTube.
- Do not spend money: no paid image API while free Flow stills exist, no model upgrades.
- Use `.venv/bin/python -m faceless ...`; system python lacks Pillow.
- After editing `crew.toml`, delete `state/tmp/instruments-slow.json` (a stale snapshot hides the change).
- Do not touch `~/Documents/Quiet Money/` or the GM-GAME archives.
