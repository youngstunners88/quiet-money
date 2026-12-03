"""TikTok posting without the phone: post one passed posting pack to the Quiet Money TikTok account from any machine, a cloud Claude Code
session included, through TikTok's own Content Posting API (Direct Post). Two routes, `[tiktok_cloud] route`:

  composio     (default, $0) TikTok's Content Posting API through Composio, which holds the OAuth tokens and refreshes them (rule 11: no token
               of ours in any file). Composio has no managed TikTok app, so the connection uses the owner's own TikTok developer app. Until
               TikTok audits that app, every post is SELF_ONLY and the account must be private at posting time (TikTok's rule), so public
               posting waits for the audit.
  upload_post  (paid, opt-in) Upload-Post's already-approved app posts publicly as the connected account. $16-24 a month for a plan with
               TikTok; each post is ledgered and capped by `[tiktok_cloud] daily_usd`.

The browser route (a signed-in cloud browser on tiktok.com) was measured against the rules and rejected: TikTok's terms and bot detection put
the account at risk. The phone lane (faceless/phone.py) stays as the fallback.

Every post passes one gate, the same rules the phone lane follows: state/PAUSE, the caption lint (faceless/ttpolicy.py, also the script behind
the video), at most five hashtags, no link in the caption, the AI-generated label ON (is_aigc), the "Your brand" disclosure when the caption
promotes our own offer, the connected account must be quiet.money28, the pack must not be posted already (state/phone/receipts.jsonl, shared
with the phone lane), and today's TikTok count must be under the cap. A public post is written to the same receipts the phone lane writes, so
`phone status`, `cash` and `hq` count it. A private test post is logged in state/tiktok-cloud/log.jsonl only, so the real post still happens.

    python -m faceless.tiktok_cloud status
    python -m faceless.tiktok_cloud check REF                 # REF: an engine job id or a pack folder distribution/queue/<day>/slot<N>-<pillar>
    python -m faceless.tiktok_cloud post REF [--private-test]
    python -m faceless.tiktok_cloud result REF                # finish a post whose processing outlasted the post call
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from faceless import config, ledger, phone, safety, ttpolicy
from faceless.config import STUDIO
from faceless.fsutil import read_jsonl, write_atomic
from faceless.providers import ProviderError, ProviderUnavailable, http

LOG = STUDIO / "state" / "tiktok-cloud" / "log.jsonl"
PROVIDER = "tiktok-cloud"
UPLOAD_POST = "https://api.upload-post.com/api"
REACH = {"tiktok": "https://open.tiktokapis.com/v2/", "composio": "https://backend.composio.dev/", "upload_post": "https://api.upload-post.com/",
         "github": "https://github.com/"}
HASHTAG = re.compile(r"(?<![\w#])#\w+")
EXPIRED = ("access_token_invalid", "token_expired", "expired", "invalid_grant", "401")
FORMATS = {"mov,mp4,m4a,3gp,3g2,mj2", "matroska,webm", "mp4", "mov", "webm"}
CODECS = {"h264", "hevc", "vp8", "vp9"}
DONE = "PUBLISH_COMPLETE"


def cfg() -> dict:
    c = {"route": "composio", "account": "quiet.money28", "daily_cap": 5, "max_hashtags": 5, "daily_usd": 1.0, "usd_per_post": 0.16,
         "upload_post_user": "", "poll_seconds": 90}
    c.update(config.load().get("tiktok_cloud", {}))
    c["daily_cap"] = min(int(c["daily_cap"]), int(phone.cfg()["caps"].get("tiktok", 5)))    # never above what the owner set for the phone lane
    return c


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ------------------------------------------------------------------ which pack, which video, which caption

def _local(p: str | Path) -> Path:
    """A path a job file recorded on another machine (/home/user/quiet-money/distribution/...) as a path in this checkout."""
    m = re.search(r"(?:^|/)((?:distribution|production)/.*)$", str(p))
    return STUDIO / m.group(1) if m else Path(p)


def find(ref: str) -> dict:
    """{key, day, pack, video} for an engine job id or a pack folder. key is the engine job id, the key the phone lane's receipts use."""
    from faceless.state import all_jobs
    ref = str(ref).strip().rstrip("/")
    as_dir = (STUDIO / ref).resolve() if not Path(ref).is_absolute() else Path(ref).resolve()
    queue = (STUDIO / "distribution" / "queue").resolve()
    for j in all_jobs():
        folder = (j.artifacts.get("publish") or {}).get("local", {}).get("folder")
        pack = _local(folder).resolve() if folder else None
        if j.id == ref or (pack and pack == as_dir):
            if not j.scores.get("passed"):
                raise ValueError(f"{j.id} did not pass the gauntlet; it is never posted")
            if not pack or not pack.is_relative_to(queue) or not (pack / "POST.md").is_file():
                raise ValueError(f"{j.id} has no posting pack with a POST.md in this checkout")
            video = next((v for v in (pack / "video.mp4", _local(j.artifacts.get("video") or "")) if v.is_file()), None)
            return {"key": j.id, "day": j.day, "pack": pack, "video": video}
    raise ValueError(f"no passed job or pack matches {ref[:80]!r} (give an engine job id or distribution/queue/<day>/slot<N>-<pillar>)")


def _clean_env() -> dict:
    return {k: v for k, v in os.environ.items() if not any(m in k.upper() for m in ("KEY", "TOKEN", "SECRET"))}


def _git(*args: str, timeout: int = 600) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=STUDIO, capture_output=True, timeout=timeout, env=_clean_env())


def media_branch_video(key: str, out_dir: Path, fetch: bool = True) -> Path | None:
    """A cloud checkout has no rendered video (media is gitignored); the phone lane stages each TikTok video on the media branch
    (out/<day>/<day>-tiktok-<key>/). Fetch that branch without its files (--filter=blob:none: the tip holds ~650 MB of videos, and a fresh
    cloud clone would download all of it) and let `git show` pull only this one video. None when it was never staged."""
    branch = phone.cfg()["branch"]
    if fetch:
        _git("fetch", "--filter=blob:none", "--depth", "1", "origin", f"{branch}:refs/remotes/origin/{branch}")
    ls = _git("ls-tree", "-r", "--name-only", f"origin/{branch}", "out/", timeout=120)
    if ls.returncode:
        return None
    slug = phone.job_id("tiktok", "0000-00-00", key)[len("0000-00-00-tiktok-"):]
    hits = sorted(p for p in ls.stdout.decode().splitlines() if p.endswith(".mp4") and p.split("/")[-2].endswith(f"-tiktok-{slug}"))
    if not hits:
        return None
    blob = _git("show", f"origin/{branch}:{hits[-1]}", timeout=300)
    if blob.returncode or not blob.stdout:
        return None
    out = out_dir / "video.mp4"
    out.write_bytes(blob.stdout)
    return out


def caption(pack: Path) -> tuple[str, list[str]]:
    """The pack's TikTok caption with the disclaimer, at most [tiktok_cloud] max_hashtags hashtags (the first ones are kept), and problems."""
    text = phone.short_texts((pack / "POST.md").read_text(encoding="utf-8"))["tiktok"]
    problems = []
    if not text.strip():
        return "", ["the pack has no TikTok caption"]
    keep, seen = int(cfg()["max_hashtags"]), []

    def cut(m: re.Match) -> str:
        if m.group(0).lower() in seen or len(seen) >= keep:
            return ""
        seen.append(m.group(0).lower())
        return m.group(0)
    text = HASHTAG.sub(cut, text)
    text = "\n".join(re.sub(r"[ \t]{2,}", " ", ln).rstrip() for ln in text.splitlines())
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if re.search(r"https?://|www\.", text, re.I):
        problems.append("a link in the caption (not tappable on TikTok; the offer is 'link in bio')")
    if len(re.findall(r"link in bio", text, re.I)) > 1:
        problems.append("more than one offer line (one offer per video)")
    if len(text) > 2200:
        problems.append(f"caption is {len(text)} characters (TikTok allows 2200)")
    return text, problems


def probe(video: Path) -> dict:
    """TikTok's Direct Post limits: MP4/MOV/WebM, H.264/H.265/VP8/VP9, 23-60 fps, 360-4096 px each side, at most 4 GB."""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=codec_name,width,height,avg_frame_rate",
                        "-show_entries", "format=format_name,duration,size", "-of", "json", str(video)], capture_output=True, text=True, timeout=60,
                       env=_clean_env())
    d = json.loads(r.stdout or "{}")
    s, f = (d.get("streams") or [{}])[0], d.get("format") or {}
    num, _, den = str(s.get("avg_frame_rate", "0/1")).partition("/")
    fps = float(num) / float(den or 1) if float(den or 1) else 0.0
    spec = {"format": f.get("format_name"), "codec": s.get("codec_name"), "width": int(s.get("width") or 0), "height": int(s.get("height") or 0),
            "fps": round(fps, 2), "seconds": round(float(f.get("duration") or 0), 1), "bytes": int(f.get("size") or video.stat().st_size)}
    bad = []
    if spec["format"] not in FORMATS:
        bad.append(f"container {spec['format']} (MP4, MOV or WebM)")
    if spec["codec"] not in CODECS:
        bad.append(f"codec {spec['codec']} (H.264, H.265, VP8 or VP9)")
    if not 23 <= spec["fps"] <= 60:
        bad.append(f"{spec['fps']} fps (23-60)")
    if not (360 <= spec["width"] <= 4096 and 360 <= spec["height"] <= 4096):
        bad.append(f"{spec['width']}x{spec['height']} (360-4096 px each side)")
    if not 0 < spec["seconds"] <= 600:
        bad.append(f"{spec['seconds']} s (up to 10 minutes; the account's own limit is checked when posting)")
    if spec["bytes"] > 4 * 2**30:
        bad.append("over 4 GB")
    spec["problems"] = bad
    return spec


# ------------------------------------------------------------------ the shared record

def _log() -> list[dict]:
    return read_jsonl(LOG)


def _log_add(row: dict) -> dict:
    row = {"at": now(), **row}
    write_atomic(LOG, "".join(json.dumps(r) + "\n" for r in _log() + [row]))
    return row


def in_flight(key: str) -> dict | None:
    """The last attempt at this key when it was sent and never finished: posting again could make a second copy."""
    rows = [r for r in _log() if r.get("key") == key]
    return rows[-1] if rows and rows[-1].get("state") == "sent" else None


def posted_today() -> int:
    return phone.done_today("tiktok")


def _receipt(key: str, url: str, note: str) -> dict:
    """A public post goes into state/phone/receipts.jsonl as a TikTok post, so the phone lane never posts it again and the counts stay right."""
    job = next((j for j in phone.jobs() if j.get("kind") == "tiktok" and j.get("key") == key), None)
    if job is None:
        job = phone.add("tiktok", config.today_utc().isoformat(), key, {"text": "(posted by tiktok_cloud)", "ai_label": "AI-generated content: on", "route": "cloud"})
    return phone.record(job["id"], "posted", url=url, note=note, ai_label=True)


# ------------------------------------------------------------------ the gate

def check(ref: str, *, private_test: bool = False, fetch: bool = True, tmp: Path | None = None) -> dict:
    """Everything that decides whether this pack may go out now, without posting. ok=True means post() would send it."""
    c = cfg()
    p = find(ref)
    own = tmp is None
    tmp = tmp or Path(tempfile.mkdtemp(prefix="tiktok-"))
    problems = []
    if why := safety.paused():
        problems.append(f"paused: {why}")
    text, cap_problems = caption(p["pack"])
    problems += cap_problems
    problems += phone._risky_wording({"text": text, "key": p["key"]})       # caption and the script behind the video, as the phone lane checks
    if phone.already(p["key"], "tiktok"):
        problems.append("already posted to TikTok (state/phone/receipts.jsonl)")
    if (f := in_flight(p["key"])) and not private_test:
        problems.append(f"a post of this pack is still processing ({f.get('ref')}); run result first")
    if not private_test and posted_today() >= c["daily_cap"]:
        problems.append(f"today's TikTok cap of {c['daily_cap']} is reached")
    video = p["video"]
    if video is None:
        video = media_branch_video(p["key"], tmp, fetch=fetch)
    spec = probe(video) if video else {"problems": ["no video: not in the pack, not rendered here, not staged on the media branch"]}
    problems += spec["problems"]
    if own:
        shutil.rmtree(tmp, ignore_errors=True)
    hashtags = HASHTAG.findall(text)
    return {"ok": not problems, "key": p["key"], "pack": str(p["pack"].relative_to(STUDIO)), "video": str(video) if video else None, "spec": spec,
            "caption": text, "hashtags": hashtags, "ai_label": True, "brand_disclosure": ttpolicy.needs_commercial_disclosure(text),
            "posted_today": posted_today(), "cap": c["daily_cap"], "route": c["route"], "problems": problems}


def labels(payload: dict) -> dict:
    """The last look before anything is sent: the AI label must be on, and a caption that promotes our offer must carry 'Your brand'."""
    if payload.get("is_aigc") is not True:
        raise ProviderError("tiktok_cloud: the AI-generated label is not on; nothing was sent (rule 4)")
    if ttpolicy.needs_commercial_disclosure(payload.get("caption", "")) and payload.get("brand_organic_toggle") is not True:
        raise ProviderError("tiktok_cloud: the caption promotes our offer but the 'Your brand' disclosure is off; nothing was sent")
    return payload


# ------------------------------------------------------------------ route: composio (TikTok Content Posting API, Direct Post)

def _ct():
    from faceless.providers import composio_tools as ct
    return ct


def _exec(slug: str, args: dict, job: str | None = None) -> dict:
    """One Composio call. An expired TikTok token gets one more try (Composio refreshes it from the refresh token it holds); a second
    refusal means the owner reconnects TikTok, never that we hold or rotate a token ourselves."""
    ct = _ct()
    try:
        return ct.execute(slug, args, job=job)["data"]
    except ProviderUnavailable:
        raise
    except ProviderError as e:
        if not any(w in str(e).lower() for w in EXPIRED):
            raise
    try:
        return ct.execute(slug, args, job=job)["data"]
    except ProviderError as e:
        raise ProviderUnavailable("tiktok_cloud: the TikTok token was refused twice; reconnect TikTok in Composio "
                                  "(`python -m faceless composio connect tiktok`)") from e


def _find(d, field: str):
    """A field from a Composio reply, wherever the wrapper put it (data, data.data, response_data...)."""
    if isinstance(d, dict):
        if field in d:
            return d[field]
        d = list(d.values())
    if isinstance(d, list):
        for v in d:
            if (hit := _find(v, field)) is not None:
                return hit
    return None


def composio_account() -> dict:
    ct = _ct()
    if "tiktok" not in ct.connected_toolkits():
        raise ProviderUnavailable("tiktok_cloud: TikTok is not connected in Composio (owner checklist, skill faceless-tiktok-cloud)")
    d = _exec("TIKTOK_QUERY_CREATOR_INFO", {})
    return {"username": str(_find(d, "creator_username") or ""), "privacy_options": list(_find(d, "privacy_level_options") or []),
            "max_seconds": int(_find(d, "max_video_post_duration_sec") or 0)}


def _composio_post(video: Path, text: str, brand: bool, privacy: str, key: str) -> dict:
    payload = labels({"file_to_upload": str(video), "caption": text, "publish": True, "privacy_level": privacy, "is_aigc": True,
                      "brand_organic_toggle": brand, "brand_content_toggle": False, "disable_comment": False, "disable_duet": False,
                      "disable_stitch": False})
    d = _exec("TIKTOK_UPLOAD_VIDEO", payload, job=key)
    pid = str(_find(d, "publish_id") or "")
    if not pid:
        raise ProviderError("tiktok_cloud: TikTok returned no publish_id")
    return {"ref": pid}


def _composio_status(ref: str) -> dict:
    d = _exec("TIKTOK_FETCH_PUBLISH_STATUS", {"publish_id": ref})
    status = str(_find(d, "status") or "")
    ids = _find(d, "publicaly_available_post_id") or _find(d, "publicly_available_post_id") or []
    return {"status": status, "done": status == DONE, "failed": status == "FAILED", "reason": str(_find(d, "fail_reason") or ""),
            "post_id": str(ids[0]) if isinstance(ids, list) and ids else ""}


# ------------------------------------------------------------------ route: upload_post (paid, opt-in)

def _up_key() -> str:
    k = config.env("UPLOAD_POST_API_KEY")
    if not k:
        raise ProviderUnavailable("tiktok_cloud: UPLOAD_POST_API_KEY is not in the environment")
    return k


def _up_user() -> str:
    u = str(cfg()["upload_post_user"] or config.env("UPLOAD_POST_USER") or "")
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", u):
        raise ProviderUnavailable("tiktok_cloud: no Upload-Post profile ([tiktok_cloud] upload_post_user or UPLOAD_POST_USER)")
    return u


def upload_post_account() -> dict:
    r = http().get(f"{UPLOAD_POST}/uploadposts/users/{_up_user()}", headers={"Authorization": f"Apikey {_up_key()}"}, timeout=30)
    if r.status_code != 200:
        raise ProviderError(f"tiktok_cloud: Upload-Post profile HTTP {r.status_code}")
    tk = _find(r.json(), "social_accounts") or {}
    tk = tk.get("tiktok") if isinstance(tk, dict) else None
    if not isinstance(tk, dict):
        raise ProviderUnavailable("tiktok_cloud: no TikTok account on the Upload-Post profile")
    return {"username": str(tk.get("handle") or "").lstrip("@"), "privacy_options": [], "max_seconds": 0, "reauth": bool(tk.get("reauth_required"))}


def _upload_post_post(video: Path, text: str, brand: bool, privacy: str, key: str) -> dict:
    payload = labels({"caption": text, "is_aigc": True, "brand_organic_toggle": brand})
    form = {"user": _up_user(), "platform[]": "tiktok", "title": text, "privacy_level": privacy, "post_mode": "DIRECT_POST",
            "is_aigc": "true", "brand_organic_toggle": "true" if payload["brand_organic_toggle"] else "false", "async_upload": "true"}
    with open(video, "rb") as f:
        r = http().post(f"{UPLOAD_POST}/upload", data=form, files={"video": ("video.mp4", f, "video/mp4")},
                        headers={"Authorization": f"Apikey {_up_key()}", "Idempotency-Key": key[:64]}, timeout=(30, 900))
    if r.status_code != 200 or not r.json().get("request_id"):
        raise ProviderError(f"tiktok_cloud: Upload-Post refused the upload (HTTP {r.status_code})")
    return {"ref": str(r.json()["request_id"])}


def _upload_post_status(ref: str) -> dict:
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", ref):
        raise ValueError("bad request id")
    r = http().get(f"{UPLOAD_POST}/uploadposts/status", params={"request_id": ref}, headers={"Authorization": f"Apikey {_up_key()}"}, timeout=30)
    d = r.json() if r.status_code == 200 else {}
    status, url = str(d.get("status", "")), str(_find(d, "post_url") or "")
    inbox = bool(_find(d, "fallback_to_inbox"))
    return {"status": status, "done": status == "completed" and not inbox, "failed": status in ("failed", "not_found") or inbox,
            "reason": "went to the TikTok inbox, not the profile" if inbox else str(_find(d, "error") or ""), "post_id": "", "url": url}


ROUTES = {"composio": (composio_account, _composio_post, _composio_status),
          "upload_post": (upload_post_account, _upload_post_post, _upload_post_status)}


def _route():
    r = cfg()["route"]
    if r not in ROUTES:
        raise ProviderError(f"tiktok_cloud: unknown route {r!r} (composio or upload_post)")
    return ROUTES[r]


# ------------------------------------------------------------------ status, post, result

def reach(timeout: float = 10) -> dict:
    """Can this machine's network reach the hosts posting needs? (The Flow lane failed in the cloud exactly here.)"""
    out = {}
    for name, url in REACH.items():
        try:
            out[name] = f"HTTP {http().head(url, timeout=timeout, allow_redirects=False).status_code}"
        except Exception as e:  # noqa: BLE001 - a blocked host is the answer, not a crash
            out[name] = f"unreachable: {type(e).__name__}"
    return out


def status(probe_hosts: bool = True) -> dict:
    c = cfg()
    acct, err = None, None
    try:
        acct = _route()[0]()
    except Exception as e:  # noqa: BLE001 - status reports what is missing instead of failing
        err = f"{type(e).__name__}: {str(e)[:200]}"
    keys = {"composio": bool(config.env("COMPOSIO_API_KEY", "COMPOSIO_API")), "upload_post": bool(config.env("UPLOAD_POST_API_KEY"))}
    return {"route": c["route"], "key_present": keys, "account": acct, "expected_account": c["account"],
            "account_ok": bool(acct and acct["username"] == c["account"]), "account_error": err,
            "can_post_public": bool(acct and ("PUBLIC_TO_EVERYONE" in acct["privacy_options"] or c["route"] == "upload_post")),
            "posted_today": posted_today(), "cap": c["daily_cap"], "paused": safety.paused(),
            "spent_today_usd": round(ledger.used_usd(PROVIDER), 4), "daily_usd": c["daily_usd"] if c["route"] == "upload_post" else 0,
            "reach": reach() if probe_hosts else None}


def post(ref: str, *, private_test: bool = False, poll=None, sleep=time.sleep) -> dict:
    """Post one pack. Public unless private_test (a SELF_ONLY test that does not count as the pack's post)."""
    c = cfg()
    tmp = Path(tempfile.mkdtemp(prefix="tiktok-"))
    try:
        return _post(ref, c, tmp, private_test, poll, sleep)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _post(ref: str, c: dict, tmp: Path, private_test: bool, poll, sleep) -> dict:
    rep = check(ref, private_test=private_test, tmp=tmp)
    if not rep["ok"]:
        return {**rep, "posted": False}
    usd = float(c["usd_per_post"]) if c["route"] == "upload_post" else 0.0
    safety.guard("tiktok_cloud", usd)                                       # a pause or the studio ceiling stops it here
    if usd and not ledger.allow_usd(PROVIDER, usd, float(c["daily_usd"])):
        raise ProviderUnavailable(f"tiktok_cloud: today's cap ${c['daily_usd']} is used")
    get_account, send, get_status = _route()
    acct = get_account()
    if acct["username"] != c["account"]:
        raise ProviderError(f"tiktok_cloud: connected TikTok account is {acct['username'] or 'unknown'!r}, not {c['account']!r}; nothing was sent")
    if acct.get("max_seconds") and rep["spec"]["seconds"] > acct["max_seconds"]:
        raise ProviderError(f"tiktok_cloud: video is {rep['spec']['seconds']} s, the account allows {acct['max_seconds']} s")
    opts = acct.get("privacy_options") or []
    privacy = "SELF_ONLY" if private_test else "PUBLIC_TO_EVERYONE"
    if opts and privacy not in opts:
        raise ProviderUnavailable(f"tiktok_cloud: TikTok offers this app only {opts}; public posting waits for the app audit "
                                  "(a private test is post --private-test)")
    sent = send(Path(rep["video"]), rep["caption"], rep["brand_disclosure"], privacy, rep["key"])
    if usd:
        ledger.spend_usd(PROVIDER, usd, job=rep["key"])
    _log_add({"key": rep["key"], "route": c["route"], "state": "sent", "ref": sent["ref"], "privacy": privacy, "test": private_test})
    out = result(rep["key"], poll=poll, sleep=sleep, wait=float(c["poll_seconds"]))
    return {**rep, **out, "posted": out["state"] in ("posted", "private")}


def result(ref: str, *, poll=None, sleep=time.sleep, wait: float = 0.0) -> dict:
    """The outcome of the last send of this pack. A finished public post writes the shared receipt; a failure frees the pack for a retry."""
    key = find(ref)["key"] if not in_flight(ref) else ref
    row = in_flight(key)
    if not row:
        last = [r for r in _log() if r.get("key") == key]
        return {"key": key, "state": last[-1]["state"] if last else "never sent"}
    get_status = poll or _route()[2]
    t0, delay = time.monotonic(), 5.0
    while True:
        st = get_status(row["ref"])
        if st["done"] or st["failed"] or time.monotonic() - t0 >= wait:
            break
        sleep(delay)
        delay = min(delay * 2, 30.0)
    if st["failed"]:
        _log_add({**{k: row[k] for k in ("key", "route", "ref", "privacy", "test")}, "state": "failed", "reason": st["reason"][:200]})
        return {"key": key, "state": "failed", "reason": st["reason"]}
    if not st["done"]:
        return {"key": key, "state": "processing", "ref": row["ref"], "next": "run tiktok_result for this pack in a minute"}
    url = st.get("url") or (f"https://www.tiktok.com/@{cfg()['account']}/video/{st['post_id']}" if st.get("post_id") else "")
    state = "private" if row.get("test") else "posted"
    _log_add({**{k: row[k] for k in ("key", "route", "ref", "privacy", "test")}, "state": state, "url": url})
    if state == "posted":
        _receipt(key, url, f"cloud route {row['route']}, {row['privacy']}")
    return {"key": key, "state": state, "url": url, "privacy": row["privacy"]}


def main(argv: list[str]) -> int:
    config.load_keys()
    if not argv or argv[0] == "status":
        print(json.dumps(status(), indent=1, default=str))
        return 0
    if len(argv) < 2 or argv[0] not in ("check", "post", "result"):
        print(__doc__)
        return 2
    if argv[0] == "check":
        rep = check(argv[1], private_test="--private-test" in argv)
    elif argv[0] == "post":
        rep = post(argv[1], private_test="--private-test" in argv)
    else:
        rep = result(argv[1], wait=float(cfg()["poll_seconds"]))
    print(json.dumps(rep, indent=1, default=str))
    return 0 if rep.get("ok", True) and rep.get("state") != "failed" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
