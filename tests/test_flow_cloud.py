"""Cloud Flow stills: one browser session per batch, never saved and always cancelled, minutes ledgered, the cap and pause stop it, a sign-in
or credit problem stops the whole job, only files the driver wrote into its own folder are used, and a plan resumes."""

import json

import pytest
from PIL import Image

from faceless import config, flow_cloud, flow_mcp, ledger, safety


@pytest.fixture
def desk(tmp_path, monkeypatch):
    monkeypatch.setenv("TINYFISH_API_KEY", "test-key-not-real")
    monkeypatch.setitem(config.load(), "flow_cloud", {"backend": "tinyfish", "profile_id": "prof_test", "daily_usd": 0.2,
                                                         "usd_per_minute": 0.002, "batch": 2})
    monkeypatch.setitem(config.load(), "safety", {"daily_usd_ceiling": 3.0})
    monkeypatch.setattr(safety, "paused", lambda: None)
    monkeypatch.setattr(flow_cloud, "JOBS", tmp_path / "jobs")
    monkeypatch.setattr(flow_cloud, "_projects_file", lambda: tmp_path / "flow-projects.json")   # never the owner's real one
    plan = tmp_path / "plan.json"
    beats = [{"beat": i, "prompt": f"scene {i}", "file": str(tmp_path / "flow" / f"beat{i:02d}.jpg")} for i in (1, 2, 3)]
    plan.write_text(json.dumps({"videos": [{"slot": 1, "beats": beats}]}))
    return tmp_path, plan


def _fakes(log, fatal=None, skip=()):
    def opener(profile, key):
        log.append(("open", profile))
        return {"cdp_url": "wss://x", "session_id": "sess"}

    def driver(cdp, rows, out_dir):
        if fatal:
            return [{"fatal": fatal}]
        evs = []
        for k, _p in rows:
            if k in skip:
                evs.append({"key": k, "error": "no image within 180 s"})
                continue
            f = out_dir / f"{k}.img"
            Image.new("RGB", (768, 1376), "navy").save(f, "JPEG")
            evs.append({"key": k, "file": str(f)})
        evs.append({"key": "zz", "file": "/etc/passwd"})                 # a key nobody asked for is ignored
        return evs + [{"done": True}]

    def canceller(profile, key, sid):
        log.append(("cancel", sid))
    return {"opener": opener, "driver": driver, "canceller": canceller}


def test_plan_batches_saves_1080x1920_cancels_every_session_ledgers_and_resumes(desk):
    tmp, plan = desk
    log = []
    rep = flow_cloud.from_plan(str(plan), **_fakes(log))
    assert rep["saved"] == ["s1b01", "s1b02", "s1b03"] and not rep["missing"]
    assert [e[0] for e in log] == ["open", "cancel", "open", "cancel"]  # batch 2 -> two sessions, each cancelled, never saved
    assert Image.open(tmp / "flow" / "beat01.jpg").size == (1080, 1920)
    assert ledger.used_usd(flow_cloud.PROVIDER) > 0
    assert flow_cloud.from_plan(str(plan), **_fakes(log))["asked"] == 0  # every beat has its file: nothing is made twice


def test_a_failed_still_is_missing_not_guessed(desk):
    _tmp, plan = desk
    rep = flow_cloud.from_plan(str(plan), **_fakes([], skip={"s1b02"}))
    assert rep["saved"] == ["s1b01", "s1b03"] and rep["missing"] == ["s1b02"] and "s1b02" in rep["errors"][0]


@pytest.mark.parametrize("fatal", ["signed-out", "not-free"])
def test_sign_in_or_credit_problem_stops_the_job_and_still_cancels(desk, fatal):
    _tmp, plan = desk
    log = []
    rep = flow_cloud.from_plan(str(plan), **_fakes(log, fatal=fatal))
    assert rep["saved"] == [] and len(rep["missing"]) == 3 and fatal in rep["errors"][0]
    assert log == [("open", "prof_test"), ("cancel", "sess")]            # stopped after the first session


def test_cap_and_pause_stop_before_a_session_opens(desk, monkeypatch):
    _tmp, plan = desk
    monkeypatch.setitem(config.load(), "flow_cloud", {"backend": "tinyfish", "profile_id": "prof_test", "daily_usd": 0.001,
                                                         "usd_per_minute": 0.002, "batch": 2})
    log = []
    rep = flow_cloud.from_plan(str(plan), **_fakes(log))
    assert log == [] and "cap" in rep["errors"][0]
    monkeypatch.setattr(safety, "paused", lambda: "owner said stop")
    with pytest.raises(Exception, match="paused"):
        flow_cloud.run([("s1b01", "x")], **_fakes(log))


def test_mcp_tools_and_guards(desk):
    tools = flow_mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]
    assert [t["name"] for t in tools] == ["flow_status", "flow_plan", "flow_stills", "flow_job"]
    assert flow_mcp.call("flow_plan", {"plan": "../etc/passwd"})["isError"]
    assert flow_mcp.call("flow_job", {"job": "../x"})["isError"]
    assert flow_mcp.call("flow_stills", {"name": "Bad Name", "prompts": [{"key": "a", "prompt": "x"}]})["isError"]
    s = json.loads(flow_mcp.call("flow_status", {})["content"][0]["text"])
    assert s["tinyfish_key"] is True and "test-key" not in json.dumps(s)


def test_driver_never_gets_a_key(desk, monkeypatch):
    seen = {}

    def fake_run(cmd, env, **kw):
        seen.update(env)
        return type("P", (), {"stdout": '{"done": true}\n'})()
    monkeypatch.setattr(flow_cloud.subprocess, "run", fake_run)
    monkeypatch.setenv("SOME_API_KEY", "nope")
    flow_cloud._drive({"CDP": "wss://x"}, [("k", "p")], desk[0])
    assert seen["CDP"] == "wss://x" and not any("KEY" in k.upper() for k in seen)


@pytest.fixture
def local(desk, monkeypatch, tmp_path_factory):
    prof = tmp_path_factory.mktemp("home") / "flow-profile"
    monkeypatch.setitem(config.load(), "flow_cloud", {"backend": "local", "profile_dir": str(prof), "daily_usd": 0.0, "batch": 2})
    monkeypatch.delenv("FLOW_CDP", raising=False)
    monkeypatch.setattr(flow_cloud, "driver_ready", lambda: (True, "ok"))
    return desk[1], prof


def test_a_missing_playwright_is_named_with_its_fix_and_stops_the_job(local, monkeypatch):
    plan, _ = local
    monkeypatch.setattr(flow_cloud, "driver_ready", lambda: (False, f"the playwright npm package is missing: {flow_cloud.PLAYWRIGHT_FIX}"))
    s = flow_cloud.status()
    assert "npm i playwright" in s["next"] and "normal Chrome window" in s["warning"]
    called = []
    rep = flow_cloud.from_plan(str(plan), driver=lambda *a: called.append(a) or [])
    assert called == [] and len(rep["missing"]) == 3 and "playwright" in rep["errors"][0] and len(rep["errors"]) == 1


def test_local_backend_is_free_needs_no_key_and_ignores_the_cap(local, monkeypatch):
    plan, prof = local
    monkeypatch.delenv("TINYFISH_API_KEY", raising=False)
    seen = []
    fakes = _fakes([])

    def driver(target, rows, out_dir):
        seen.append(target)
        return fakes["driver"](target, rows, out_dir)
    rep = flow_cloud.from_plan(str(plan), driver=driver)                 # daily_usd is 0 and there is no key: the free lane still runs
    assert rep["saved"] == ["s1b01", "s1b02", "s1b03"]
    assert seen[0] == {"FLOW_PROFILE_DIR": str(prof)}
    assert ledger.used_usd(flow_cloud.PROVIDER) == 0 and ledger.used(flow_cloud.PROVIDER_LOCAL, "stills") == 3
    s = flow_cloud.status()
    assert s["backend"] == "local" and s["cost_usd"] == 0.0 and s["signed_in_once"] is False and "login" in s["next"]


def test_local_backend_uses_the_owners_chrome_only_on_a_local_address(local, monkeypatch):
    monkeypatch.setenv("FLOW_CDP", "http://127.0.0.1:9222")
    assert flow_cloud._local_target() == {"CDP": "http://127.0.0.1:9222", "FLOW_OWN_BROWSER": "1"}
    monkeypatch.setenv("FLOW_CDP", "wss://somewhere.example/devtools")
    with pytest.raises(Exception, match="local address"):
        flow_cloud._local_target()


def test_local_profile_never_lives_in_the_repo(local, monkeypatch):
    monkeypatch.setitem(config.load(), "flow_cloud", {"backend": "local", "profile_dir": str(flow_cloud.STUDIO / "state" / "prof")})
    with pytest.raises(Exception, match="outside the repo"):
        flow_cloud._local_target()


def test_local_backend_still_stops_on_pause_and_sign_in(local, monkeypatch):
    plan, _ = local
    rep = flow_cloud.from_plan(str(plan), driver=_fakes([], fatal="signed-out")["driver"])
    assert rep["saved"] == [] and len(rep["missing"]) == 3 and "signed-out" in rep["errors"][0]
    monkeypatch.setattr(safety, "paused", lambda: "owner said stop")
    with pytest.raises(Exception, match="paused"):
        flow_cloud.run([("s1b01", "x")], driver=_fakes([])["driver"])


URL = "https://labs.google/fx/tools/flow/project/0a1b2c3d-1111-2222"


def _recording(seen, project):
    fakes = _fakes([])

    def driver(target, rows, out_dir):
        seen.append(target.get("FLOW_PROJECT"))
        return ([] if target.get("FLOW_PROJECT") else [{"project": project}]) + fakes["driver"](target, rows, out_dir)
    return driver


def test_one_flow_project_a_day_across_batches_and_runs(local, monkeypatch):
    plan, _ = local
    seen = []
    assert flow_cloud.from_plan(str(plan), driver=_recording(seen, URL))["saved"] == ["s1b01", "s1b02", "s1b03"]
    flow_cloud.run([("x", "one more")], driver=_recording(seen, URL))
    assert seen == [None, URL, URL]                                      # opened once, then reopened by the next batch and the next run
    monkeypatch.setattr(flow_cloud, "_today", lambda: "2099-01-01")
    flow_cloud.run([("y", "a new day")], driver=_recording(seen, URL))
    assert seen[-1] is None


def test_a_project_without_an_address_never_leads_to_a_second_one(local, capsys):
    plan, _ = local
    seen = []
    rep = flow_cloud.from_plan(str(plan), driver=_recording(seen, ""))
    assert seen == [None] and rep["saved"] == ["s1b01", "s1b02"] and "second one is not opened" in rep["errors"][0]
    assert flow_cloud.main(["project", "https://example.com/x"]) == 2
    assert flow_cloud.main(["project", URL + "?a=1"]) == 0 and URL in capsys.readouterr().out
    assert flow_cloud.from_plan(str(plan), driver=_recording(seen, ""))["saved"] == ["s1b03"] and seen[-1] == URL


def test_accounts_do_not_share_a_project_and_a_lost_one_stops_the_job(desk):
    _tmp, plan = desk
    flow_cloud.set_project("profile", URL)
    seen = []
    kw = _fakes([])
    flow_cloud.run([("k", "p")], **{**kw, "driver": _recording(seen, URL)})
    assert seen == [None] and flow_cloud.projects() == {"profile": URL, "tinyfish": URL}
    log = []
    rep = flow_cloud.from_plan(str(plan), **_fakes(log, fatal="project did not open (today's Flow project)"))
    assert len(rep["missing"]) == 3 and [e[0] for e in log] == ["open", "cancel"]


def test_a_timeout_keeps_the_project_address(local, monkeypatch):
    def slow(cmd, **kw):
        raise flow_cloud.subprocess.TimeoutExpired(cmd, 1, output=json.dumps({"project": URL}).encode() + b"\n")
    monkeypatch.setattr(flow_cloud.subprocess, "run", slow)
    with pytest.raises(Exception, match="timed out"):
        flow_cloud.run([("k", "p")])
    assert flow_cloud.projects() == {"profile": URL}
