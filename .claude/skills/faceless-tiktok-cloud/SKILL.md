---
name: faceless-tiktok-cloud
description: Post passed Quiet Money packs to TikTok without the owner's phone, from any machine including a cloud Claude Code session, through the quiet-tiktok MCP server (faceless/tiktok_cloud.py). Covers the routes (TikTok Content Posting API via Composio, Upload-Post as a paid opt-in), the gate every post passes, private test posts, and the owner's one-time setup. Use when asked to post to TikTok from the cloud, without the phone, through the API, or when tiktok_status or tiktok_post refuses.
metadata:
  author: quiet-money
  version: 1.0.0
  code: faceless/tiktok_cloud.py, faceless/tiktok_mcp.py
---

# TikTok posting without the phone

## What it is
MCP server `quiet-tiktok` (`.mcp.json`): `tiktok_status`, `tiktok_check` (dry run), `tiktok_post`, `tiktok_result`. The same commands work in a shell:
`python -m faceless.tiktok_cloud status | check REF | post REF [--private-test] | result REF`. REF is an engine job id or a pack folder
`distribution/queue/<day>/slot<N>-<pillar>`. Posting passed videos to TikTok with the AI label on is the standing order (rules 9 and 18): do not ask
before a post the gate lets through.

## Routes (`[tiktok_cloud] route` in studio.toml)
| Route | Cost | Public today? | Needs |
|---|---|---|---|
| `composio` (default) | $0 | No: an unaudited TikTok app posts SELF_ONLY, and only while the account is set to private | the owner's TikTok developer app, its audit, a Composio connection |
| `upload_post` | $16-24 a month | Yes (their app is approved) | the owner's paid plan, `UPLOAD_POST_API_KEY`, `upload_post_user` |
| phone lane (`faceless-phone`) | $0 | Yes | the owner's PC and phone on |
A signed-in cloud browser on tiktok.com was rejected: against TikTok's terms and bot detection puts the account at risk. Never build it.

## The gate (every post, both routes)
state/PAUSE; the caption lint `ttpolicy` on the caption and the script behind the video; no link in the caption and one "link in bio" offer line;
hashtags cut to five; the video against TikTok's specs (MP4/MOV/WebM, H.264/H.265/VP8/VP9, 23-60 fps, 360-4096 px, 4 GB); not posted before
(`state/phone/receipts.jsonl`, shared with the phone lane) and not still processing; today's TikTok count under the cap (phone posts count);
the connected account must be `quiet.money28`; `is_aigc` (AI-generated label) is ON and `brand_organic_toggle` ("Your brand") is ON when the
caption promotes our offer, checked again on the final payload. A refusal names the reason: rewrite (skill `faceless-tiktok-keep-posting`), never route around it.

## Where the video comes from
The pack's `video.mp4` or the render on this machine; in a cloud checkout (media is gitignored) the file the phone lane staged on the `phone-media`
branch (`out/<day>/<day>-tiktok-<job id>/final.mp4`). So `phone queue --stage` must have run where the video was rendered.

## Records
A public post writes a `posted` receipt with `ai_label: true` to `state/phone/receipts.jsonl` (so `phone status`, `cash`, `hq` count it, and the
phone never posts it again). Every attempt is in `state/tiktok-cloud/log.jsonl`. A private test (`--private-test`, SELF_ONLY) is logged there only.
Commit and push both files after posting from a cloud session, so the PC sees them.

## Owner's one-time setup (only the owner can do these; never create accounts or apps, never type their credentials)
Composio route (free):
1. developers.tiktok.com: sign in, create an app (web), add products Login Kit and Content Posting API, turn on Direct Post, request scopes
   `user.info.basic`, `video.upload`, `video.publish`.
2. In Composio's dashboard, create a TikTok auth config with that app's client key and secret (Composio has no managed TikTok app), and
   add Composio's redirect URL to the TikTok app.
3. Run `python -m faceless composio connect tiktok`, open the link, sign in as quiet.money28 and approve.
4. Submit the app for the Content Posting API audit (developers.tiktok.com/application/content-posting-api). TikTok states no duration.
5. Until it passes: a test post needs the account set to private for the minute of the post (TikTok's rule for unaudited apps), then back to public.
Upload-Post route (paid, public at once): sign up at upload-post.com, buy a plan that includes TikTok (Basic $16/mo yearly, $24 monthly),
create a profile, connect TikTok as quiet.money28, put `UPLOAD_POST_API_KEY` in the environment, set `upload_post_user` and `route = "upload_post"`.

## From a cloud Claude Code session
A cloud environment starts with network access "Limited": GitHub and PyPI are allowed, but `open.tiktokapis.com`, `backend.composio.dev` and
`api.upload-post.com` are not, so posting fails there exactly as the Flow lane did until the owner changes the environment (claude.ai/code,
environment settings, code.claude.com/docs/en/cloud-environments):
1. Network access: Limited, and add to Allowed domains: `backend.composio.dev`, `open.tiktokapis.com`, `*.tiktokapis.com`, `api.upload-post.com`
   (only the route in use is needed). If a run then names another blocked host (Composio's file storage), add that one too.
2. Environment variables: `COMPOSIO_API_KEY=...` (the SDK reads it from the environment; anyone who uses the environment can read it), or
   `UPLOAD_POST_API_KEY` for the paid route.
3. Start a new session and run `python -m faceless.tiktok_cloud status`: every `reach` entry must show an HTTP code, not "unreachable".
The video comes from the `phone-media` branch with a blob-less fetch, so a fresh clone downloads only the one video (about 60 MB), not the branch.

## Troubleshooting
- `account_error: TikTok is not connected in Composio`: setup steps 1-3.
- `TikTok offers this app only ['SELF_ONLY']`: the audit has not passed; post `--private-test` or use the phone or Upload-Post.
- `unaudited_client_can_only_post_to_private_accounts`: the account is public; that is expected before the audit.
- `token was refused twice`: reconnect TikTok in Composio. Tokens live with Composio, never in this repo.
- `spam_risk_too_many_posts`: TikTok's own cap (about 15 posts a day per account across all apps); wait.
- `status.reach` shows a host unreachable: that network blocks it; post from the PC instead.
