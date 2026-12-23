---
name: qm-carousel
description: Quiet Money TikTok photo carousels - 5-8 shocking Flow images per post, mixed text on purpose (one huge word, speech-bubble comic panels, no words), swiped in TikTok photo mode with a TikTok-recommended sound. Use when the owner asks for carousels, photo posts, slideshows, swipe posts, photo mode, or "images instead of a video" on TikTok.
metadata:
  author: quiet-money
  version: 1.0.0
  code: tools/carousel.py, tools/tt-carousel-post.py
  owner-order: 2026-12-06, new format - shocking images, mixed caption styles, TikTok chooses the song
---

# TikTok photo carousels

## What one post is
- 5-8 slides, 1080x1920 JPG. **Slide 1 is the hook** and gets the strongest image (generate 2 variants, `pick` the best).
  **Last slide is the follow CTA** (mode `cta`: FOLLOW + line + @quiet.money28 pill).
- Text varies on purpose. Each carousel has at least one of each:
  - `word`: one or two huge words (Anton, white, digits and CTA in gold #FFD23F) plus an optional small `sub` line.
  - `bubble`: comic panel (cream gutter, black border) with 1-2 speech balloons, max 28 characters a line.
    The second balloon drops lower right like a reply. Set `at` (balloon top-left) and `tail` (speaker) as frame fractions
    after you have seen the still, so each tail points at the speaker.
  - `none`: the picture alone.
- No music baked in. TikTok's recommended sound is chosen at post time.
- Caption = hook question, 2-3 short lines, "Education, not financial advice.", 3-5 hashtags. Since the 12-06 account strike: **no "link in bio"**
  (set `caption_tail: ""` in the spec), no paid product, no "side hustle", no pinned comment.

## Steps
1. Gate first: load `fucking-stupid`. Duplicate-check topics against every `state/jobs/*.json` title in all checkouts plus the
   TikTok profile grid; run `tools/qm_people.py check` before any real person (rules 23/24). Facts go in a brief in
   `channel/research/` - the linter refuses any number on a slide or in the caption that is not in that brief.
2. Spec per post in `production/carousel/specs/<id>.json` (see the 2026-12-06 batch for examples). One look pack per
   carousel from `tools/visual_range.py pick` (`faceless-visual-range`); never two carousels in one look. If a pack's text
   steers Flow off the subject (aerial-drone's "geometric patterns" gave farm fields), shorten the `look` in the spec.
3. `.venv/bin/python tools/carousel.py lint specs/*.json` must PASS.
4. **Stills: always the dual lane, `qm-flow-dual-lane`** (browser pane Flow + phone Flow from one queue; owner, 2026-12-09).
   The old phone runner (`flow_phone_run.py`) cut prompts to 260 characters by design; `flow_phone_lane.py` types them whole.
   Before any of this, read every slide line against the research brief: lint checks numbers, not sense.
5. `carousel.py sheet` -> look at `raw_sheet.jpg`: no readable text, logos or stock frames, subject matches.
   Set `pick` for the hook and bubble `at`/`tail`, then `carousel.py build` -> `slides/NN.jpg`, `caption.txt`, `sheet.jpg`.
   Look at `sheet.jpg` again: every word and balloon readable at phone size, tails on the speaker.
6. Post (below), then write `production/carousel/<id>/posted.json`.

## Posting in TikTok photo mode (owner's phone, 1080x2400)
- `.venv/bin/python tools/tt-carousel-post.py ID` fills the post and holds before Post; after you have looked at the screenshots,
  `... ID --confirm` posts it. It stages the slides so slide 01 is the
  top-left tile, checks @quiet.money28, ticks tiles, types title + description, checks the AI label, taps Post, writes posted.json.
  `--stage-only` just pushes the slides. Look at the `<id>_after.png` screenshot it saves.
- TikTok: Profile must read **@quiet.money28**. Create (540,2272) > gallery thumb (113,2250) > tick the round circles on the
  tiles in slide order (row 1 circles at y=413, x=305/667/1028; rows every ~638 px) > Next.
- See references/photo-mode.md for the editor, sound, disclosure and AI-label taps measured on the first post.
- Never repost an id that has `posted.json`, except one second run picked by `faceless-tiktok-repost` (`--repost`). One phone driver at a time.

## Sound rule (owner, 2026-12-06)
Owner: "dont search for music let tiktok make the selection. its got something to do with their sense of virality."
Owner on the disclosure clash: "which everworks best" -> decided for carousels:
- Keep the sound TikTok auto-applies in photo mode. Never open search or pick a track.
- AI-generated content label ON.
- "Disclose commercial content" / "Your brand" OFF for carousels, so the Music Usage Confirmation is never accepted.
  Videos (own audio) keep the disclosure as before.
- Condition: carousel captions stay free-only and carry no link line. Never name the paid Reset Kit or
  any paid product in a carousel; if a carousel needs a paid mention, take the mention out instead.
- If the Music Usage Confirmation dialog ever appears: Cancel, never Accept.
- History: carousel 1 (window tax) went live with "Glass Rainfall" and the disclosure on after an unknown driver tapped
  Post (production/carousel/window-tax/posted.json). It stays up unless the owner says otherwise.
