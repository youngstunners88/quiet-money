"""Engine unit tests: pure logic only (no network, no ffmpeg), so they run anywhere in seconds."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from faceless import analytics, config, moneymath
from faceless.gauntlet import check_package, check_script, score
from faceless.pipeline.captions import callout_text, chunk_words, wrap_hook
from faceless.pipeline.ideate import similarity
from faceless.pipeline.script import normalize, word_count
from faceless.pipeline.voice import align_beats, attach_display
from faceless.providers.tts import rate_to_speed, speed_to_rate
from faceless.state import Job, TransitionError

SEED = Path(__file__).resolve().parent.parent / "script-lab" / "final" / "_seed-001-ronald-read.json"


def words(*tokens, step=0.3):
    return [{"w": t, "start": round(i * step, 3), "end": round(i * step + step * 0.9, 3)} for i, t in enumerate(tokens)]


# ---- money math -------------------------------------------------------------------------------

def test_future_value_matches_known_value():
    assert round(moneymath.future_value_monthly(200, 0.08, 40)) == 698202


def test_card_payoff_with_fixed_payment():
    months, interest = moneymath.card_payoff(3000, 0.24, 300)
    assert months == 12 and 370 < interest < 400


def test_card_payoff_never_ends_when_payment_below_interest():
    months, interest = moneymath.card_payoff(10000, 0.24, 100)
    assert interest == float("inf")


def test_fact_sheet_mentions_assumptions():
    sheet = moneymath.fact_sheet()
    assert "8%/yr" in sheet and "24% APR" in sheet


# ---- voice alignment ---------------------------------------------------------------------------

def test_attach_display_restores_punctuation():
    w = attach_display(words("Not", "his", "friends", "Not", "his", "neighbors"), "Not his friends. Not his neighbors.")
    assert [x["display"] for x in w] == ["Not", "his", "friends.", "Not", "his", "neighbors."]


def test_attach_display_merges_split_tokens():
    w = attach_display(words("J", "C", "Penney", "for"), "J.C. Penney for")
    assert [x["display"] for x in w] == ["J.C.", "Penney", "for"]
    assert w[0]["end"] == pytest.approx(0.57)


def test_attach_display_keeps_raw_words_when_streams_disagree():
    raw = words("eight", "million", "dollars")
    assert attach_display(raw, "$8M") == raw


def test_align_beats_starts_at_zero_and_is_contiguous():
    ws = words("One", "two", "three", "four", "five", "six")
    spans = align_beats(["One two three.", "Four five six."], ws, total=2.0)
    assert spans[0][0] == 0.0
    assert spans[0][1] == spans[1][0] == pytest.approx(0.9)
    assert spans[1][1] == 2.0


def test_rate_speed_roundtrip():
    assert rate_to_speed("+14%") == pytest.approx(1.14)
    assert speed_to_rate(0.94) == "-6%"


# ---- captions ----------------------------------------------------------------------------------

def test_chunks_break_at_sentence_end():
    ws = [{"w": t, "display": t, "start": 0, "end": 0} for t in "He pumped gas. Then he cleaned floors.".split()]
    chunks = [" ".join(x["display"] for x in c) for c in chunk_words(ws, 3, 16)]
    assert "gas." in chunks[0] and all("gas. Then" not in c for c in chunks)


def test_chunks_do_not_end_on_weak_word():
    ws = [{"w": t, "display": t, "start": 0, "end": 0} for t in "He bought a house in the city".split()]
    for c in chunk_words(ws, 3, 16)[:-1]:
        assert c[-1]["display"].lower() not in {"a", "the", "in"}


def test_hook_wraps_without_escaping_newlines():
    lines = wrap_hook("A janitor died with $8 million")
    assert len(lines) == 2 and all("\\" not in l for l in lines)


def test_long_callout_wraps_smaller():
    text, size = callout_text("25 years at a gas pump")
    assert "\\N" in text and size < 150
    assert callout_text("$698,000") == ("$698,000", 150)


# ---- scripts + gauntlet ------------------------------------------------------------------------

def seed_script():
    return normalize(json.loads(SEED.read_text(encoding="utf-8")))


def test_seed_script_passes_code_gates():
    gates = check_script(seed_script(), history=[])
    s, hard = score(gates)
    assert not hard, [g.name for g in hard]
    assert s >= 90


def test_compliance_gate_blocks_promises():
    scr = seed_script()
    scr["beats"][3]["say"] = "This fund has guaranteed returns, you should buy it now."
    hard = {g.name for g in check_script(scr, history=[]) if g.hard and not g.passed}
    assert "compliance_phrases" in hard


def test_originality_gate_blocks_duplicates():
    scr = seed_script()
    hard = {g.name for g in check_script(scr, history=[scr["title"] + " " + scr["beats"][0]["say"]])
            if g.hard and not g.passed}
    assert "originality" in hard


def test_judge_compliance_ignores_factual_score(monkeypatch):
    """Compliance risk 4 with stated assumptions passes; factual risk is judged by its own gate."""
    from faceless import gauntlet
    monkeypatch.setattr(gauntlet.llm, "complete", lambda *a, **k: {
        "hook": 8, "retention": 7, "value": 7, "factual_risk": 6, "compliance_risk": 4,
        "suspect_claims": ["x"], "fixes": []})
    monkeypatch.setattr("faceless.decide.RECORDS", Path("/dev/null"))
    monkeypatch.setattr("faceless.events.JOURNAL", Path("/dev/null"))
    gates = {g.name: g for g in gauntlet.judge_script(seed_script())[0]}
    assert gates["judge_compliance"].passed
    assert not gates["judge_facts"].passed


def test_word_count_hard_only_when_far_out_of_range():
    scr = seed_script()
    gate = lambda s: next(g for g in check_script(s, history=[]) if g.name == "word_count")  # noqa: E731
    near = dict(scr, beats=scr["beats"][:-1])            # a few words short: soft
    far = dict(scr, beats=scr["beats"][:8])              # ~60 words short: hard, rewrite in the script loop
    assert not gate(near).hard or gate(near).passed
    assert gate(far).hard and not gate(far).passed


def test_length_brief_gives_a_word_target():
    from faceless.orchestrator import length_brief
    brief = length_brief(53.3, 124)
    top = config.load()["production"]["words_range"][1]
    assert "too short" in brief and f"about {top} words" in brief    # the target overshoots the middle of [production] words_range and is clamped to its top


def test_normalize_strips_hook_punctuation():
    assert normalize({"title": "t", "hook_text": "21 YEARS.", "beats": []})["hook_text"] == "21 YEARS"


def test_normalize_clears_callout_on_hook_beat():
    scr = normalize({"title": "t", "beats": [{"say": "a b", "callout": "X", "visual": "v"}]})
    assert scr["beats"][0]["callout"] == ""


def test_word_count():
    assert word_count({"beats": [{"say": "one two"}, {"say": "three"}]}) == 3


def test_package_gate_requires_disclaimers():
    bad = {"description": "great video", "caption": "#money"}
    good = {"description": "Educational content, not financial advice. Narration and visuals are AI-assisted.",
            "caption": "#money"}
    assert any(g.hard and not g.passed for g in check_package(bad))
    assert not any(g.hard and not g.passed for g in check_package(good))


def test_similarity_is_symmetric_and_bounded():
    a, b = "janitor died with 8 million", "the janitor who died with $8 million"
    assert 0 <= similarity(a, b) <= 1 and similarity(a, b) == similarity(b, a)


# ---- routing + state ---------------------------------------------------------------------------

def test_allocate_balanced_by_default():
    weights = {p.id: 1.0 for p in config.load()["pillars"]}
    plan = analytics.allocate(len(weights), weights, day_index=3)
    assert sorted(plan) == sorted(weights)


def test_allocate_favours_winners_but_caps_at_two():
    weights = {"story": 3.0, "math": 1.0, "psychology": 0.4, "myth": 0.4, "playbook": 0.4}
    plan = analytics.allocate(5, weights, day_index=0)
    assert plan.count("story") == 2 and len(plan) == 5


def test_job_cannot_move_backwards(tmp_path, monkeypatch):
    monkeypatch.setattr("faceless.config.Paths.jobs", tmp_path)
    monkeypatch.setattr("faceless.events.JOURNAL", tmp_path / "journal.jsonl")
    job = Job(id="t", pillar="story", topic="x", day="2026-01-01")
    job.advance("scripted")
    job.advance("voiced")
    with pytest.raises(TransitionError):
        job.advance("scripted")
    assert job.reached("scripted") and not job.reached("rendered")


def test_playbook_needs_three_steps():
    from faceless.gauntlet import check_structure
    beats = lambda *xs: [{"say": x} for x in xs]  # noqa: E731
    one = {"pillar": "playbook", "beats": beats("Hook.", "Step one. Open your bank app.", "Then save.")}
    three = {"pillar": "playbook", "beats": beats("Hook.", "Step one. Open the app.", "Step two. Set a transfer.",
                                                 "Step three. Turn on alerts.")}
    assert not check_structure(one, "")[0].passed
    assert check_structure(three, "")[0].passed
    assert check_structure({"pillar": "story", "beats": []}, "") == []


def test_spoken_words_expand_numbers():
    from faceless.pipeline.script import spoken_words
    assert spoken_words("$226,000") == 6          # two hundred twenty six thousand dollars
    assert spoken_words("in 2014") == 3           # in twenty fourteen
    assert spoken_words("8% a year") == 4         # eight percent a year
    assert spoken_words("plain words only") == 3


def test_normalize_caps_callouts_keeping_numbers():
    beats = [{"say": "x", "callout": c, "visual": "v"} for c in
             ["", "A", "B", "$1", "C", "$2", "D", "E", "$3", "F", "G"]]
    out = normalize({"title": "t", "beats": beats})["beats"]
    kept = [b["callout"] for b in out if b["callout"]]
    assert len(kept) == 7 and {"$1", "$2", "$3"} <= set(kept)


def test_composio_key_alias_and_execute_parsing(monkeypatch):
    import os
    from faceless.providers import composio_tools as ct
    monkeypatch.delenv("COMPOSIO_API_KEY", raising=False)
    monkeypatch.setenv("COMPOSIO_API", "ak_test_alias")
    ct._ensure_key()
    assert os.environ["COMPOSIO_API_KEY"] == "ak_test_alias"

    class FakeSession:
        def execute(self, slug, arguments):
            assert slug == "YOUTUBE_LIST_CHANNELS" and arguments == {"mine": True}
            return {"data": {"items": [{"id": "UC1"}]}, "successful": True, "error": None, "log_id": "log_123"}

    monkeypatch.setattr(ct, "session", lambda: FakeSession())
    monkeypatch.setattr("faceless.events.JOURNAL", Path("/dev/null"))
    monkeypatch.setattr("faceless.ledger.LEDGER", Path("/dev/null"))
    res = ct.execute("YOUTUBE_LIST_CHANNELS", {"mine": True})
    assert res["log_id"] == "log_123" and res["data"]["items"][0]["id"] == "UC1"


def test_composio_execute_raises_with_log_id(monkeypatch):
    from faceless.providers import ProviderError
    from faceless.providers import composio_tools as ct

    class FailSession:
        def execute(self, slug, arguments):
            return {"data": {}, "successful": False, "error": "token expired", "log_id": "log_bad"}

    monkeypatch.setattr(ct, "session", lambda: FailSession())
    monkeypatch.setattr("faceless.events.JOURNAL", Path("/dev/null"))
    monkeypatch.setattr("faceless.ledger.LEDGER", Path("/dev/null"))
    with pytest.raises(ProviderError, match="log_bad"):
        ct.execute("YOUTUBE_LIST_CHANNELS", {})


def test_voice_classifier_separates_slop_from_our_voice():
    from faceless import quality
    slop = ("In today's fast-paced world, managing money can feel overwhelming. Let's dive into simple yet "
            "powerful tips that will transform your financial journey and unlock the life you deserve.")
    ours = ("A $6,000 card at 24% takes about 21 years on minimum payments. You'd pay $10,887 in interest. "
            "Pay $300 a month and it's gone in 26 months. Same debt. Two different lives.")
    assert quality.classify(slop)[0] == "slop"
    assert quality.classify(ours)[0] == "quality"


def test_aeo_name_parsing_and_self_match():
    from faceless import aeo
    assert aeo._names('["Graham Stephan", "Quiet Money", "The Financial Diet"]')[1] == "Quiet Money"
    assert aeo._names("1. Ali Abdaal\n2. QuietMoneyRules") == ["Ali Abdaal", "QuietMoneyRules"]
    assert aeo._is_us("QuietMoneyRules") and not aeo._is_us("Money Guy Show")


# ---- scheduling: resume + bank-ahead ----------------------------------------------------------

def test_extra_slots_roll_into_later_days():
    from faceless.providers.publish import nominal_slot
    assert nominal_slot("2026-10-02", 0) == ("2026-10-02", 0)
    assert nominal_slot("2026-10-02", 6) == ("2026-10-03", 1)
    assert nominal_slot("2026-10-02", 12) == ("2026-10-04", 2)


def test_open_slots_resume_and_bank_ahead(monkeypatch):
    from datetime import datetime, timedelta, timezone

    from faceless import orchestrator
    today = datetime.now(timezone.utc).date()
    done = [Job(id=f"j{s}", pillar="math", topic="t", day=today.isoformat(), slot=s, status=st)
            for s, st in [(0, "published"), (1, "packaged"), (2, "held"), (5, "published")]]
    monkeypatch.setattr(orchestrator, "all_jobs", lambda: done)
    d0, d1 = today.isoformat(), (today + timedelta(days=1)).isoformat()
    dawn = datetime(today.year, today.month, today.day, 1, 0, tzinfo=timezone.utc)   # before every slot
    assert orchestrator.open_slots(5, now=dawn) == [(d0, 2), (d0, 3), (d0, 4)]        # held slot is retried
    assert orchestrator.open_slots(5, extra=5, now=dawn) == [(d0, 2), (d0, 3), (d0, 4), (d1, 1), (d1, 2)]
    # only the 21:00 slot is still ahead; passed slots are never refilled
    # 23:45 UTC sits between the 18:30 and 21:00 New York slots in daylight and in standard time alike
    late = datetime(today.year, today.month, today.day, 23, 45, tzinfo=timezone.utc)
    assert orchestrator.open_slots(5, now=late) == [(d0, 4)]


def test_dotenv_loads_without_overriding(tmp_path, monkeypatch):
    f = tmp_path / ".env"
    f.write_text('# comment\nQM_TEST_A="from-file"\nexport QM_TEST_B=b\nQM_TEST_EMPTY=\n')
    monkeypatch.setenv("QM_TEST_B", "from-env")
    monkeypatch.delenv("QM_TEST_A", raising=False)
    assert config.load_dotenv(f) == 1
    import os
    assert os.environ["QM_TEST_A"] == "from-file" and os.environ["QM_TEST_B"] == "from-env"
    monkeypatch.delenv("QM_TEST_A")
    f.write_text("QM_TEST_C=abc123  # personal account\nQM_TEST_D='a # b'\n")
    monkeypatch.delenv("QM_TEST_C", raising=False)
    monkeypatch.delenv("QM_TEST_D", raising=False)
    config.load_dotenv(f)
    assert os.environ["QM_TEST_C"] == "abc123" and os.environ["QM_TEST_D"] == "a # b"
    monkeypatch.delenv("QM_TEST_C")
    monkeypatch.delenv("QM_TEST_D")


def test_allocate_rotates_the_skipped_pillar():
    w = {"story": 1.0, "math": 1.0, "psychology": 1.0, "myth": 1.0, "playbook": 1.0, "escape": 1.5}
    plans = [analytics.allocate(5, w, d) for d in range(6)]
    assert all("escape" in p and len(set(p)) == 5 for p in plans)
    skipped = {next(k for k in w if k not in p) for p in plans}
    assert skipped == {"story", "math", "psychology", "myth", "playbook"}


def test_passive_income_math():
    assert moneymath.capital_for_income(3000) == 900000
    assert moneymath.months_to_target(1000, 0.0, 12000) == 12


def test_escape_series_needs_the_catch_and_a_move():
    from faceless.gauntlet import check_structure
    beats = lambda *says: {"pillar": "escape", "beats": [{"say": s} for s in says]}  # noqa: E731
    ok = beats("Two people sell the same skill.", "One charges ten times more.", "Here's the value equation.",
               "The catch: it takes years of reps.", "This week, rewrite your offer around the outcome.")
    assert check_structure(ok, "")[0].passed
    assert not check_structure(beats("Two people.", "Same skill.", "Different price.", "Do it."), "")[0].passed


def test_research_brief_drops_sources_and_unknown_ids():
    from faceless import research
    assert "## Sources" not in research.brief("kiyosaki") and "Rich Dad Poor Dad" in research.brief("kiyosaki")
    assert research.brief("nobody") == "" and research.brief(None) == ""


def test_measured_duration_overrides_hard_word_count():
    from faceless.gauntlet import Gate, reconcile
    gates = [Gate("word_count", False, 8, True), Gate("duration", True, 10, True)]
    assert not reconcile(gates)[0].hard
    assert reconcile([Gate("word_count", False, 8, True), Gate("duration", False, 10, True)])[0].hard


def test_blocked_provider_is_skipped_for_the_day(tmp_path, monkeypatch):
    from faceless import ledger
    from faceless.providers import ProviderUnavailable, images
    monkeypatch.setenv("CLOUDFLARE_API_KEY", "t")
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "a")
    monkeypatch.setattr(ledger, "used", lambda provider, unit, day=None: 1 if unit == "blocked" else 0)
    with pytest.raises(ProviderUnavailable):
        images.cloudflare("a desk", 864, 1536, 1, tmp_path / "x.jpg")



# ---- audit fixes ------------------------------------------------------------------------------

def test_redact_scrubs_query_keys_and_secret_env_values(monkeypatch):
    monkeypatch.setenv("QM_FAKE_API_KEY", "AIzaFAKEFAKEFAKEFAKE12345")
    msg = "Max retries exceeded with url: /v1beta/x:generateContent?key=AIzaFAKEFAKEFAKEFAKE12345 (Caused by...)"
    out = config.redact(msg + " again AIzaFAKEFAKEFAKEFAKE12345")
    assert "AIzaFAKE" not in out and "[redacted]" in out


def test_journal_never_stores_a_key(tmp_path, monkeypatch):
    from faceless import events
    monkeypatch.setattr(events, "JOURNAL", tmp_path / "j.jsonl")
    monkeypatch.setenv("QM_FAKE_TOKEN", "tok_FAKEFAKEFAKEFAKE")
    events.emit("PROVIDER_FAIL", error="401 for https://x.test/v1?token=tok_FAKEFAKEFAKEFAKE")
    assert "tok_FAKE" not in (tmp_path / "j.jsonl").read_text()


def test_gemini_tts_sends_key_in_header(tmp_path, monkeypatch):
    from faceless.providers import tts
    seen = {}

    class Boom:
        def post(self, url, **kw):
            seen.update(kw, url=url)
            raise tts.requests.ConnectionError(f"Max retries exceeded with url: {url}")
    monkeypatch.setenv("GEMINI_API_KEY", "AIzaFAKEFAKEFAKEFAKE12345")
    monkeypatch.setattr(tts, "http", lambda: Boom())
    with pytest.raises(tts.ProviderError) as err:
        tts.gemini("hello", tmp_path / "v.wav")
    assert seen["headers"]["x-goog-api-key"].startswith("AIza") and "params" not in seen
    assert "AIza" not in str(err.value) and "AIza" not in seen["url"]


def test_json_ld_cannot_break_out_of_its_script_block():
    from faceless.site import ld_json
    out = ld_json({"headline": "x</script><script>alert(1)</script> & more"})
    assert "</script>" not in out and "<" not in out and "&" not in out
    assert json.loads(out)["headline"].startswith("x</script>")


def test_escape_gate_needs_whole_words():
    from faceless.gauntlet import check_structure
    beats = {"pillar": "escape", "beats": [{"say": s} for s in (
        "A realistic number.", "Listen closely.", "Honestly, it's brisk work.", "A specialist knows.", "That's it.")]}
    assert not check_structure(beats, "")[0].passed


def test_failed_slot_never_fails_the_previous_finished_job(tmp_path, monkeypatch):
    from faceless import events, orchestrator
    from faceless.state import Job
    monkeypatch.setattr("faceless.config.Paths.jobs", tmp_path)
    monkeypatch.setattr(events, "JOURNAL", tmp_path / "j.jsonl")
    monkeypatch.setattr(orchestrator, "open_slots", lambda count, extra=0: [("2026-10-02", 0), ("2026-10-02", 1)])
    monkeypatch.setattr(orchestrator, "all_jobs", lambda: [])
    monkeypatch.setattr(orchestrator, "write_daily_report", lambda jobs: None)
    monkeypatch.setattr(orchestrator.Paths, "ensure", lambda: None)
    calls = iter([{"topic": "first"}, RuntimeError("no fresh topics")])

    def next_topic(pillar, reserved, mix_taken=None, remaining=None):
        item = next(calls)
        if isinstance(item, Exception):
            raise item
        return item
    monkeypatch.setattr(orchestrator.ideate, "next_topic", next_topic)
    monkeypatch.setattr(orchestrator, "start_job",
                        lambda pillar, item, slot: Job(id=f"j{slot}", pillar=pillar, topic=item["topic"], day="2026-10-02", slot=slot))

    def produce(job, **kw):
        job.status = "packaged"
    monkeypatch.setattr(orchestrator, "produce", produce)
    monkeypatch.setattr(orchestrator.publisher, "post_due_comments", lambda: [])   # daily() posts due first comments over the REAL jobs: never from a test
    orchestrator.daily(5)


# ---- audit regressions (2026-10-02) -----------------------------------------------------------

def test_journal_scrubs_secrets(tmp_path, monkeypatch):
    from faceless import events
    monkeypatch.setattr(events, "JOURNAL", tmp_path / "journal.jsonl")
    monkeypatch.setenv("QM_TEST_API_KEY", "AIzaSyTESTSECRETVALUE123")
    events.emit("PROVIDER_FAIL", error="Max retries exceeded with url: /v1/m:generateContent?key=AIzaOTHER123&alt=json "
                                       "token AIzaSyTESTSECRETVALUE123")
    line = (tmp_path / "journal.jsonl").read_text()
    assert "AIzaSyTESTSECRETVALUE123" not in line and "AIzaOTHER123" not in line and "alt=json" in line


def test_gemini_key_never_in_url(monkeypatch):
    from faceless.providers import llm
    seen = {}

    class FakeSession:
        def post(self, url, **kw):
            seen.update(url=url, **kw)
            raise llm.requests.ConnectionError("down")

    monkeypatch.setenv("GEMINI_API_KEY", "secret-gemini-key")
    monkeypatch.setattr(llm, "http", lambda: FakeSession())
    with pytest.raises(llm.ProviderError):
        llm.gemini("hi", system=None, want_json=False, temperature=0.5)
    assert "params" not in seen and "secret-gemini-key" not in seen["url"]
    assert seen["headers"]["x-goog-api-key"] == "secret-gemini-key"


def test_site_jsonld_cannot_close_its_script_tag():
    from faceless import site
    out = site.ld_json({"headline": "</script><script>alert(1)</script> & more"})
    assert "</script>" not in out and "<" not in out and json.loads(out)["headline"].startswith("</script>")


def test_site_tolerates_string_facts_and_keeps_acronyms():
    from faceless import site
    assert site._items(["a claim", {"claim": "b"}, None, 3], ("claim", "basis")) == [
        {"claim": "a claim", "basis": ""}, {"claim": "b"}, {"claim": "3", "basis": ""}]
    assert site.sentence_case("HE STARTED WITH $820") == "He started with $820"
    assert site.sentence_case("the IRA trick") == "The IRA trick"
    assert site.rfc822("2026-10-02").startswith("Fri, 02 Oct 2026") and site.rfc822("bad") == ""


def test_judge_zero_risk_is_not_read_as_five(monkeypatch):
    from faceless import gauntlet
    monkeypatch.setattr(gauntlet.llm, "complete", lambda *a, **k: {
        "hook": 8, "retention": 7, "value": 7, "factual_risk": 0, "compliance_risk": 0,
        "fixes": "tighten beat 3", "suspect_claims": None})
    monkeypatch.setattr("faceless.decide.RECORDS", Path("/dev/null"))
    monkeypatch.setattr("faceless.events.JOURNAL", Path("/dev/null"))
    gates, _ = gauntlet.judge_script(json.loads(SEED.read_text(encoding="utf-8")))
    by = {g.name: g for g in gates}
    assert by["judge_facts"].passed and by["judge_compliance"].passed
    assert gauntlet.judge_number("7/10") == 7 and gauntlet.judge_number(None) == 5


def test_judge_non_object_answer_is_advisory(monkeypatch):
    from faceless import gauntlet
    monkeypatch.setattr(gauntlet.llm, "complete", lambda *a, **k: ["not", "an", "object"])
    monkeypatch.setattr("faceless.events.JOURNAL", Path("/dev/null"))
    assert gauntlet.judge_script({"title": "t", "beats": [{"say": "x"}]}) == ([], {})


def test_bad_metrics_and_backlog_lines_are_skipped(tmp_path, monkeypatch):
    from faceless.pipeline import ideate
    m = tmp_path / "metrics.jsonl"
    m.write_text('{"pillar": "story", "views": 10}\nnot json\n[1]\n{"pillar": "math", "views": null}\n')
    monkeypatch.setattr(analytics, "METRICS", m)
    assert len(analytics.load()) == 2
    b = tmp_path / "backlog.jsonl"
    b.write_text('{"pillar": "story", "topic": "a"}\n{"pillar": "story"\n{"topic": "no pillar"}\n')
    monkeypatch.setattr(ideate, "BACKLOG", b)
    monkeypatch.setattr("faceless.events.JOURNAL", tmp_path / "journal.jsonl")
    assert [i["topic"] for i in ideate.load_backlog()] == ["a"]


def test_normalize_coerces_llm_shapes():
    s = normalize({"title": "t", "hashtags": "#money #debt", "facts": ["x", {"claim": "c"}],
                   "beats": ["junk", {"say": "one"}, {"say": "two", "callout": "$5\nNOW"}]})
    assert s["hashtags"] == ["#money", "#debt"]
    assert s["facts"] == [{"claim": "x", "basis": ""}, {"claim": "c"}]
    assert [b["say"] for b in s["beats"]] == ["one", "two"] and s["beats"][1]["callout"] == "$5 NOW"


def test_caption_escape_strips_line_breaks_and_tags():
    from faceless.pipeline.captions import esc
    assert esc("a\n{\\b1}Dialogue") == "a (b1)Dialogue"


def test_topic_error_does_not_fail_previous_slot(monkeypatch):
    from faceless import orchestrator

    class FakeJob:
        def __init__(self, topic, slot):
            self.id, self.topic, self.slot, self.status, self.notes = f"j{slot}", topic, slot, "planned", []
            self.day = "2026-10-02"

        def advance(self, to, **_):
            self.status = to

        def save(self):
            pass

    topics = iter([{"topic": "first"}])

    def next_topic(pillar, reserved, mix_taken=None, remaining=None):
        item = next(topics, None)
        if item is None:
            raise RuntimeError("no fresh topics")
        return item

    monkeypatch.setattr(orchestrator, "open_slots", lambda count, extra=0: [("2026-10-02", 0), ("2026-10-02", 1)])
    monkeypatch.setattr(orchestrator.ideate, "next_topic", next_topic)
    monkeypatch.setattr(orchestrator, "start_job", lambda pillar, item, slot: FakeJob(item["topic"], slot))
    monkeypatch.setattr(orchestrator, "produce", lambda job, **kw: setattr(job, "status", "packaged"))
    monkeypatch.setattr(orchestrator, "all_jobs", lambda: [])
    monkeypatch.setattr(orchestrator, "write_daily_report", lambda jobs: None)
    monkeypatch.setattr(orchestrator.Paths, "ensure", classmethod(lambda cls: None))
    monkeypatch.setattr("faceless.events.JOURNAL", Path("/dev/null"))
    monkeypatch.setattr(orchestrator.publisher, "post_due_comments", lambda: [])   # see above: it walks the real jobs
    jobs = orchestrator.daily(2)
    assert [j.status for j in jobs] == ["packaged"]


def test_keyword_demand_counts_related_phrases_and_survives_outages(monkeypatch):
    from faceless import keywords
    monkeypatch.setattr(keywords, "suggest", lambda seed: ("quit job calculator", "quit job funny", "unrelated thing"))
    d = keywords.demand("Quit Your Job Forever")
    assert d["score"] == 2 and "unrelated thing" not in d["phrases"]
    monkeypatch.setattr(keywords, "suggest", lambda seed: ())
    assert keywords.demand("Quit Your Job Forever")["score"] == 0


def test_laya_backend_answers_are_validated_and_dry_run_by_default(tmp_path, monkeypatch):
    from faceless import decide, events
    monkeypatch.setattr(decide, "RECORDS", tmp_path / "d.jsonl")
    monkeypatch.setattr(events, "JOURNAL", tmp_path / "j.jsonl")
    monkeypatch.setenv("LAYA_URL", "http://laya.test:8000/")
    monkeypatch.delenv("TYPESAFE_API_KEY", raising=False)

    class Resp:
        status_code = 200
        def json(self):
            return {"answers": {"next_step": {"choice": "publish", "answer_confidence": 0.97},
                                "rogue": {"choice": "x", "answer_confidence": 0.99}}, "usage": {"input_tokens": 12}}

    class Http:
        def post(self, url, **kw):
            assert url == "http://laya.test:8000/v1/systemone" and kw["json"]["questions"]["next_step"]["type"] == "choice"
            return Resp()
    monkeypatch.setattr("faceless.providers.http", lambda: Http())
    q = {"next_step": decide.Q("choice", "ship?", fallback="hold", options={"publish": "ok", "hold": "no"})}
    d = decide.ask(q, {"score": 90})["next_step"]
    assert decide._backend() == "laya" and d.jev_value == "publish" and d.value == "hold"   # dry-run: logged, not acted on


# ---- opportunity scanner ----------------------------------------------------------------------

def _health(**kw):
    h = {"days": 7, "videos": 10, "held": 0, "hold_rate": 0.0, "top_failing_gates": [], "images": {"cloudflare": 50},
         "provider_blocked_days": [], "paid_usd": 0.0, "backlog_unused": {p: 20 for p in ("story", "math")},
         "metrics_rows": 50, "publish_mode": "upload_post", "pillars": ["story", "math"]}
    h.update(kw)
    return h


def test_scout_quiet_operation_has_no_proposals():
    from faceless import scout
    assert scout.proposals(_health()) == []


def test_scout_flags_quota_golive_metrics_backlog_and_holds():
    from faceless import scout
    h = _health(images={"pollinations": 60, "cloudflare": 20}, provider_blocked_days=["2026-10-02"], publish_mode="local",
                metrics_rows=2, backlog_unused={"story": 3, "math": 20}, videos=10, held=4, hold_rate=0.4,
                top_failing_gates=[("word_count", 3)])
    ids = {p["id"]: p for p in scout.proposals(h)}
    assert set(ids) == {"images-quota", "go-live", "metrics", "topup-story", "hold-rate"}
    assert ids["images-quota"]["autonomy"] == ids["go-live"]["autonomy"] == "owner" and ids["topup-story"]["autonomy"] == "auto"
    assert "word_count" in ids["hold-rate"]["why"]


def test_scout_act_only_tops_up_backlogs(tmp_path, monkeypatch):
    from faceless import scout
    monkeypatch.setattr(scout, "REPORT", tmp_path / "o.md")
    monkeypatch.setattr(scout, "OPPS", tmp_path / "o.jsonl")
    from faceless import empire
    monkeypatch.setattr(empire, "DIR", tmp_path)
    monkeypatch.setattr(empire, "RANKING", tmp_path / "RANKING.md")
    monkeypatch.setattr(scout, "health", lambda days=7: _health(publish_mode="local", backlog_unused={"story": 2, "math": 20}))
    monkeypatch.setattr(scout, "watch_policies", lambda: [])
    monkeypatch.setattr(scout, "watch_variety", lambda: [])
    monkeypatch.setattr(scout, "watch_wallet", lambda: [])
    called = []
    monkeypatch.setattr(scout, "topup", lambda pillar, n=6: called.append(pillar) or [{"topic": "t"}])
    res = scout.run(act=True, extra=[{"id": "x", "title": "Find a sponsor", "category": "money", "impact": 5, "effort": 5,
                                      "autonomy": "owner", "why": "w"}])
    assert called == ["story"] and res["done"] == ["topup-story: +1 topics"]
    assert "Find a sponsor" in (tmp_path / "o.md").read_text() and (tmp_path / "o.jsonl").exists()
    report = (tmp_path / "o.md").read_text()
    assert "## Portfolio" in report and "Owner unlocks the most" in report and (tmp_path / "RANKING.md").exists()
    assert [p["id"] for p in res["proposals"]][0] == "topup-story"    # impact 3 / effort 1 outranks 5 / 5


def test_scout_topup_skips_stale_and_unsearched_topics(monkeypatch):
    from faceless import scout
    from faceless.pipeline import ideate
    monkeypatch.setattr(scout, "_signals", lambda p: ["save money fast"])
    monkeypatch.setattr(ideate, "history_texts", lambda: [])
    monkeypatch.setattr(ideate, "load_backlog", lambda: [])
    saved = []
    monkeypatch.setattr(ideate, "append_backlog", lambda items: saved.extend(items))
    monkeypatch.setattr("faceless.providers.llm.complete", lambda *a, **k: {"ideas": [
        {"topic": "Cancel one subscription tonight", "angle": "a", "hook": "h"},
        {"topic": "Zxqv blorp frobnicate", "angle": "a", "hook": "h"}]})
    monkeypatch.setattr(scout.keywords, "demand", lambda t: {"score": 0 if "Zxqv" in t else 5, "phrases": []})
    got = scout.topup("playbook", n=5)
    assert [g["topic"] for g in got] == ["Cancel one subscription tonight"] and saved == got and got[0]["source"] == "scout"


def test_gemini_tries_next_model_when_json_is_cut_off(monkeypatch):
    from faceless.providers import llm
    replies = iter(['{"title": "cut off", "beats": [', '{"title": "ok"}'])

    class R:
        status_code = 200

        def __init__(self, text):
            self.text = text

        def json(self):
            return {"candidates": [{"content": {"parts": [{"text": self.text}]}, "finishReason": "MAX_TOKENS"}]}

    class FakeSession:
        def post(self, url, **kw):
            return R(next(replies))

    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.setattr(llm, "http", lambda: FakeSession())
    monkeypatch.setattr(llm.ledger, "spend", lambda *a, **k: None)
    assert llm.gemini("p", system=None, want_json=True, temperature=0.5) == '{"title": "ok"}'


def test_mostly_placeholder_art_is_a_hard_failure():
    from faceless.gauntlet import check_visuals
    imgs = lambda prov: [{"beat": i, "provider": p} for i, p in enumerate(prov)]  # noqa: E731
    few = {g.name: g for g in check_visuals(imgs(["cloudflare"] * 10 + ["procedural"] * 2), 12)}
    most = {g.name: g for g in check_visuals(imgs(["procedural"] * 12), 12)}
    assert not few["no_placeholder_art"].passed and not few["no_placeholder_art"].hard
    assert most["no_placeholder_art"].hard


def test_dark_cinematic_first_frame_is_visible_but_black_is_not():
    from faceless.gauntlet import frame_visible
    black = bytes([4] * 7296)
    low_key = bytes([8] * 6000 + [70] * 1296)       # mean ~19 at worst, lit detail in the top 18%
    darker = bytes([5] * 6200 + [60] * 1096)        # mean ~13, still a visible subject
    assert not frame_visible(black) and frame_visible(low_key) and frame_visible(darker)
    assert not frame_visible(b"")


def test_small_lit_subject_on_black_is_visible():
    from faceless.gauntlet import frame_visible
    # 2026-10-05 math video: a lit hand and coin on black, mean 14, 90th percentile 35
    assert frame_visible(bytes([6] * 6400 + [35] * 500 + [165] * 396))
    assert not frame_visible(bytes([3] * 6900 + [200] * 396))   # black frame with only the hook box lit


def test_scout_topup_accepts_a_bare_idea_list(monkeypatch, tmp_path):
    from faceless import scout
    from faceless.pipeline import ideate
    monkeypatch.setattr("faceless.providers.llm.complete", lambda *a, **k: [{"topic": "Why rent feels cheaper"}, "junk"])
    monkeypatch.setattr(scout.keywords, "demand", lambda t: {"score": 3})
    monkeypatch.setattr(scout, "_signals", lambda p: [])
    monkeypatch.setattr(ideate, "BACKLOG", tmp_path / "backlog.jsonl")
    monkeypatch.setattr(ideate, "history_texts", lambda: [])
    monkeypatch.setattr("faceless.events.JOURNAL", tmp_path / "j.jsonl")
    assert [a["topic"] for a in scout.topup("myth", 2)] == ["Why rent feels cheaper"]


# ---- HyperFrames motion cards -------------------------------------------------------------------

def test_card_number_parsing_and_years_are_static():
    from faceless.pipeline import cards
    n = cards.parse_number("$698,202 total")
    assert n["value"] == 698202 and n["prefix"] == "$" and n["label"] == "TOTAL" and not n["static"]
    assert cards.parse_number("8%")["suffix"] == "%" and cards.parse_number("$1.5M")["decimals"] == 1
    assert cards.parse_number("2014")["static"] and cards.parse_number("FREE") is None


def test_card_pick_respects_mode_and_never_touches_the_hook(monkeypatch):
    from faceless.pipeline import cards
    monkeypatch.setattr(cards, "available", lambda: True)
    script = {"beats": [{"say": "Hook line here", "callout": "$5"}, {"say": "Then 8 percent a year", "callout": "8%"},
                        {"say": "No number here at all", "callout": ""}]}
    imgs = [{"provider": "cloudflare"}, {"provider": "cloudflare"}, {"provider": "procedural"}]
    base = config.load()["production"]
    for mode, pillar, expect in [("off", "math", set()), ("auto", "math", {2}), ("numbers", "math", {1, 2}),
                                 ("numbers", "story", {2})]:
        monkeypatch.setitem(base, "cards", {"mode": mode, "pillars": ["math", "escape"]})
        assert set(cards.pick(script, imgs, pillar)) == expect, (mode, pillar)
    monkeypatch.setitem(base, "cards", {"mode": "numbers", "pillars": ["math"]})
    assert set(cards.pick(script, None, "math")) == {1}               # before images exist: numeric beats only
    monkeypatch.setattr(cards, "available", lambda: False)
    assert cards.pick(script, imgs, "math") == {}                      # no Node/Chrome: cards quietly off


def test_card_project_escapes_llm_text_and_times_scenes(tmp_path):
    from faceless.pipeline import cards
    specs = [(1, {"kind": "stat", "value": 1500.0, "prefix": "$", "suffix": "", "decimals": 0, "label": "<SCRIPT>X</SCRIPT>"}, 3.0),
             (2, {"kind": "phrase", "text": "<IMG SRC=X> HELLO & BYE"}, 2.0)]
    total = cards.build_project(tmp_path / "p", specs, "math", "#FFD23F", 30, kicker="<B>K</B>")
    page = (tmp_path / "p" / "index.html").read_text()
    assert total == 5.0 and "<SCRIPT>X" not in page and "<IMG SRC" not in page and "<B>K" not in page
    assert 'data-start="3.000"' in page and 'data-duration="2.000"' in page and "$1,500" in page
    assert page.count('class="num"') + page.count('class="num" style') >= 8      # stacked count-up values, not callbacks


def test_plan_shots_carries_beat_and_card_spec():
    from faceless.pipeline import render
    imgs = [{"path": "a.jpg"}, {"path": None, "card": {"kind": "phrase", "text": "X"}}]
    shots = render.plan_shots([(0.0, 3.0), (3.0, 6.0)], imgs, 30, 3.2, "seed")
    assert [s["beat"] for s in shots] == [0, 1] and shots[1]["card"] and shots[1]["image"] is None


def test_card_beats_skip_the_caption_callout(tmp_path):
    from faceless.pipeline import captions
    script = {"hook_text": "HOOK HERE NOW", "beats": [{"say": "one", "callout": ""}, {"say": "two", "callout": "$200"}]}
    voice = {"duration": 8.0, "beats": [[0.0, 3.0], [3.0, 8.0]], "words": [
        {"w": "one", "start": 0.1, "end": 0.5, "display": "one"}, {"w": "two", "start": 3.1, "end": 3.5, "display": "two"}]}
    a, b = tmp_path / "a.ass", tmp_path / "b.ass"
    captions.build(script, voice, a)
    captions.build(script, voice, b, skip_callouts={1})
    assert "Callout," in a.read_text().split("[Events]")[1] and "Callout," not in b.read_text().split("[Events]")[1]


def test_memory_indexes_scripts_and_filters_by_pillar_status(tmp_path, monkeypatch):
    from faceless import memory
    from faceless.config import Paths
    final, jobs, reports = tmp_path / "final", tmp_path / "jobs", tmp_path / "reports"
    for d in (final, jobs, reports):
        d.mkdir()
    monkeypatch.setattr(Paths, "final", final)
    monkeypatch.setattr(Paths, "jobs", jobs)
    monkeypatch.setattr(Paths, "reports", reports)
    mk = lambda job, pillar, title, say, status: (  # noqa: E731
        (final / f"{job}.json").write_text(json.dumps({"pillar": pillar, "title": title, "beats": [{"say": say}]})),
        (jobs / f"{job}.json").write_text(json.dumps({"status": status, "scores": {"gauntlet": 90}, "day": "2026-10-06", "notes": []})))
    mk("a", "math", "The minimum payment trap", "Paying only the minimum on a credit card takes 21 years", "published")
    mk("b", "myth", "Renting myth", "Renting is not throwing money away", "held")
    (reports / "b.json").write_text(json.dumps({"gates": [{"name": "word_count", "passed": False}, {"name": "hook", "passed": True}]}))
    db = tmp_path / "m.db"
    assert memory.build(db) == 2
    assert [r["job"] for r in memory.search("credit card minimum payments", db=db)] == ["a"]
    assert [r["job"] for r in memory.search("word_count", status="held", db=db)] == ["b"]
    assert memory.search("renting", pillar="math", db=db) == [] and memory.search('"; drop table docs; --', db=db) == []


# ---- empire gauntlet + forecast ----------------------------------------------------------------

def _opp(id_, stage="vetted", feeds=(), gates=(), build_gates=(), attack=None, **kw):
    base = {"id": id_, "name": id_, "rail": "test", "stage": stage, "feeds": list(feeds), "gates": list(gates),
            "build_gates": list(build_gates), "upside": 4, "leverage": 4, "automation": 4, "speed": 4, "effort": 2, "risk": 1,
            "kill": "no sales in 30 days", "note": "n", "attack": attack or {}}
    return {**base, **kw}


def test_empire_attack_kills_on_blocked_terms_or_ip_only():
    from faceless import empire
    assert empire.attack(_opp("a", attack={"tos": "block"}))["killed"]
    assert empire.attack(_opp("a", attack={"ip": "block"}))["killed"]
    soft = empire.attack(_opp("a", attack={"tos": "watch", "saturation": "high", "agent": "partly"}))
    assert not soft["killed"] and soft["mult"] == pytest.approx(0.7 * 0.8 * 0.8)
    assert empire.score(_opp("a", attack={"saturation": "high"})) < empire.score(_opp("a"))


def test_empire_lane_follows_dependencies_and_owner_gates():
    from faceless import empire
    items = [_opp("base", stage="scaled"), _opp("pilot", stage="pilot"), _opp("idea", stage="idea", feeds=["base"]),
             _opp("child", feeds=["base"], gates=["shop"]), _opp("late", feeds=["idea"]), _opp("acct", build_gates=["channels"]),
             _opp("bad", attack={"ip": "block"})]
    by = {o["id"]: o for o in items}
    by["shipped"] = _opp("shipped", stage="built", feeds=["base"], gates=["shop"])
    by["kid"] = _opp("kid", feeds=["shipped"])              # a built parent unblocks its children
    lanes = {i: empire.lane(o, by) for i, o in by.items()}
    assert lanes == {"base": "running", "pilot": "running", "idea": "validate", "child": "agent", "late": "waiting",
                     "acct": "owner", "bad": "dead", "shipped": "launch", "kid": "agent"}
    assert "Launch needs the owner" in empire.next_action(by["shipped"], by) and empire.next_action(by["shipped"], by).startswith("built")
    assert "Launch needs the owner" in empire.next_action(by["child"], by) and "waits for idea" == empire.next_action(by["late"], by)


def test_empire_asks_count_each_item_once_per_gate_and_skip_dead_or_scaled(tmp_path, monkeypatch):
    from faceless import empire
    p = tmp_path / "portfolio.jsonl"
    rows = [_opp("a", gates=["shop"]), _opp("b", gates=["shop", "email"]), _opp("both", gates=["channels"], build_gates=["channels"]),
            _opp("done", stage="scaled", gates=["shop"]), _opp("bad", gates=["shop"], attack={"tos": "block"})]
    p.write_text("\n".join(json.dumps(r) for r in rows) + "\nnot json\n", encoding="utf-8")
    monkeypatch.setattr(empire, "PORTFOLIO", p)
    monkeypatch.setattr(empire, "DIR", tmp_path)
    monkeypatch.setattr(empire, "RANKING", tmp_path / "RANKING.md")
    one = empire.score(rows[0])
    got = {text: (total, ids) for text, total, ids in empire.asks(empire.rank())}
    assert got[empire.GATES["shop"]] == (pytest.approx(round(2 * one, 1)), ["a", "b"])
    assert got[empire.GATES["channels"]] == (pytest.approx(round(one, 1)), ["both"])
    empire.write()
    text = (tmp_path / "RANKING.md").read_text(encoding="utf-8")
    assert "## Killed by the attack round" in text and "**bad" in text and "## What the owner unlocks" in text


def test_shipped_portfolio_is_consistent():
    from faceless import empire
    items = empire.load()
    ids = {o["id"] for o in items}
    assert len(ids) == len(items) >= 20
    for o in items:
        assert o["stage"] in empire.STAGES and set(o["feeds"]) <= ids and o["kill"]
        assert set(o["gates"]) | set(o["build_gates"]) <= set(empire.GATES), o["id"]
        assert all(1 <= o[k] <= 5 for k in ("upside", "leverage", "automation", "speed", "effort", "risk")), o["id"]
    assert any(empire.attack(o)["killed"] for o in items)   # the StarNet-style ideas stay dead


def test_forecast_ladder_is_ordered_and_uses_assumptions(monkeypatch):
    from faceless import forecast
    monkeypatch.setattr(forecast, "measured", lambda: {"images_per_video": 12.0, "videos_measured": 3, "card_beats": {}})
    monkeypatch.setattr(forecast, "neurons_per_image", lambda: 417.0)
    low, base, high = forecast.ladder()
    assert low["views"] < base["views"] < high["views"] and low["total"] < base["total"] < high["total"]
    assert base["net"] == pytest.approx(base["total"] - base["cost"], abs=0.01)
    mc = forecast.monthly_cost(5)
    assert mc["images_per_month"] == 1800 and mc["cloudflare_paid"] > forecast.CF_PAID_BASE_MONTH
    assert forecast.monthly_cost(1)["openrouter"] < mc["openrouter"]


# ---- repurposing kit ---------------------------------------------------------------------------

KIT_SCRIPT = {
    "title": "The House Myth", "hook_text": "YOUR HOUSE IS NOT AN INVESTMENT", "pillar": "myth", "hashtags": ["#a", "#b", "#c", "#d"],
    "first_comment": "Rent or buy?", "description": "Why a home is not an asset by default.",
    "beats": [{"say": "Your house is not an investment.", "callout": ""},
              {"say": "Taxes and repairs eat returns. Look at the math...", "callout": "TAXES"},
              {"say": "Investing $500 a month for 30 years grows to $745,180.", "callout": "$745,180"},
              {"say": "Buy a home for shelter. This week, list every cost of owning yours.", "callout": ""},
              {"say": "Follow for the money rules school never taught you, because your house is...", "callout": ""}]}


def test_kit_text_drops_fragments_and_keeps_disclosure():
    from faceless import repurpose
    assert repurpose.sentences("One. Two... Three") == ["One.", "Three"]
    assert all(not s.endswith("...") for b in KIT_SCRIPT["beats"] for s in repurpose.sentences(b["say"]))
    th, li = repurpose.thread(KIT_SCRIPT), repurpose.linkedin(KIT_SCRIPT)
    assert th.startswith("1/") and repurpose.DISCLOSE in th and repurpose.DISCLOSE in li and "Follow for" not in th + li
    assert all(len(t.split(" ", 1)[1].split("\n\n")[0]) <= 280 for t in th.split("\n\n---\n\n"))
    assert li.count("#") <= 3 and "Look at the math" not in li


def test_kit_picks_the_biggest_number_and_the_action_sentence():
    from faceless import repurpose
    assert repurpose.the_number(KIT_SCRIPT).startswith("$745,180")
    assert repurpose.action_beat(KIT_SCRIPT) == "This week, list every cost of owning yours."
    item = repurpose.newsletter_item(KIT_SCRIPT, {"pillar": "myth"})
    assert "**The number**" in item and "**Try this:**" in item


def test_kit_builds_carousel_and_pin_without_a_cover(tmp_path):
    from faceless import repurpose
    n = repurpose.carousel(KIT_SCRIPT, None, tmp_path / "c")
    repurpose.pin(KIT_SCRIPT, {"description": "Why.\n\nMore"}, None, tmp_path)
    assert n == 5 == len(list((tmp_path / "c").glob("*.png")))   # hook + 3 body beats + CTA
    from PIL import Image
    assert Image.open(tmp_path / "c" / "01.png").size == repurpose.CAROUSEL and Image.open(tmp_path / "pin.png").size == repurpose.PIN
    assert "Educational" in (tmp_path / "pin.txt").read_text()


def test_weekly_issue_marks_unsendable_without_a_postal_address(tmp_path, monkeypatch):
    from faceless import repurpose
    from faceless.config import Paths
    kit = tmp_path / "queue" / "2026-10-07" / "slot1-myth" / "kit"
    kit.mkdir(parents=True)
    (kit / "newsletter.md").write_text("### item\n", encoding="utf-8")
    monkeypatch.setattr(Paths, "queue", tmp_path / "queue")
    monkeypatch.setattr(Paths, "root", tmp_path)
    issue = repurpose.weekly_issue(end="2026-10-08")
    assert issue and "### item" in issue.read_text() and "NOT SENDABLE" in issue.read_text()
    assert repurpose.weekly_issue(end="2026-11-30") is None


# ---- Flow lane ---------------------------------------------------------------------------------

def _flow_dirs(tmp_path, monkeypatch):
    from faceless import flow
    for name, sub in (("DIR", ""), ("INBOX", "inbox"), ("USED", "used"), ("LISTS", "lists")):
        monkeypatch.setattr(flow, name, tmp_path / sub if sub else tmp_path)
    (tmp_path / "inbox").mkdir()
    return flow


def test_flow_shotlist_is_three_distinct_safe_prompts_and_rotates_by_day(tmp_path, monkeypatch):
    flow = _flow_dirs(tmp_path, monkeypatch)
    a = flow.shotlist("2026-10-07").read_text()
    b = flow.shotlist("2026-10-08").read_text()
    assert a.count("## ") == 3 and a != b
    assert a.count("faces welcome") == 3 and a.count("no text or numbers") == 3 and "nothing here logs in" in a
    assert a == flow.shotlist("2026-10-07").read_text()      # deterministic


def test_flow_claim_needs_enabled_and_a_clip_long_enough(tmp_path, monkeypatch):
    import shutil as sh
    import subprocess as sp
    if not sh.which("ffmpeg") or not sh.which("ffprobe"):
        pytest.skip("ffmpeg not installed")
    flow = _flow_dirs(tmp_path, monkeypatch)
    monkeypatch.setattr(flow, "enabled", lambda: True)
    mk = lambda name, secs: sp.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",   # noqa: E731
                                    "testsrc2=size=640x1136:rate=12", "-t", str(secs), "-pix_fmt", "yuv420p",
                                    str(tmp_path / "inbox" / name)], check=True)
    mk("any-short.mp4", 2)
    mk("math-long.mp4", 5)
    (tmp_path / "inbox" / "broken.mp4").write_bytes(b"not a video")
    job = Job(id="j1", pillar="story", topic="t", day="2026-10-07")
    monkeypatch.setattr(Job, "dir", property(lambda self: tmp_path / "job"))
    got = flow.claim(job, 3.0)
    assert got and got["source"] == "math-long.mp4" and Path(got["clip"]).exists() and Path(got["frame"]).exists()
    assert not (tmp_path / "inbox" / "math-long.mp4").exists() and (tmp_path / "used" / "j1-math-long.mp4").exists()
    assert flow.claim(job, 3.0) is None                       # the short clip and the broken file are both refused
    monkeypatch.setattr(flow, "enabled", lambda: False)
    mk("story-x.mp4", 5)
    assert flow.claim(job, 3.0) is None


def test_card_compare_and_steps_parse_and_apply_to_every_series(monkeypatch):
    from faceless.pipeline import cards
    assert cards.parse_compare("$698,202 VS $298,072")["numeric"] and not cards.parse_compare("ASSET VS LIABILITY")["numeric"]
    assert cards.parse_compare("2017 vs 2018") is None and cards.parse_compare("$5 VS FREE") is None       # years / mixed sides
    assert cards.parse_compare("A VS B VS C") is None and cards.parse_compare("") is None
    st = cards.parse_step("STEP TWO", "Step two, set up an automatic transfer on payday. Then relax.")
    assert st["n"] == 2 and st["gist"] == "set up an automatic transfer on payday" and cards.parse_step("5 STEPS") is None
    monkeypatch.setattr(cards, "available", lambda: True)
    script = {"beats": [{"say": "hook", "callout": "A VS B"}, {"say": "x", "callout": "MAX VS MIN"},
                        {"say": "Step one, open the app.", "callout": "STEP ONE"}, {"say": "plain", "callout": ""}]}
    base = config.load()["production"]
    monkeypatch.setitem(base, "cards", {"mode": "numbers", "pillars": ["math"]})
    got = cards.pick(script, None, "story")                  # a series outside the numbers list still gets variety cards
    assert {i: v["kind"] for i, v in got.items()} == {1: "compare", 2: "steps"}     # never the hook beat
    monkeypatch.setitem(base, "cards", {"mode": "numbers", "pillars": ["math"], "variety": False})
    assert cards.pick(script, None, "story") == {}


def test_card_project_draws_compare_and_steps_with_seekable_tweens(tmp_path):
    from faceless.pipeline import cards
    specs = [(1, cards.parse_compare("$10 VS $5"), 3.0), (2, cards.parse_compare("<b>X</b> VS Y"), 2.0),
             (3, cards.parse_step("STEP THREE", "Step three, <script>alert(1)</script> go."), 2.5)]
    total = cards.build_project(tmp_path, specs, "playbook", "#FFD23F", 30, kicker="PLAYBOOK")
    page = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert total == pytest.approx(7.5) and "<script>alert" not in page and "&lt;B&gt;X&lt;/B&gt;" in page
    import re
    assert all(re.match(r'tl\.to\("#s\d+",\{opacity:0,duration:0\.001\}', m) for m in re.findall(r'tl\.to\(.{0,40}', page))   # only the fade-out


# ---- product factory ---------------------------------------------------------------------------

def test_escape_planner_expected_math_behaves():
    from faceless import products
    base = products.expected_escape()
    assert base["freedom"] == 900_000 and 35 < base["years"] < 37 and base["saved"] > 1
    assert products.expected_escape({"monthly": 1500})["years"] < base["years"]
    assert products.expected_escape({"invested": 2_000_000})["months"] == 0.0
    d = products.DEFAULTS     # the contribution leg of the year-20 balance matches the engine used by the videos
    lump = d["invested"] * (1 + base["real"] / 12) ** 240
    assert base["balance_year20"] - lump == pytest.approx(moneymath.future_value_monthly(d["monthly"], base["real"], 20))


def test_escape_planner_recalculates_to_the_same_numbers_in_a_real_spreadsheet_engine(tmp_path):
    from faceless import products
    xlsx = products.build_escape_planner(tmp_path)
    if products.recalc(xlsx) is None:
        pytest.skip("LibreOffice Calc not available")
    res = products.verify_escape(xlsx)
    assert res["errors"] == [] and res["ok"], res["rows"]


def test_escape_planner_has_no_hardcoded_results_and_the_disclaimer(tmp_path):
    from faceless import products
    from openpyxl import load_workbook
    wb = load_workbook(products.build_escape_planner(tmp_path))
    n = wb["1 Your numbers"]
    assert all(str(n[f"B{r}"].value).startswith("=") for r in range(16, 26))       # every result is a formula
    assert "not financial advice" in wb["Start here"]["A19"].value
    assert wb.sheetnames == products.SHEETS


# ---- autoresponder ----------------------------------------------------------------------------

def test_autoresponder_numbers_come_from_moneymath_and_pass_its_own_rules():
    from faceless import autoresponder, moneymath
    es = autoresponder.emails()
    assert [e["day"] for e in es] == list(range(8)) and autoresponder.problems(es) == []
    text = " ".join(e["body"] for e in es)
    n = autoresponder.numbers()
    assert n["sub10"] == "$1,800" and n["needs"] == "$2,000" and n["half_raise"] == "$125"
    assert moneymath.money(moneymath.future_value_monthly(25, 0.08, 30)) in text            # day 2, computed not typed
    assert n["min_interest"] in text and n["min_years"] in text
    assert all("{{unsubscribe_url}}" in e["footer"] and "{{postal_address}}" in e["footer"] for e in es)


def test_autoresponder_rules_catch_hype_length_and_missing_footer():
    from faceless import autoresponder
    bad = {"key": "x", "day": 1, "subject": "S" * 61, "preview": "p", "body": "Guaranteed returns! " + "word " * 200, "footer": "none", "sign": "q"}
    found = " | ".join(autoresponder.problems([bad]))
    assert "subject over 60" in found and "words (limit 190)" in found and "banned phrase" in found and "footer lacks" in found


def test_autoresponder_day7_mentions_the_planner_only_when_it_is_live(monkeypatch):
    from faceless import autoresponder
    assert "Escape Planner" not in autoresponder.emails()[-1]["body"]
    cfg = config.load()
    monkeypatch.setitem(cfg, "newsletter", {"planner_url": "https://example.com/p"})
    assert "https://example.com/p" in autoresponder.emails()[-1]["body"]


def test_debt_simulation_basics():
    from faceless import product_debt as pd
    debts = [("a", 1000, 0.24, 50), ("b", 500, 0.10, 25)]
    av, sn = pd.simulate(debts, 100, "Avalanche"), pd.simulate(debts, 100, "Snowball")
    assert av["plan_interest"] <= sn["plan_interest"] + 1e-9            # highest rate first never costs more interest
    assert av["plan_months"] < av["base_months"] and av["plan_interest"] < av["base_interest"]
    assert pd.simulate(debts, 0)["plan_months"] <= pd.simulate(debts, 0)["base_months"]
    assert pd.simulate([("z", 0, 0.2, 10)], 50)["plan_months"] == 0     # nothing to pay
    assert pd.expected_growth(0, 100, 0.08, 30)["value"] == pytest.approx(moneymath.future_value_monthly(100, 0.08, 30))


def test_debt_planner_recalculates_to_the_python_simulation_for_both_methods(tmp_path):
    from faceless import product_debt as pd
    from faceless import products
    first = pd.build_debt_planner(tmp_path / "a")
    if products.recalc(first) is None:
        pytest.skip("LibreOffice Calc not available")
    res = pd.verify_debt(first)
    assert res["errors"] == [] and res["ok"], res["rows"]
    over = {"method": "Snowball", "extra": 75, "debts": [("Card", 2500, 0.2199, 80), ("", None, None, None), ("Zero", 0, 0.1, 0),
                                                         ("Loan", 9000, 0.06, 180), ("Small", 400, 0.29, 25)]}
    second = pd.build_debt_planner(tmp_path / "b", **over)
    res2 = pd.verify_debt(second, **over)
    assert res2["errors"] == [] and res2["ok"], res2["rows"]


def test_debt_planner_flags_a_minimum_below_the_interest(tmp_path):
    from faceless import product_debt as pd
    from openpyxl import load_workbook
    wb = load_workbook(pd.build_debt_planner(tmp_path, debts=[("Bad", 10000, 0.30, 100)]))
    f = wb["1 Your debts"]["F4"].value
    assert "below the monthly interest" in f and "N(D4)<N(B4)*N(C4)/12" in f


# ---- brand kit service -------------------------------------------------------------------------

def test_brandkit_names_are_validated_and_svg_is_escaped():
    from faceless import brandkit
    assert brandkit.clean("  Calm   Orbit ") == "Calm Orbit" and brandkit.monogram("Calm Orbit") == "CO" and brandkit.monogram("Zed") == "Z"
    for bad in ("", "x" * 25, "<script>", "Quote\"Name", "Émile"):
        with pytest.raises(ValueError):
            brandkit.clean(bad)
    svg = brandkit.logo_svg("R&D 'Labs'", brandkit.PALETTES["gold"])
    assert "R&amp;D" in svg and "&#x27;Labs&#x27;" in svg and "<script" not in svg


def test_brandkit_builds_every_file_at_exact_sizes_with_text_inside_the_safe_area(tmp_path):
    from PIL import Image
    from faceless import brandkit
    for name, tag, pal in (("Calm Orbit", "Slow living for fast minds", "mint"), ("Iron Fork", "Cook it right, once and for all, every time", "coral"),
                           ("A", "", "gold"), ("The Very Long Channel Nam", "x" * 60, "sky")):
        if len(name) > 24:
            name = name[:24]
        r = brandkit.build(name, tag, pal, "niche", ["a", "b", "c", "d", "e"], out=tmp_path / name.replace(" ", "-"))
        d = Path(r["dir"])
        assert Image.open(d / "avatar.png").size == (800, 800) and Image.open(d / "banner-youtube.png").size == (2560, 1440)
        assert Image.open(d / "og-image.png").size == (1200, 630) and Image.open(d / "watermark.png").size == (150, 150)
        assert {"BRAND.md", "logo.svg", "favicon-512.png", "favicon-180.png", "favicon-32.png", "palette.png", "preview.png"} <= set(r["files"])
        x0, y0, x1, y1 = r["text_box"]
        left, top = (2560 - brandkit.SAFE_W) // 2, (1440 - brandkit.SAFE_H) // 2
        assert x0 >= left and x1 <= left + brandkit.SAFE_W and y0 >= top and y1 <= top + brandkit.SAFE_H, (name, r["text_box"])
        import zipfile
        assert "preview.png" not in zipfile.ZipFile(r["zip"]).namelist()
    with pytest.raises(ValueError):
        brandkit.build("Ok Name", palette="neon", out=tmp_path / "x")


def test_printables_have_six_pages_nothing_in_the_unsafe_margins_and_a_complete_bundle(tmp_path):
    import zipfile
    from faceless import product_print as pp
    for name, size in pp.SIZES.items():
        ims = pp.pages(size)
        assert len(ims) == 6 and all(im.size == size for im in ims), name
        assert [pp.unsafe(im) for im in ims] == [0] * 6, name
    pdfs = pp.build_printables(tmp_path)
    assert set(pdfs) == {"Letter", "A4"} and all(p.read_bytes()[:4] == b"%PDF" for p in pdfs.values())
    a, b = tmp_path / "a.xlsx", tmp_path / "b.xlsx"
    a.write_bytes(b"x"), b.write_bytes(b"y")
    z = pp.bundle({"escape": a, "debt": b}, pdfs, tmp_path / "kit")
    names = zipfile.ZipFile(z).namelist()
    assert "Money-Reset-Kit/READ-ME-FIRST.txt" in names and len(names) == 5
    assert "not financial advice" in zipfile.ZipFile(z).read("Money-Reset-Kit/READ-ME-FIRST.txt").decode()
    assert "$" in pp.listing_bundle({"escape": 19.0, "debt": 19.0, "print": 9.0}) and "assumed" in pp.listing_bundle({"escape": 19.0, "debt": 19.0, "print": 9.0})


# ---- semantic QA (Clef decision model) ---------------------------------------------------------

def _fake_clef(monkeypatch, answers_by_call):
    """Replace the Workers AI call with canned typed answers; records what was asked."""
    from faceless.providers import clef
    calls = []

    def run(state, questions, images=None, model="clef", job=None):
        calls.append({"state": state, "questions": list(questions), "images": len(images or [])})
        return answers_by_call(len(calls), questions)
    monkeypatch.setattr(clef, "run", run)
    monkeypatch.setattr(clef, "available", lambda: True)
    monkeypatch.setitem(config.load()["qa"], "enabled", True)
    return calls


def test_qa_image_flags_follow_thresholds(monkeypatch):
    from faceless import qa
    _fake_clef(monkeypatch, lambda n, q: {"text": {"type": "noul", "noul": 0.77}, "face": {"type": "noul", "noul": 0.2}, "logo": {"type": "noul", "noul": 0.05}})
    got = qa.check_image("x.jpg", "narration")
    assert got["flags"] == ["text"] and got["text"] == 0.77 and set(got) == {"text", "face", "logo", "flags"}
    monkeypatch.setitem(config.load()["qa"], "text_max", 0.9)
    assert qa.check_image("x.jpg")["flags"] == []


def test_qa_has_no_opinion_when_unavailable(monkeypatch):
    from faceless import qa
    from faceless.providers import ProviderUnavailable, clef
    _fake_clef(monkeypatch, lambda n, q: {})
    monkeypatch.setattr(clef, "run", lambda *a, **k: (_ for _ in ()).throw(ProviderUnavailable("budget used")))
    assert qa.check_image("x.jpg") is None and qa.check_script("text") is None and qa.script_gates({"beats": [{"say": "hi"}]}) == []
    monkeypatch.setitem(config.load()["qa"], "enabled", False)
    assert qa.check_image("x.jpg") is None


def test_qa_script_gates_make_promised_returns_hard(monkeypatch):
    from faceless import qa
    _fake_clef(monkeypatch, lambda n, q: {"promises_returns": {"noul": 0.94}, "specific_advice": {"noul": 0.1}, "hype": {"noul": 0.8}})
    gates = {g.name: g for g in qa.script_gates({"beats": [{"say": "Guaranteed 20% a month."}]})}
    assert not gates["no_promised_returns"].passed and gates["no_promised_returns"].hard
    assert gates["no_specific_advice"].passed and not gates["no_hype"].passed and not gates["no_hype"].hard


def test_gauntlet_holds_a_visible_face_but_only_notes_text():
    from faceless import gauntlet
    imgs = [{"beat": 0, "provider": "cloudflare", "qa": {"flags": ["face"]}}, {"beat": 1, "provider": "cloudflare", "qa": {"flags": ["text"]}},
            {"beat": 2, "provider": "cloudflare", "qa": {"flags": ["text"]}, "card": {"kind": "phrase"}}, {"beat": 3, "provider": "cloudflare", "qa": {"flags": []}}]
    g = {x.name: x for x in gauntlet.check_image_qa(imgs)}
    assert not g["no_faces"].passed and g["no_faces"].hard and "[1]" in g["no_faces"].detail
    assert not g["image_qa"].passed and not g["image_qa"].hard and "[2]" in g["image_qa"].detail   # the swapped beat 3 no longer counts
    assert gauntlet.check_image_qa([{"beat": 0, "provider": "cloudflare"}]) == []                    # no opinion, no gate


def test_visuals_swaps_a_flagged_still_for_a_card_and_retries_the_hook(tmp_path, monkeypatch):
    from faceless import qa
    from faceless.pipeline import cards, visuals
    from faceless.providers import images
    calls = []
    monkeypatch.setattr(images, "generate", lambda prompt, seed=0, hero=False, job=None: (calls.append(prompt) or "cloudflare", str(tmp_path / f"{len(calls)}.jpg")))
    flags = {1: ["face"], 2: [], 3: ["text"], 4: [], 5: ["text"]}   # call number -> flags
    monkeypatch.setattr(qa, "check_image", lambda path, narration="", job=None: {"text": 0.0, "face": 0.0, "logo": 0.0, "flags": flags.get(int(Path(path).stem), [])})
    monkeypatch.setattr(cards, "available", lambda: True)
    monkeypatch.setitem(config.load()["qa"], "max_swaps", 1)
    job = Job(id="qa1", pillar="story", topic="t", day="2026-10-08")
    monkeypatch.setattr(Job, "dir", property(lambda self: tmp_path))
    script = {"beats": [{"say": "hook line", "callout": "", "visual": "v0"}, {"say": "second beat here", "callout": "", "visual": "v1"},
                        {"say": "third beat here", "callout": "", "visual": "v2"}]}
    monkeypatch.setitem(config.load()["images"], "concurrency", 1)
    res = visuals.run(job, script)
    assert any("no faces" in c for c in calls)                       # the hook was regenerated once with the stricter prompt
    swapped = [r["beat"] for r in res if r.get("qa_swapped")]
    assert len(swapped) <= 1 and 0 not in swapped                    # swap budget respected; the hook never becomes a card


# ---- policy watchdog ---------------------------------------------------------------------------

POLICY_HTML = ("<html><head><title>x</title><script>var a='AI must not appear'</script></head><body><nav>Home</nav><main>"
               "<p>AI-generated content made with generic templates is not allowed to monetize on this platform.</p>"
               "<p>Creators must disclose realistic AI content in the upload settings.</p><p>Short.</p>"
               "<p>Fees are 10% per sale and there is no free tier for listings.</p></main></body></html>")


def test_policy_snippets_keep_only_rule_sentences_and_skip_scripts():
    from faceless import policy
    got = policy.snippets(policy.to_text(POLICY_HTML))
    assert len(got) == 3 and all(25 <= len(s) <= 300 for s in got) and not any("var a" in s for s in got)
    assert policy.snippets("Nothing about rules here, only a long calm sentence about the weather today.") == []


def test_policy_snippets_ignore_headlines_and_news_sidebars_but_keep_short_title_case_rules():
    from faceless import policy
    news = "FTC Secures Fair Pricing Protections by Taking Action Against Major Wholesale T-Shirt Distributors"
    rule = "You Must Label Realistic AI-Generated Content Before You Post It."
    bullet = "Creators must disclose AI-generated content in the post settings"
    assert policy.headline(news) and not policy.headline(rule) and not policy.headline(bullet)
    assert policy.snippets(f"{news}\n{rule}\n{bullet}") == [rule, bullet]


def test_policy_record_reports_new_unchanged_and_changed(tmp_path, monkeypatch):
    from faceless import policy
    monkeypatch.setattr(policy, "SNAP", tmp_path)
    text = policy.to_text(POLICY_HTML)
    assert policy.record_text("p", text)["status"] == "new"
    assert policy.record_text("p", text)["status"] == "unchanged"
    changed = policy.record_text("p", text.replace("not allowed to monetize", "allowed to monetize") + "\nNew rule: you may not reuse another creator's footage at all.")
    assert changed["status"] == "changed" and any("may not reuse" in s for s in changed["added"]) and any("not allowed" in s for s in changed["removed"])
    assert [p for p in policy.proposals([changed])][0]["id"] == "policy-p"


def test_policy_check_marks_unreadable_pages_and_flags_stale_snapshots(tmp_path, monkeypatch):
    from faceless import policy
    monkeypatch.setattr(policy, "SNAP", tmp_path / "snaps")
    monkeypatch.setattr(policy, "WATCHLIST", tmp_path / "w.json")
    (tmp_path / "w.json").write_text(json.dumps([{"id": "a", "name": "A", "url": "u1", "why": ""}, {"id": "b", "name": "B", "url": "u2", "why": ""}]))
    res = policy.check(fetch_fn=lambda url: policy.to_text(POLICY_HTML) if url == "u1" else None)
    assert {r["id"]: r["status"] for r in res} == {"a": "new", "b": "unfetchable"}
    assert policy.stale(today=date.today().isoformat()) == ["b"] and policy.stale(today="2030-01-01") == ["a", "b"]
    monkeypatch.setattr(policy, "REPORT", tmp_path / "R.md")
    monkeypatch.setattr(policy, "DIR", tmp_path)
    policy.write_report(res)
    assert "unfetchable" in (tmp_path / "R.md").read_text()
    assert policy.fetch.__name__ == "fetch" and all(w["url"].startswith("https://") for w in json.loads((Path(__file__).parent.parent / "channel/compliance/watchlist.json").read_text()))


# ---- embeddings, semantic duplicates, variety ---------------------------------------------------

def _unit(*xs):
    import math
    n = math.sqrt(sum(x * x for x in xs))
    return [x / n for x in xs]


def test_embed_centering_separates_a_near_duplicate_from_ordinary_neighbours():
    from faceless import embed
    # three vectors share a big common component (same domain); only a and b also share a direction of their own
    a, b, c = _unit(10, 1, 0, 0), _unit(10, 1.1, 0.1, 0), _unit(10, 0, 1, 0)
    assert embed.cosine(a, c) > 0.98                        # raw cosines all look alike
    ca, cb, cc = embed.centered([a, b, c])
    assert embed.cosine(ca, cb) > 0.9 > embed.cosine(ca, cc)


def test_embed_cache_and_provider_fallback(tmp_path, monkeypatch):
    from faceless import embed
    from faceless.providers import ProviderUnavailable
    monkeypatch.setattr(embed, "DB", tmp_path / "e.db")
    calls = []

    def gem(texts, model):
        calls.append(("gemini", len(texts)))
        raise ProviderUnavailable("down")

    def cf(texts, model):
        calls.append(("cloudflare", len(texts)))
        return [_unit(*([1.0] + [0.0] * 255)) if "a" in t else _unit(*([0.0, 1.0] + [0.0] * 254)) for t in texts]
    monkeypatch.setattr(embed, "_gemini", gem)
    monkeypatch.setattr(embed, "_cloudflare", cf)
    v = embed.embed(["alpha", "xyz"])
    assert v is not None and len(v[0]) == embed.DIM and calls == [("gemini", 2), ("cloudflare", 2)]
    calls.clear()
    assert embed.embed(["alpha", "xyz"]) is not None and calls == []           # served from the cache
    monkeypatch.setattr(embed, "_cloudflare", lambda *a: (_ for _ in ()).throw(ProviderUnavailable("down")))
    assert embed.embed(["never seen before"]) is None                          # no provider: callers fall back to lexical gates


def test_duplicate_gates_follow_thresholds_and_stay_silent_without_embeddings(monkeypatch):
    from faceless import qa
    monkeypatch.setattr(qa, "nearest_in_history", lambda script, job=None, k=3: [(0.80, "2026-10-02-s0-math-start-early")])
    g = {x.name: x for x in qa.duplicate_gates({"title": "t", "beats": []})}
    assert not g["not_semantic_duplicate"].passed and g["not_semantic_duplicate"].hard and not g["distinct_topic"].passed
    monkeypatch.setattr(qa, "nearest_in_history", lambda script, job=None, k=3: [(0.60, "x")])
    g = {x.name: x for x in qa.duplicate_gates({"title": "t", "beats": []})}
    assert g["not_semantic_duplicate"].passed and not g["distinct_topic"].passed and not g["distinct_topic"].hard
    monkeypatch.setattr(qa, "nearest_in_history", lambda script, job=None, k=3: None)
    assert qa.duplicate_gates({"title": "t", "beats": []}) == []


def test_variety_audit_scores_a_template_channel_high_and_a_varied_one_low(monkeypatch):
    from faceless import variety
    ref = [f"ref{i}" for i in range(16)]           # everything we ever wrote: distinct directions, so the centering mean is small

    def vec(t):
        idx = ref.index(t) if t in ref else int(t[1:]) if t[0] == "v" else 17
        return _unit(*[1.0 if j == idx else 0.0 for j in range(20)])
    monkeypatch.setattr(variety, "_all_texts", lambda: ref)
    monkeypatch.setattr(variety.embed, "embed", lambda texts: [vec(t) for t in texts])
    same = [{"job": f"j{i}", "pillar": "math", "title": "The cost of waiting", "hook": "YOUR DELAY IS COSTING YOU", "text": "same",
             "render": {"cards": 0, "clips": 0, "music": "procedural"}} for i in range(8)]
    varied = [{"job": f"j{i}", "pillar": ["math", "story", "myth", "escape"][i % 4], "title": f"{['Why', 'The', 'How', 'Myth', 'Rule', 'Stop', 'Your', 'Is'][i]} thing {i}",
               "hook": f"HOOK NUMBER {i} {chr(65 + i)}", "text": f"v{i}", "render": {"cards": i % 2, "clips": 0, "music": f"m{i % 4}.mp3"}} for i in range(8)]
    monkeypatch.setattr(variety, "recent", lambda n=20: same)
    hi = variety.audit()
    monkeypatch.setattr(variety, "recent", lambda n=20: varied)
    lo = variety.audit()
    assert hi["risk"] >= 60 and hi["level"] == "high" and lo["risk"] < 35 and lo["level"] == "low"
    assert variety.proposals({"risk": 80})[0]["id"] == "variety-high" and variety.proposals({"risk": 20}) == [] and variety.proposals({"risk": None}) == []
    monkeypatch.setattr(variety, "recent", lambda n=20: same[:3])
    assert variety.audit()["risk"] is None


def test_longcat_provider_is_skipped_without_a_key_and_handles_rate_limits(monkeypatch):
    from faceless.providers import ProviderError, ProviderUnavailable, llm
    monkeypatch.delenv("LONGCAT_API_KEY", raising=False)
    with pytest.raises(ProviderUnavailable):
        llm.longcat("hi", system=None, want_json=False, temperature=0.5)
    monkeypatch.setenv("LONGCAT_API_KEY", "k")
    seen = {}

    class R:
        def __init__(self, code, body=None):
            self.status_code, self._b = code, body

        def json(self):
            return self._b

    class H:
        def __init__(self, r):
            self.r = r

        def post(self, url, **kw):
            seen.update(url=url, auth=kw["headers"]["Authorization"], model=kw["json"]["model"])
            return self.r
    monkeypatch.setattr(llm, "http", lambda: H(R(200, {"choices": [{"message": {"content": "hello"}}]})))
    assert llm.longcat("hi", system="s", want_json=False, temperature=0.5) == "hello" and seen["url"].startswith("https://api.longcat.chat/openai/")
    assert seen["model"] == config.load()["llm"]["longcat_model"]
    monkeypatch.setattr(llm, "http", lambda: H(R(429)))
    with pytest.raises(ProviderUnavailable):
        llm.longcat("hi", system=None, want_json=False, temperature=0.5)
    monkeypatch.setattr(llm, "http", lambda: H(R(500)))
    with pytest.raises(ProviderError):
        llm.longcat("hi", system=None, want_json=False, temperature=0.5)
    assert "longcat" in config.load()["llm"]["chain"] and "longcat" in llm.PROVIDERS


def test_qa_never_raises_into_production(monkeypatch, tmp_path):
    from faceless import qa
    from faceless.providers import clef
    _fake_clef(monkeypatch, lambda n, q: {})
    monkeypatch.setattr(clef, "run", lambda *a, **k: (_ for _ in ()).throw(OSError("cannot identify image file")))
    monkeypatch.setattr(qa.events, "emit", lambda *a, **k: None)
    assert qa.check_image(str(tmp_path / "missing.jpg")) is None and qa.check_script("hello") is None
    monkeypatch.setattr(qa, "nearest_in_history", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("db locked")))
    assert qa.duplicate_gates({"title": "t", "beats": []}) == []


# ---- Muapi image provider ----------------------------------------------------------------------

class _MuResp:
    def __init__(self, code=200, body=None, content=b"", text=""):
        self.status_code, self._b, self.content, self.text = code, body, content, text or json.dumps(body or {})
        self.headers = {"content-type": "image/jpeg"}

    def json(self):
        return self._b


def _jpeg_bytes(size=(720, 1280)):
    import io
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", size, (30, 40, 50)).save(buf, "JPEG")
    return buf.getvalue()


def _mu_env(monkeypatch, tmp_path, session):
    from faceless import ledger
    from faceless.providers import images
    monkeypatch.setattr(ledger, "LEDGER", tmp_path / "ledger.jsonl")
    monkeypatch.setenv("MUAPI_API_KEY", "test-key")
    monkeypatch.setattr(images, "http", lambda: session)
    monkeypatch.setattr(images.time, "sleep", lambda s: None)
    monkeypatch.setattr(images, "_mu_inflight", 0.0)
    return images, ledger


class _MuSession:
    def __init__(self, submit, polls, download=None):
        self.submit, self.polls, self.download, self.posted = submit, list(polls), download or _MuResp(content=_jpeg_bytes()), []

    def post(self, url, **kw):
        self.posted.append((url, kw["json"], kw["headers"]))
        return self.submit

    def get(self, url, **kw):
        return self.polls.pop(0) if "predictions" in url else self.download


def test_muapi_generates_records_spend_and_sends_the_key_only_as_a_header(tmp_path, monkeypatch):
    sess = _MuSession(_MuResp(200, {"request_id": "r1", "status": "processing", "cost": {"amount_usd": 0.0065}}),
                      [_MuResp(200, {"status": "processing"}), _MuResp(200, {"status": "completed", "outputs": ["https://cdn.example/x.png"], "has_nsfw_contents": [False]})])
    images, ledger = _mu_env(monkeypatch, tmp_path, sess)
    out = tmp_path / "a.jpg"
    images.muapi("a coin on a desk", 864, 1536, 7, out)
    assert out.exists() and ledger.used("muapi", "usd") == pytest.approx(0.0065) and ledger.used("muapi", "images") == 1
    url, body, headers = sess.posted[0]
    assert url.endswith("/flux-2-klein-9b-turbo") and body["aspect_ratio"] == "9:16" and headers == {"x-api-key": "test-key"} and "test-key" not in url


def test_muapi_respects_the_daily_cap_and_blocks_itself_when_credit_runs_out(tmp_path, monkeypatch):
    from faceless.providers import ProviderError, ProviderUnavailable
    images, ledger = _mu_env(monkeypatch, tmp_path, _MuSession(_MuResp(402, text='{"detail":"Insufficient credits"}'), []))
    with pytest.raises(ProviderUnavailable, match="credit"):
        images.muapi("p", 864, 1536, 1, tmp_path / "a.jpg")
    assert ledger.used("muapi", "blocked") == 1
    with pytest.raises(ProviderUnavailable, match="cap"):                      # blocked for the rest of the day: no more requests are sent
        images.muapi("p", 864, 1536, 1, tmp_path / "a.jpg")
    monkeypatch.setattr(ledger, "LEDGER", tmp_path / "other.jsonl")
    monkeypatch.setitem(config.load()["images"], "muapi_daily_usd", 0.004)      # below one image: cap reached before any request
    with pytest.raises(ProviderUnavailable, match="cap"):
        images.muapi("p", 864, 1536, 1, tmp_path / "a.jpg")
    monkeypatch.setitem(config.load()["images"], "muapi_daily_usd", 1.5)
    monkeypatch.setattr(images, "http", lambda: _MuSession(_MuResp(200, {"request_id": "r", "cost": {"amount_usd": 0.0052}}), [_MuResp(200, {"status": "completed", "outputs": ["u"], "has_nsfw_contents": [True]})]))
    with pytest.raises(ProviderError, match="flagged"):
        images.muapi("p", 864, 1536, 1, tmp_path / "a.jpg")
    monkeypatch.delenv("MUAPI_API_KEY")
    with pytest.raises(ProviderUnavailable, match="not set"):
        images.muapi("p", 864, 1536, 1, tmp_path / "a.jpg")


def test_image_chain_tries_cloudflare_then_muapi_and_never_openrouter():
    chain = config.load()["images"]["chain"]
    assert chain.index("cloudflare") < chain.index("procedural") and "openrouter" not in chain
    if "muapi" in chain:                                 # CLAUDE.md rule 20 takes Muapi out of the image chain until the owner lifts it
        assert chain.index("cloudflare") < chain.index("muapi") < chain.index("procedural")


# ---- Muapi hook clips --------------------------------------------------------------------------

def _hook_env(monkeypatch, tmp_path, session, *, enabled=True, frames_bad=False):
    from faceless import hookclip, ledger, qa
    monkeypatch.setattr(ledger, "LEDGER", tmp_path / "ledger.jsonl")
    monkeypatch.setenv("MUAPI_API_KEY", "k")
    monkeypatch.setitem(config.load()["production"].setdefault("hookclip", {}), "enabled", enabled)
    monkeypatch.setattr(hookclip, "http", lambda: session)
    monkeypatch.setattr(hookclip.time, "sleep", lambda s: None)
    monkeypatch.setattr(hookclip.shutil, "which", lambda name, *a, **k: f"/usr/bin/{name}")      # CI runners have no ffmpeg
    monkeypatch.setattr(hookclip, "estimate", lambda *a: 0.15)
    monkeypatch.setattr(hookclip.flow, "probe", lambda p: {"duration": 6.0, "width": 720, "height": 1280})
    monkeypatch.setattr(hookclip, "_frames", lambda clip, d, secs: [d / "f0.jpg", d / "f1.jpg", d / "f2.jpg"])
    monkeypatch.setattr(qa, "check_frames", lambda paths, job=None: frames_bad)
    monkeypatch.setattr(Job, "dir", property(lambda self: tmp_path / "job"))
    return hookclip, ledger


class _ClipSession:
    def __init__(self, status="completed"):
        self.status, self.calls = status, []

    def post(self, url, **kw):
        self.calls.append(url)
        if url.endswith("/upload_file"):
            return _MuResp(200, {"url": "https://s3/x.jpg"})
        return _MuResp(200, {"request_id": "q1", "cost": {"amount_usd": 0.15}})

    def get(self, url, **kw):
        if "predictions" in url:
            return _MuResp(200, {"status": self.status, "outputs": ["https://cdn/x.mp4"] if self.status == "completed" else []})
        return _MuResp(content=b"mp4bytes")


def test_hookclip_is_off_by_default_and_never_calls_out_when_off(tmp_path, monkeypatch):
    hookclip, _ = _hook_env(monkeypatch, tmp_path, _ClipSession(), enabled=False)
    assert hookclip.cfg()["enabled"] is False and hookclip.make(Job(id="j", pillar="story", topic="t", day="2026-10-08"), str(tmp_path / "s.jpg"), 3.0) is None
    assert config.load()["production"]["hookclip"].get("max_per_day", 2) <= 3        # the daily spend stays small by design


def test_hookclip_makes_a_clip_meters_spend_and_respects_the_daily_count(tmp_path, monkeypatch):
    sess = _ClipSession()
    hookclip, ledger = _hook_env(monkeypatch, tmp_path, sess)
    still = tmp_path / "s.jpg"
    still.write_bytes(_jpeg_bytes())
    job = Job(id="j", pillar="story", topic="t", day="2026-10-08")
    got = hookclip.make(job, str(still), 3.2)
    assert got and got["source"].startswith("muapi:") and Path(got["clip"]).read_bytes() == b"mp4bytes" and sess.calls[0].endswith("/upload_file")
    assert ledger.used("muapi", "clip_usd") == pytest.approx(0.15) and ledger.used("muapi", "clips") == 1
    assert hookclip.make(job, str(still), 3.2) is not None and hookclip.make(job, str(still), 3.2) is None     # max_per_day = 2


def test_hookclip_falls_back_to_the_still_on_failure_or_flagged_frames(tmp_path, monkeypatch):
    still = tmp_path / "s.jpg"
    still.write_bytes(_jpeg_bytes())
    job = Job(id="j", pillar="story", topic="t", day="2026-10-08")
    hookclip, _ = _hook_env(monkeypatch, tmp_path, _ClipSession(status="failed"))
    assert hookclip.make(job, str(still), 3.2) is None
    hookclip, _ = _hook_env(monkeypatch, tmp_path / "b", _ClipSession(), frames_bad=True)
    assert hookclip.make(job, str(still), 3.2) is None and not (tmp_path / "b" / "job" / "hook-clip.mp4").exists()
    hookclip, _ = _hook_env(monkeypatch, tmp_path / "c", _ClipSession(), frames_bad=None)           # no QA opinion: unchecked motion is not shipped
    assert hookclip.make(job, str(still), 3.2) is None


def test_wallet_watch_warns_only_when_runway_is_short(monkeypatch):
    from faceless import forecast, scout
    from faceless.providers import images
    monkeypatch.setattr(forecast, "monthly_cost", lambda *a: {"muapi": 6.0})          # $0.20 a day
    monkeypatch.setattr(images, "muapi_balance", lambda: 21.0)
    assert scout.watch_wallet() == []                                                  # 105 days
    monkeypatch.setattr(images, "muapi_balance", lambda: 2.0)
    got = scout.watch_wallet()
    assert got and got[0]["id"] == "muapi-topup" and got[0]["autonomy"] == "owner" and "10 days" in got[0]["title"]
    monkeypatch.setattr(images, "muapi_balance", lambda: None)
    assert scout.watch_wallet() == []


def test_step_card_gist_stays_clear_of_the_caption_band():
    import re
    from faceless import config
    src = (Path(__file__).resolve().parent.parent / "faceless" / "pipeline" / "cards.py").read_text(encoding="utf-8")
    top = int(re.search(r"\.sg\{\{[^}]*?top:(\d+)px", src).group(1))
    caption_bottom = config.load()["production"]["caption_y"] + 60     # 88px caption + outline, centred on caption_y
    safe_bottom = round(config.load()["production"]["height"] * 0.78)  # nothing in the bottom ~22%
    assert top >= caption_bottom, "gist text would overlap the live captions"
    assert top + 3 * 72 <= safe_bottom, "three lines of gist would run into the platform UI zone"


def test_script_object_unwraps_the_shapes_models_return():
    from faceless.pipeline.script import script_object
    obj = {"title": "t", "beats": [{"say": "x"}]}
    assert script_object(obj) is obj
    assert script_object([obj]) is obj
    assert script_object([{"note": "hi"}, obj]) is obj
    assert script_object({"script": obj}) is obj
    assert script_object([]) is None and script_object({"title": "no beats"}) is None
    assert script_object("text") is None and script_object({"beats": []}) is None


def test_numeric_compare_card_stays_above_the_caption_band():
    import re
    from faceless import config
    from faceless.pipeline import cards
    band_top = config.load()["production"]["caption_y"] - 60
    for va, vb in ((3, 8), (1739, 10887), (100, 100), (5, 500)):
        body, _ = cards._compare("s0", 0.0, 4.0, {"numeric": True, "a": "3%", "b": "8%", "va": va, "vb": vb}, "#FFD23F", "K")
        for top, height in re.findall(r'class="cb"[^>]*?top:(\d+)px;width:\d+px;height:(\d+)px', body):
            assert int(top) + int(height) <= band_top, "a bar runs into the caption band"
        for top, fs in re.findall(r'class="cv"[^>]*?top:(-?\d+)px;width:\d+px;font-size:(\d+)px', body):
            assert int(top) >= 340, "a value label would climb into the kicker line"
            assert int(top) + int(fs) <= band_top, "a value label would sit under the captions"


def test_song_gates_and_lanes():
    from faceless import songs
    good = {"title": "T", "style": "folk pop, warm vocal, 80 bpm", "hook_line": "one line", "image_prompt": "a lamp, no people, no text", "description": "d",
            "lyrics": "[Verse 1]\n" + "\n".join(f"line number {i} here with words {i*7}" for i in range(14)) + "\n[Chorus]\nwe hold the light\nwe hold it now\nwe hold the light\nsay it out loud\n"
            + "[Verse 2]\n" + "\n".join(f"second verse thing {i} plus other {i*3}" for i in range(8)) + "\n[Chorus]\nwe hold the light\nwe hold it now\nwe hold the light\nsay it out loud"}
    assert songs.violations(good, prior=[]) == []
    assert any("artist" in v for v in songs.violations({**good, "style": "sounds like a famous band"}, prior=[]))
    assert any("promise" in v for v in songs.violations({**good, "description": "guaranteed passive income"}, prior=[]))
    assert any("close" in v for v in songs.violations(good, prior=[("old", songs._shingles(good["lyrics"]))]))
    assert len({n for n, _ in songs.lanes_for("2026-10-12", 3)}) == 3


def test_songvideo_pan_and_title():
    from faceless import songvideo
    e = songvideo.drift_x(200.0, 960, 0.1, 0.9)
    assert "iw-960" in e and "min(t/200.000,1)" in e and "0.1+" in e
    assert songvideo.frame_size(False, 1.0) == (1920, 1080) and songvideo.frame_size(True, 1.0) == (1080, 1920)
    assert songvideo.title_lines("First One Off The Line", 14) == ["FIRST ONE OFF", "THE LINE"]
    assert songvideo.title_lines("Hush") == ["HUSH"]


def test_songpost_copy_is_clean_and_findable():
    from faceless import songpost
    pack = {"title": "The Quiet Kitchen", "theme": "What your parents' silence about money taught you", "hook_line": "We never talked about the money",
            "description": "A song about the money talk that never happened at home.", "lyrics": "[Verse 1]\nline one\nline two\n[Chorus]\nwe hold the light"}
    copy = songpost.build(pack)
    assert copy["problems"] == []
    assert len(copy["title"]) <= 100 and copy["title"].startswith("The Quiet Kitchen")
    assert "Quiet Money" in copy["description"][:400] and "exit the rat race" in copy["description"]
    assert "AI disclosure" in copy["description"] and copy["synthetic"] is True
    assert len([t for t in copy["description"].split() if t.startswith("#")]) <= 3
    assert songpost.problems({**copy, "description": copy["description"] + " https://a.example https://b.example"})
    assert songpost.problems({**copy, "first_comment": "guaranteed passive income"})


def test_songpost_uses_sung_lyrics_and_drops_cues():
    from faceless import songpost
    pack = {"title": "T", "theme": "x", "hook_line": "h", "description": "d", "lyrics": "[Chorus]\nwritten line",
            "sung_lyrics": "[Intro]\n(soft tape hiss)\n[Chorus]\nsung line\n```"}
    ly = songpost.sung_lyrics(pack)
    assert "sung line" in ly and "written line" not in ly and "tape hiss" not in ly and "```" not in ly
    assert "sung line" in songpost.build(pack)["description"]


def test_yt_verify_reports_a_spent_quota_plainly(monkeypatch, capsys):
    import argparse

    from faceless import cli, ytchannel
    from faceless.providers import ProviderUnavailable

    def spent(videos):
        raise ProviderUnavailable("YouTube quota used up; it resets at midnight Pacific")
    monkeypatch.setattr(ytchannel, "verify", spent)
    assert cli.cmd_yt_verify(argparse.Namespace()) == 1
    assert "could not run" in capsys.readouterr().out


def test_script_look_replaces_the_pillar_style():
    from faceless.pipeline import script as sc, visuals
    assert "cinematic" in visuals.build_prompt("a coin", "dark gold")
    p = visuals.build_prompt("a coin", "dark gold", "torn-paper collage")
    assert "torn-paper collage" in p and "cinematic" not in p and "dark gold" not in p
    assert sc.normalize({"beats": [{"say": "x"}], "look": " paper "})["look"] == "paper"


def test_decide_images_fit_jev_limits_and_reach_the_sdk(monkeypatch, tmp_path):
    import sys
    import types

    from PIL import Image

    from faceless import decide
    big, small = tmp_path / "big.jpg", tmp_path / "small.png"
    Image.new("RGB", (4000, 3000), "white").save(big)
    Image.new("RGB", (100, 80), "white").save(small)
    for p in (big, small):
        import io
        w, h = Image.open(io.BytesIO(decide.prepare_image(p))).size
        assert decide.IMG_MIN <= min(w, h) and max(w, h) <= decide.IMG_MAX and w * h <= decide.IMG_PIXELS[1] and w * h >= decide.IMG_PIXELS[0]
    seen = {}

    class Ans:
        type, choice, confidence = "choice", "yes", 0.99

    class Res:
        answers = {"q": Ans()}
        usage = types.SimpleNamespace(input_tokens=1)

    class Client:
        def __init__(self, **kw): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def system_one(self, state, questions, **kw):
            seen["state"], seen["kw"] = state, kw
            return Res()
    sdk = types.SimpleNamespace(Choice=lambda **k: k, Noul=lambda **k: k, Score=lambda **k: k, TypeSafeClient=Client, Image=lambda p: ("image", str(p)))
    monkeypatch.setitem(sys.modules, "typesafe_sdk", types.ModuleType("typesafe_sdk"))
    for k, v in vars(sdk).items():
        setattr(sys.modules["typesafe_sdk"], k, v)
    out = decide._ask_jev({"q": decide.Q("choice", "x", "yes", options={"yes": "a", "no": "b"})}, {"t": 1}, {"still": big})
    assert out["q"] == ("yes", 0.99)
    assert seen["kw"]["extra_headers"] == {"TypeSafe-Danger-Zone-Images": "true"} and seen["state"]["still"][0] == "image"


def test_comics_svg_and_caption_checks():
    from faceless import comics
    assert "line" in comics.clean_svg('<g><line x1="0" y1="0" x2="5" y2="5" stroke="#000"/></g>')
    assert "http" not in comics.clean_svg('<text x="1" y="2" href="http://x">hi</text>')          # unknown attributes are dropped
    for bad in ('<script>alert(1)</script>', '<rect fill="url(#a)" width="1" height="1"/>'):
        with pytest.raises(ValueError):
            comics.clean_svg(bad)
    assert not comics.caption_problems({"caption": "A funny line about rent that reads well after the picture. Which one are you?"})
    assert comics.caption_problems({"caption": "short"})
    assert comics.caption_problems({"caption": "Click https://example.com to get rich guaranteed returns " * 2})


# ---- the addiction loop (stakes, big question, head fake, re-hook) -----------------------------------

def _loop_script(**lm):
    says = ["He flew coach and drove an old Volvo while worth billions.",
            "So how does a man that rich end up in an old Volvo?",
            "Most people assume he was simply cheap.",
            "But the frugality was a pricing weapon, not a habit.",
            "Every cost he cut went into lower prices.",
            "Lower prices brought more buyers. But why did that matter so much?",
            "More buyers meant bigger orders and cheaper wood.",
            "Cheaper wood meant even lower prices.",
            "So what does that mean for a normal paycheck?",
            "The same loop works on a budget: cut what nobody sees, fund what compounds.",
            "That's how a man that rich ends up in an old Volvo: every saved dollar went back to work.",
            "Follow for the money rules school never taught you."]
    plan = {"stakes": "a billionaire's money habits", "big_question": "How does a man that rich end up in an old Volvo?",
            "assume": "he was just cheap", "reveal": "frugality funded lower prices", "rehook_beats": [6, 9], "payoff_beat": 11}
    plan.update(lm)
    return {"title": "The Billionaire in a 1993 Volvo", "hook_text": "A BILLIONAIRE IN AN OLD VOLVO", "pillar": "story",
            "source": "llm", "beats": [{"say": s, "callout": "", "visual": "a quiet parking lot at dusk, wide shot"} for s in says],
            "loop_map": plan}


def test_loop_plan_passes_a_kept_plan_and_names_what_is_missing():
    from faceless.gauntlet import check_loop
    assert check_loop(_loop_script())[0].passed
    assert "at least 2 re-hooks" in check_loop(_loop_script(rehook_beats=[6]))[0].detail
    assert "pass without a new open question" in check_loop(_loop_script(rehook_beats=[3, 4]))[0].detail
    assert "open nothing" in check_loop(_loop_script(rehook_beats=[5, 7]))[0].detail
    assert "last 3 beats" in check_loop(_loop_script(payoff_beat=6, rehook_beats=[3, 4]))[0].detail
    assert "shares no words" in check_loop(_loop_script(big_question="Why do pigeons migrate?"))[0].detail
    assert "ending in '?'" in check_loop(_loop_script(big_question="The car"))[0].detail
    assert check_loop(_loop_script(rehook_beats=[40, "x"]))[0].passed is False      # junk never raises


def test_loop_plan_skips_hand_written_scripts_and_asks_drafts_for_a_plan():
    from faceless.gauntlet import check_loop
    assert check_loop({**seed_script(), "loop_map": {}}) == []                      # source human
    assert check_loop({**_loop_script(), "source": "opus-collage", "loop_map": {}}) == []   # the collage writer has its own structure
    draft = {**_loop_script(), "loop_map": {}}
    assert not check_loop(draft)[0].passed and "no loop_map" in check_loop(draft)[0].detail
    assert normalize(_loop_script())["loop_map"]["payoff_beat"] == 11
    assert normalize({"beats": [{"say": "x"}], "loop_map": "junk"})["loop_map"] == {}


def test_hook_trigger_accepts_a_named_thing():
    """Our most-viewed Short (176 views by 2026-10-20) opened on 'drove a beat-up Volvo' and failed the old regex."""
    scr = seed_script()
    scr["beats"][0]["say"] = "He flew coach and drove a beat-up Volvo for years."
    assert next(g for g in check_script(scr, history=[]) if g.name == "hook_trigger").passed


def test_writer_prompt_carries_the_loop_without_the_stock_teaser():
    from faceless import config
    from faceless.prompts import script_prompt
    p = script_prompt(config.pillar("story"), "a topic")
    assert "BIG QUESTION" in p and "HEAD FAKE" in p and "RE-HOOK" in p and '"loop_map"' in p
    assert "e.g. 'But here's the part nobody mentions.'" not in p


def test_moneymath_runs_one_function_from_the_command_line(capsys):
    from faceless import moneymath
    assert moneymath.main(["lump_sum_growth", "1000", "0.08", "10"]) == 0
    assert capsys.readouterr().out.strip() == str(moneymath.lump_sum_growth(1000, 0.08, 10))
    assert moneymath.main(["fact_sheet_typo"]) == 2 and "usage" in capsys.readouterr().out


def test_mistral_provider_tries_each_key_and_is_skipped_when_all_are_limited(monkeypatch):
    """O14: the environment holds two Mistral keys that hit rate limits independently (seen live 2026-10-22: the first 429,
    the second answered). A limited key moves on to the next; all limited means the chain moves on, never a crash."""
    from faceless.providers import ProviderUnavailable, llm
    for v in ("MINSTRAL_API_KEY", "MINSTRAL_API_KEY2", "MISTRAL_API_KEY"):
        monkeypatch.delenv(v, raising=False)
    with pytest.raises(ProviderUnavailable):
        llm.mistral("hi", system=None, want_json=False, temperature=0.5)
    monkeypatch.setenv("MINSTRAL_API_KEY", "k1")
    monkeypatch.setenv("MINSTRAL_API_KEY2", "k2")
    seen = []

    class R:
        def __init__(self, code, body=None):
            self.status_code, self._b = code, body or {}

        def json(self):
            return self._b

    answers = {"Bearer k1": R(429), "Bearer k2": R(200, {"choices": [{"message": {"content": "hello"}}], "usage": {"total_tokens": 5}})}

    class S:
        def post(self, url, json=None, timeout=None, headers=None):
            seen.append((headers["Authorization"], json["model"], json.get("response_format"), timeout))
            return answers[headers["Authorization"]]

    monkeypatch.setattr(llm, "http", lambda: S())
    assert llm.mistral("hi", system="s", want_json=True, temperature=0.5) == "hello"
    assert [s[0] for s in seen] == ["Bearer k1", "Bearer k2"]
    assert seen[1][1] == config.load()["llm"]["mistral_model"] and seen[1][2] == {"type": "json_object"} and seen[1][3]
    answers["Bearer k2"] = R(429)
    with pytest.raises(ProviderUnavailable):
        llm.mistral("hi", system=None, want_json=False, temperature=0.5)
    assert config.load()["llm"]["chain"].index("mistral") < config.load()["llm"]["chain"].index("openrouter")   # free before paid


def test_the_fillable_printables_have_a_field_on_every_line_and_cell_and_none_in_the_margins(tmp_path):
    """P6: the same six pages with type-in fields. Page 1 is instructions only; the rest get a field per writing line, table cell
    and blank, and no field strays into the printer-unsafe margin or off the page."""
    from pypdf import PdfReader
    from faceless import product_print as pp
    out = pp.build_fillable(tmp_path)
    assert set(out) == {"Letter-fillable", "A4-fillable"}
    for name, size in pp.SIZES.items():
        r = PdfReader(str(out[f"{name}-fillable"]))
        names = list(r.get_fields() or {})
        per = [sum(n.startswith(f"p{i}_") for n in names) for i in range(1, 7)]
        assert len(r.pages) == 6 and per[0] == 0 and per[2] == 17 * 6 + 2 and per[4] == 12 * 6 + 1, (name, per)
        assert len(set(names)) == len(names)
        for _im, fields in pp.pages_with_fields(size):
            for x0, y0, x1, y1 in fields:
                assert pp.MARGIN - 40 <= x0 < x1 <= size[0] - pp.MARGIN + 40 and 0 < y0 < y1 < size[1] - pp.MARGIN, (name, x0, y0, x1, y1)
    assert [pp.unsafe(im) for im in pp.pages(pp.SIZES["Letter"])] == [0] * 6       # the printed pages are unchanged


def test_history_texts_can_leave_out_one_job(monkeypatch):
    # a retried video was compared with its own saved title and held as a 1.00 duplicate of itself
    from types import SimpleNamespace
    from faceless.pipeline import ideate
    jobs = [SimpleNamespace(id="a", topic="Owning the dirt", artifacts={"title": "Why fast food owns land"}),
            SimpleNamespace(id="b", topic="Rule of 100", artifacts={})]
    monkeypatch.setattr(ideate, "all_jobs", lambda: jobs)
    assert ideate.history_texts() == ["Owning the dirt", "Why fast food owns land", "Rule of 100"]
    assert ideate.history_texts(exclude="a") == ["Rule of 100"]


def test_edge_ssl_patch_sets_the_context_edge_tts_actually_reads(monkeypatch, tmp_path):
    # edge-tts 7.x reads SSL_CTX; patching only the old _SSL_CTX left every Edge call failing behind a TLS proxy
    import ssl
    import edge_tts.communicate as comm
    from faceless import config
    from faceless.providers import tts
    import certifi
    monkeypatch.setattr(config, "ca_bundle", lambda: certifi.where())
    monkeypatch.setattr(certifi, "where", certifi.where)
    monkeypatch.setattr(comm, "SSL_CTX", None, raising=False)
    tts._edge_ssl_patch()
    assert isinstance(comm.SSL_CTX, ssl.SSLContext)


def test_hook_box_never_drops_a_word():
    from faceless.pipeline.captions import wrap_hook
    lines = wrap_hook("STOP TREATING YOUR SIDE HUSTLE LIKE A HOBBY")
    assert " ".join(lines) == "STOP TREATING YOUR SIDE HUSTLE LIKE A HOBBY" and len(lines) <= 3
    assert wrap_hook("CASH BACK MAKES SIX FIGURES") == ["CASH BACK MAKES", "SIX FIGURES"]
