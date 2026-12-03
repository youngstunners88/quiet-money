"""quiet-tiktok: every post passes the phone lane's gate (pause, cap, lint, never twice, AI label, brand disclosure, account), a public post lands in
the phone lane's receipts, a private test does not, an expired token gets one retry and then a reconnect message, and no key reaches a reply."""

import json
import shutil
import subprocess

import pytest

from faceless import config, phone, safety, tiktok_cloud as tc, tiktok_mcp
from faceless.providers import ProviderError, ProviderUnavailable

CAPTION = "Where your paycheck goes before you see it.\n\nFree reset checklist: link in bio.\n\n#money #budget #personalfinance #saving #bills #habits #extra"
SPEC = {"format": "mov,mp4,m4a,3gp,3g2,mj2", "codec": "h264", "width": 1080, "height": 1920, "fps": 30.0, "seconds": 66.0, "bytes": 1000, "problems": []}


class FakeComposio:
    def __init__(self, username="quiet.money28", options=("PUBLIC_TO_EVERYONE", "MUTUAL_FOLLOW_FRIENDS", "SELF_ONLY"), statuses=("PUBLISH_COMPLETE",),
                 fail_first=None, connected=True):
        self.calls, self.username, self.options, self.statuses = [], username, list(options), list(statuses)
        self.fail_first, self.connected = list(fail_first or []), connected

    def connected_toolkits(self):
        return {"tiktok": "ca_1"} if self.connected else {}

    def execute(self, slug, args, job=None):
        self.calls.append((slug, args))
        if self.fail_first:
            raise ProviderError(f"{slug} failed (log x): {self.fail_first.pop(0)}")
        if slug == "TIKTOK_QUERY_CREATOR_INFO":
            return {"data": {"data": {"creator_username": self.username, "privacy_level_options": self.options, "max_video_post_duration_sec": 600}}}
        if slug == "TIKTOK_UPLOAD_VIDEO":
            return {"data": {"publish_id": "v_pub_123"}}
        if slug == "TIKTOK_FETCH_PUBLISH_STATUS":
            st = self.statuses.pop(0) if len(self.statuses) > 1 else self.statuses[0]
            return {"data": {"data": {"status": st, "publicaly_available_post_id": [7444] if st == "PUBLISH_COMPLETE" else [],
                                      "fail_reason": "file_format_check_failed" if st == "FAILED" else ""}}}
        raise AssertionError(slug)

    def sent(self):
        return [a for s, a in self.calls if s == "TIKTOK_UPLOAD_VIDEO"]


@pytest.fixture
def desk(tmp_path, monkeypatch):
    monkeypatch.setitem(config.load(), "tiktok_cloud", {"route": "composio", "account": "quiet.money28", "daily_cap": 5, "poll_seconds": 0})
    monkeypatch.setitem(config.load(), "safety", {"daily_usd_ceiling": 3.0})
    monkeypatch.setattr(safety, "paused", lambda: None)
    monkeypatch.setattr(phone, "home", lambda: tmp_path / "phone")
    monkeypatch.setattr(tc, "LOG", tmp_path / "tiktok-cloud" / "log.jsonl")
    pack = tmp_path / "pack"
    pack.mkdir()
    (pack / "POST.md").write_text(f"# Slot 2\n\n## TikTok / Instagram caption\n{CAPTION}\n\n## Checklist\n- x\n")
    video = pack / "video.mp4"
    video.write_bytes(b"\0" * 1000)
    found = {"key": "2026-12-03-s2-math-where-your-paycheck-goes", "day": "2026-12-03", "pack": pack, "video": video}
    monkeypatch.setattr(tc, "find", lambda ref: dict(found))
    monkeypatch.setattr(tc, "probe", lambda v: dict(SPEC))
    monkeypatch.setattr(tc.phone, "_risky_wording", lambda job: [f"risky TikTok wording, rewrite first: {h}" for h in ("bleeds",) if h in job["text"]])
    monkeypatch.setattr(tc, "STUDIO", tmp_path)
    fake = FakeComposio()
    monkeypatch.setattr(tc, "_ct", lambda: fake)
    return fake, found, pack


def _receipts():
    return phone.receipts()


def test_a_public_post_has_the_labels_five_hashtags_and_lands_in_the_phone_receipts(desk):
    fake, found, _ = desk
    rep = tc.post("2026-12-03-s2-math-where-your-paycheck-goes", sleep=lambda s: None)
    assert rep["posted"] and rep["state"] == "posted" and rep["url"].endswith("/@quiet.money28/video/7444")
    [sent] = fake.sent()
    assert sent["is_aigc"] is True and sent["brand_organic_toggle"] is True and sent["privacy_level"] == "PUBLIC_TO_EVERYONE"
    assert sent["brand_content_toggle"] is False and "#extra" not in sent["caption"] and len(tc.HASHTAG.findall(sent["caption"])) == 5
    assert "Education, not financial advice." in sent["caption"] and "http" not in sent["caption"]
    [r] = _receipts()
    assert r["kind"] == "tiktok" and r["key"] == found["key"] and r["result"] == "posted" and r["ai_label"] is True
    assert phone.already(found["key"], "tiktok")
    again = tc.post(found["key"], sleep=lambda s: None)                      # never twice, whichever lane posted it
    assert not again["posted"] and any("already posted" in p for p in again["problems"]) and len(fake.sent()) == 1


def test_pause_stops_before_anything_is_sent(desk, monkeypatch):
    fake, found, _ = desk
    monkeypatch.setattr(safety, "paused", lambda: "owner said stop")
    rep = tc.post(found["key"], sleep=lambda s: None)
    assert not rep["posted"] and "paused" in rep["problems"][0] and fake.calls == []


def test_the_days_cap_counts_phone_posts_too(desk):
    fake, _, _ = desk
    for i in range(5):
        job = phone.add("tiktok", "2026-12-03", f"other-{i}", {"text": "x"})
        phone.record(job["id"], "posted", ai_label=True)
    rep = tc.post("x", sleep=lambda s: None)
    assert not rep["posted"] and any("cap of 5" in p for p in rep["problems"]) and fake.sent() == []


def test_a_caption_that_fails_the_lint_is_not_sent(desk):
    fake, _, pack = desk
    (pack / "POST.md").write_text("## TikTok / Instagram caption\nEvery month something quietly bleeds you.\n#money\n")
    rep = tc.check("x")
    assert not rep["ok"] and "bleeds" in rep["problems"][0]
    assert not tc.post("x", sleep=lambda s: None)["posted"] and fake.sent() == []


def test_a_link_in_the_caption_or_two_offers_are_refused(desk):
    _, _, pack = desk
    (pack / "POST.md").write_text("## TikTok / Instagram caption\nSee https://example.com\nKit: link in bio. Checklist: link in bio.\n#money\n")
    probs = tc.check("x")["problems"]
    assert any("a link in the caption" in p for p in probs) and any("one offer" in p for p in probs)


def test_the_ai_label_and_the_brand_disclosure_are_checked_last(desk):
    with pytest.raises(ProviderError, match="AI-generated label"):
        tc.labels({"caption": "plain", "is_aigc": False})
    with pytest.raises(ProviderError, match="Your brand"):
        tc.labels({"caption": "Free checklist: link in bio.", "is_aigc": True, "brand_organic_toggle": False})
    assert tc.labels({"caption": "plain words", "is_aigc": True})["is_aigc"] is True


def test_a_payload_without_the_ai_label_never_leaves(desk, monkeypatch):
    fake, found, _ = desk
    real = tc.labels
    monkeypatch.setattr(tc, "labels", lambda p: real({**p, "is_aigc": False}))   # a future edit that drops the flag
    with pytest.raises(ProviderError, match="AI-generated label"):
        tc.post(found["key"], sleep=lambda s: None)
    assert fake.sent() == [] and _receipts() == []


def test_the_wrong_account_is_refused(desk):
    fake, found, _ = desk
    fake.username = "someone.else"
    with pytest.raises(ProviderError, match="not 'quiet.money28'"):
        tc.post(found["key"], sleep=lambda s: None)
    assert fake.sent() == []


def test_an_expired_token_gets_one_retry_then_a_reconnect_message(desk, monkeypatch):
    fake, found, _ = desk
    fake.fail_first = ["access_token_invalid: The access token is invalid or not found"]
    assert tc.post(found["key"], sleep=lambda s: None)["posted"]            # Composio refreshed it; the second try went through
    fake2 = FakeComposio(fail_first=["access_token_invalid", "access_token_invalid"])
    monkeypatch.setattr(tc, "_ct", lambda: fake2)
    with pytest.raises(ProviderUnavailable, match="reconnect TikTok"):
        tc.composio_account()
    assert fake2.sent() == []


def test_an_unaudited_app_posts_only_a_private_test_that_does_not_count(desk):
    fake, found, _ = desk
    fake.options = ["SELF_ONLY"]
    with pytest.raises(ProviderUnavailable, match="audit"):
        tc.post(found["key"], sleep=lambda s: None)
    assert fake.sent() == []
    rep = tc.post(found["key"], private_test=True, sleep=lambda s: None)
    assert rep["state"] == "private" and fake.sent()[0]["privacy_level"] == "SELF_ONLY" and fake.sent()[0]["is_aigc"] is True
    assert _receipts() == [] and not phone.already(found["key"], "tiktok")   # the real public post still happens later


def test_processing_then_result_finishes_and_a_failure_frees_the_pack(desk, monkeypatch):
    fake, found, _ = desk
    fake.statuses = ["PROCESSING_UPLOAD", "PROCESSING_UPLOAD", "PUBLISH_COMPLETE"]
    rep = tc.post(found["key"], sleep=lambda s: None)
    assert rep["state"] == "processing" and _receipts() == []
    assert any("still processing" in p for p in tc.check(found["key"])["problems"])    # no second copy while the first is in flight
    assert tc.result(found["key"])["state"] == "processing"
    assert tc.result(found["key"])["state"] == "posted" and len(_receipts()) == 1
    monkeypatch.setattr(tc, "_ct", lambda: FakeComposio(statuses=["FAILED"]))
    tc.LOG.unlink()
    phone.home().joinpath("receipts.jsonl").unlink()
    out = tc.post(found["key"], sleep=lambda s: None)
    assert out["state"] == "failed" and "file_format" in out["reason"] and not tc.in_flight(found["key"])


def test_upload_post_route_sends_the_flags_and_an_idempotency_key(desk, monkeypatch):
    _, found, _ = desk
    monkeypatch.setitem(config.load(), "tiktok_cloud", {"route": "upload_post", "account": "quiet.money28", "upload_post_user": "quietmoney",
                                                         "daily_usd": 1.0, "usd_per_post": 0.16, "poll_seconds": 0})
    monkeypatch.setenv("UPLOAD_POST_API_KEY", "test-upload-key-not-real")
    seen = {}

    class R:
        def __init__(self, d, code=200):
            self.d, self.status_code = d, code

        def json(self):
            return self.d

    class S:
        def get(self, url, **kw):
            assert kw["timeout"] and kw["headers"]["Authorization"] == "Apikey test-upload-key-not-real"
            if url.endswith("/users/quietmoney"):
                return R({"success": True, "profile": {"social_accounts": {"tiktok": {"handle": "quiet.money28", "username": "openid"}}}})
            return R({"status": "completed", "results": [{"platform": "tiktok", "post_url": "https://www.tiktok.com/@quiet.money28/video/9"}]})

        def post(self, url, data=None, files=None, headers=None, timeout=None):
            seen.update(data=data, headers=headers, timeout=timeout)
            return R({"success": True, "request_id": "req_1"})
    monkeypatch.setattr(tc, "http", lambda: S())
    rep = tc.post(found["key"], sleep=lambda s: None)
    assert rep["state"] == "posted" and rep["url"].endswith("/video/9")
    assert seen["data"]["is_aigc"] == "true" and seen["data"]["brand_organic_toggle"] == "true" and seen["data"]["privacy_level"] == "PUBLIC_TO_EVERYONE"
    assert seen["headers"]["Idempotency-Key"] == found["key"] and seen["timeout"]
    assert "test-upload-key" not in json.dumps(rep)


def test_status_and_mcp_never_show_a_key(desk, monkeypatch):
    monkeypatch.setenv("COMPOSIO_API_KEY", "test-composio-key-not-real")
    monkeypatch.setattr(tc, "reach", lambda timeout=10: {"tiktok": "HTTP 404"})
    tools = tiktok_mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]
    assert [t["name"] for t in tools] == ["tiktok_status", "tiktok_check", "tiktok_post", "tiktok_result"]
    out = tiktok_mcp.call("tiktok_status", {})
    s = json.loads(out["content"][0]["text"])
    assert s["account_ok"] and s["can_post_public"] and s["key_present"]["composio"] is True and "test-composio" not in out["content"][0]["text"]
    assert tiktok_mcp.call("tiktok_post", {"pack": "../../etc/passwd"})["isError"]
    assert tiktok_mcp.call("tiktok_check", {"job": "x; rm -rf"})["isError"]


def test_git_and_ffprobe_get_no_key(desk, monkeypatch):
    monkeypatch.setenv("SOME_API_KEY", "nope")
    seen, cmds = [], []
    monkeypatch.setattr(tc.subprocess, "run", lambda cmd, **kw: seen.append(kw) or cmds.append(cmd) or subprocess.CompletedProcess(cmd, 1, b"", b""))
    assert tc.media_branch_video("k", desk[2]) is None
    assert seen and all(kw["timeout"] and not any("KEY" in k for k in kw["env"]) for kw in seen)
    assert "--filter=blob:none" in cmds[0]                                   # a cloud clone fetches one video, not the whole media branch


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")
def test_probe_reads_a_real_file_and_flags_what_tiktok_refuses(tmp_path):
    good, small = tmp_path / "good.mp4", tmp_path / "small.mp4"
    for out, size in ((good, "360x640"), (small, "200x200")):
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"color=c=navy:s={size}:r=30:d=1", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                        str(out)], check=True, timeout=60)
    assert tc.probe(good)["problems"] == [] and tc.probe(good)["codec"] == "h264"
    assert any("360-4096" in p for p in tc.probe(small)["problems"])
