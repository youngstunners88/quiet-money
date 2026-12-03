"""Cloud Flow stills: only Flow CDN URLs for keys we asked for are kept, a run is capped and ledgered, the pause stops it, and the plan resumes."""

import io
import json
from types import SimpleNamespace

import pytest
from PIL import Image

from faceless import config, flow_cloud, flow_mcp, ledger, safety

CDN = "https://flow-content.google/image/abc"


def _jpeg():
    buf = io.BytesIO()
    Image.new("RGB", (768, 1376), "navy").save(buf, "JPEG")
    return buf.getvalue()


def _post(images, status="COMPLETED", calls=None):
    def post(body):
        if calls is not None:
            calls.append(body)
        return SimpleNamespace(status_code=200, json=lambda: {"status": status, "result": {"images": images}, "error": None})
    return post


@pytest.fixture
def desk(tmp_path, monkeypatch):
    monkeypatch.setenv("TINYFISH_API_KEY", "test-key-not-real")
    monkeypatch.setitem(config.load(), "flow_cloud", {"profile_id": "prof_test", "daily_usd": 0.3, "usd_per_run": 0.15, "prompts_per_run": 2})
    monkeypatch.setitem(config.load(), "safety", {"daily_usd_ceiling": 3.0})
    monkeypatch.setattr(safety, "paused", lambda: None)
    plan = tmp_path / "plan.json"
    beats = [{"beat": i, "prompt": f"scene {i}", "file": str(tmp_path / "flow" / f"beat{i:02d}.jpg")} for i in (1, 2, 3)]
    plan.write_text(json.dumps({"videos": [{"slot": 1, "beats": beats}]}))
    return tmp_path, plan


def test_parse_keeps_only_flow_urls_for_asked_keys():
    got = flow_cloud.parse({"images": [{"key": "s1b01", "url": CDN}, {"key": "s1b02", "url": "https://evil.example/x"},
                                       {"key": "zz", "url": CDN}, {"key": "s1b01", "url": CDN + "2"}]}, ["s1b01", "s1b02"])
    assert got == {"s1b01": CDN}
    with pytest.raises(flow_cloud.ProviderError):
        flow_cloud.parse({"error": "signed-out"}, ["s1b01"])


def test_goal_asks_for_image_mode_zero_credits_and_never_a_password():
    g = flow_cloud.goal([("s1b01", "a lighthouse at night")])
    assert "Image (never Video)" in g and "0 credits" in g and "Never type a password" in g and "s1b01: a lighthouse at night" in g


def test_plan_runs_in_chunks_saves_1080x1920_charges_and_resumes(desk):
    tmp, plan = desk
    calls = []
    post = _post([{"key": "s1b01", "url": CDN}, {"key": "s1b02", "url": CDN}, {"key": "s1b03", "url": CDN}], calls=calls)
    rep = flow_cloud.from_plan(str(plan), post=post, fetch=lambda u: (_jpeg(), "image/jpeg"))
    assert rep["saved"] == ["s1b01", "s1b02", "s1b03"] and not rep["missing"]
    assert len(calls) == 2 and calls[0]["profile_id"] == "prof_test" and calls[0]["use_profile"] is True
    assert Image.open(tmp / "flow" / "beat01.jpg").size == (1080, 1920)
    assert ledger.used_usd(flow_cloud.PROVIDER) == pytest.approx(0.30)
    again = flow_cloud.from_plan(str(plan), post=post, fetch=lambda u: (_jpeg(), "image/jpeg"))
    assert again["asked"] == 0                                           # every beat has its file: nothing is run or charged twice


def test_cap_stops_runs_before_any_call(desk, monkeypatch):
    _tmp, plan = desk
    monkeypatch.setitem(config.load(), "flow_cloud", {"profile_id": "prof_test", "daily_usd": 0.1, "usd_per_run": 0.15, "prompts_per_run": 2})
    calls = []
    rep = flow_cloud.from_plan(str(plan), post=_post([], calls=calls), fetch=lambda u: (_jpeg(), "image/jpeg"))
    assert calls == [] and rep["saved"] == [] and len(rep["missing"]) == 3 and "cap" in rep["errors"][0]


def test_pause_stops_runs(desk, monkeypatch):
    monkeypatch.setattr(safety, "paused", lambda: "owner said stop")
    with pytest.raises(Exception, match="paused"):
        flow_cloud.run([("s1b01", "x")], post=_post([]))


def test_mcp_lists_three_tools_and_refuses_a_plan_outside_channel_flow(desk):
    tools = flow_mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]
    assert [t["name"] for t in tools] == ["flow_status", "flow_plan", "flow_stills"]
    r = flow_mcp.call("flow_plan", {"plan": "../etc/passwd"})
    assert r["isError"]
    s = json.loads(flow_mcp.call("flow_status", {})["content"][0]["text"])
    assert s["tinyfish_key"] is True and "test-key" not in json.dumps(s)
