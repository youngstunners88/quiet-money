# Claude Code task: give every Short a real thumbnail

## Mission
The short-form pipeline renders a 1080×1920 `cover.jpg` and stops there. It never produces a 16:9 thumbnail,
never puts one in the posting pack, and never sets one on a platform. Long-form already does all three; shorts do not.
Close that gap, the same way long-form does it, without spending money or publishing anything.

## What already exists (read these before writing a line)

| Thing | Where | Note |
|---|---|---|
| `cover_image(first_image, hook, out, accent)` | `faceless/pipeline/render.py:210` | 1080×1920, centre-crop, hook in Montserrat-Black on accent blocks at y=360 |
| render result dict | `faceless/pipeline/render.py:349` | already reports `"cover": str(cover)` |
| `local_pack()` | `faceless/providers/publish.py` (~line 76) | copies `cover.jpg` into the queue folder; copies no thumbnail |
| `upload_post()` | `faceless/providers/publish.py` (~line 86) | posts `video` only. No thumbnail field is sent |
| `ytchannel.set_thumbnail(video_id, path)` | `faceless/ytchannel.py:71` | real, working, resumable JPEG upload. Needs a verified channel |
| long-form precedent | `faceless/longform.py:382` | uploads `folder / "thumbnail.jpg"`, then `set_thumbnail`, and records a refusal instead of failing the upload |

**The gap, stated exactly:** no `thumbnail.jpg` is ever produced; `local_pack` does not copy one; `upload_post`
does not send one; the phone lane has no step that sets a TikTok cover. So every Short posts with whatever frame
the platform picks.

## What to build

### 1. `thumbnail_image(first_image, hook, out, accent)` in `faceless/pipeline/render.py`
- **1280×720**, RGB, JPEG, quality 90, **under 2 MB** (YouTube's limit is 2 MB).
- Same visual law as `cover_image` — reuse the helpers, do not fork the styling: cover-fit the still, hook in
  `Montserrat-Black.ttf` from `Paths.fonts`, accent blocks behind the lines, dark text `#101010`.
- **Type is set in code, never AI-generated letters** — this is a standing rule in `frontcover.py` and it applies here.
- Thumbnail-specific constraints, because this is seen at 120 px wide:
  - The hook must still be readable when the file is scaled to 120 px. Test it, do not assume it.
  - Keep text inside the safe area: no line within 60 px of any edge.
  - **Maximum 6 words on the thumbnail.** If `hook_text` is longer, use a short form (first clause) — the full
    hook still goes on the 9:16 cover. Do not shrink the type to fit a long sentence.
  - If the still is portrait, crop to the subject area, not the centre-blindly; the top third of a 9:16 still is
    usually where the subject is.
- Return the path. Record it in the render result dict as `"thumbnail"`, beside the existing `"cover"`.

### 2. Posting pack carries it
- `local_pack()`: copy `job.artifacts["thumbnail"]` to `folder / "thumbnail.jpg"`, same as the cover.
- `POST.md` checklist: add one line, `- [ ] Thumbnail: upload thumbnail.jpg (choose it, do not let the platform pick)`.

### 3. Set it where the platform allows — and be honest where it does not
- **YouTube (long-form and any video with an id):** call `ytchannel.set_thumbnail(video_id, path)` after upload.
  Copy the long-form pattern exactly: wrap it so a refusal is recorded in the result (`"thumbnail: <reason>"`)
  and **the upload still stands**. Do not let a thumbnail failure fail a post.
- **Upload-Post rail:** before sending anything, check Upload-Post's current API for a thumbnail parameter.
  If one exists, send it. If it does not, do not invent a field name — write a comment saying so and leave a note.
- **TikTok:** the API does not accept a custom cover. The phone lane must do it in the app: add a step to the
  `tiktok` recipe that opens the cover picker and selects a frame at the hook beat. This is a `faceless-phone`
  recipe change, not Python. Say in the recipe what to do if the picker is not present (skip, record it).
- **YouTube Shorts:** custom thumbnails are not reliably available on Shorts. Do not promise it. Attempt it only
  where a video id exists and the platform accepts it, and record the outcome either way.

### 4. A gate in the gauntlet
Add one gate, next to the existing render-spec gates in `faceless/gauntlet.py`:
- the file exists, is JPEG, is exactly 1280×720, is under 2 MB, and is not the 9:16 cover renamed;
- the hook text is legible at 120 px — measure it (render at 120 px wide, check contrast and that the text block
  is not a smear). If measuring is unreliable, at minimum assert the word count and the font size floor.
Name the gate so a hold reads like the others: `thumbnail` with a one-line reason.

### 5. Tests
- A unit test that `thumbnail_image` returns 1280×720, JPEG, under 2 MB, from both a portrait and a landscape still.
- A test that a long hook produces ≤6 words on the thumbnail and does not overflow the safe area.
- A test that a failing `set_thumbnail` leaves the post result with a note and does not raise.
- Run `pytest -q tests` and report the count.

## Constraints (hard)
- **No spending.** No paid image API. The thumbnail is composed from a still the job already has.
- **No publishing, no account actions.** This change only prepares and, where a video is already being uploaded
  under an existing standing order, attaches the file.
- **Do not touch the 9:16 cover.** `cover_image` stays exactly as it is; this is an additional artefact.
- **Do not invent platform capabilities.** If Upload-Post has no thumbnail field, say so in code and in the report.
- Any new user-facing text must pass the existing compliance gates: no financial advice, no promised returns, no
  clickbait the video does not deliver. The thumbnail hook must be a claim the script actually makes.

## Report back
State, in this order: what you added (file:line), the gate name, the test count, whether Upload-Post accepts a
thumbnail and how you verified it, what still cannot be set automatically and why, and anything you chose not to
do. If a platform limitation makes part of this impossible, say it plainly rather than shipping a silent no-op.
