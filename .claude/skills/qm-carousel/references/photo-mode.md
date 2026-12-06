# TikTok photo mode on the owner's phone (measured 2026-12-06, 1080x2400, TikTok trill)

Home feed never reaches uiautomator idle (video playing): drive by screenshots until the post page.

1. `tools/tt-carousel-post.py ID --stage-only` (slide 01 becomes the newest, top-left tile).
2. Force-stop + launch TikTok, Profile (972,2272): read **@quiet.money28** under the name. Stop if not.
3. Create (540,2272) > gallery thumb (113,2250) > **Photos** tab (860,300).
4. Tick tile circles in slide order: (305,413) (667,413) (1028,413) (305,1052) (667,1052) (1028,1052) (305,1690) ...
   After three ticks a tray appears and the grid scrolls, but the later ticks still land on the right tiles
   (verify the red order badges 1..N on a screenshot). Bottom button reads **Next (N)** at (797,2250).
5. Photo editor: TikTok auto-adds its top recommended sound (chip at (520,284)). Tap the chip for the list
   (tabs Hot / For You / Favorites / Recent); For You row 1 is at (360,1395). Close the sheet by tapping the
   picture (540,500). Remove the sound with the chip's x (736,284). Next (795,2253).
6. Post page: title field (226,598) then description (500,750). Type with `.tmp/typ.py`-style chunks; never
   backslash-escape `?`, `(`, `)` inside the single-quoted `adb input text` (they appear literally).
7. More (540,1998): AI-generated content toggle (922,2016) must turn cyan. Content disclosure and ads (540,1594):
   toggle (945,470), Your brand (978,682), Save (540,2200), "Promotional content" dialog Continue (737,1432).

## Sound vs brand disclosure (the trap)
- With a TikTok library sound attached, turning on **Disclose commercial content** opens a "Music Usage
  Confirmation" dialog: accept only if you hold commercial rights to the sound, else pick from Commercial sounds.
- Setting the disclosure first and then adding a sound does not avoid it: the post page then reads "By posting,
  you agree to our Branded Content Policy and Music Usage Confirmation".
- Claude never accepts that confirmation. Owner decision (SKILL.md "Sound rule"): keep TikTok's auto sound, AI label on,
  disclosure OFF for carousels, captions free-only. So step 7 is only the AI toggle; skip Content disclosure.
