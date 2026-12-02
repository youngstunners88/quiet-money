from faceless import ttpolicy


def test_removed_hero_caption_is_flagged():
    cap = "Every month something quietly bleeds you. Spot the leak, stop paying the toll, start the climb. Free money Reset checklist: link in bio."
    sev = {f.severity for f in ttpolicy.scan(cap)}
    assert "block" in sev and "warn" in sev
    assert ttpolicy.needs_commercial_disclosure(cap)


def test_clean_caption_passes():
    cap = "Every month a small cost quietly drains you. Spot it, cancel it. Free Reset checklist: link in bio. #money #personalfinance"
    assert not ttpolicy.blockers(cap)


def test_story_death_is_watch_only():
    fs = ttpolicy.scan("Ronald Read, a janitor, died with $8 million.")
    assert fs and all(f.severity == "watch" for f in fs)
    assert not ttpolicy.blockers("Ronald Read, a janitor, died with $8 million.")


def test_scam_phrases_block():
    assert ttpolicy.blockers("Guaranteed to double your money, no risk")


def test_removed_themes_are_blocked():
    for line in ("Your side gig isn't just weekend cash. It's a tax strategy.", "One nurse. $3K start. $150K/year.",
                 "Everyone told her to keep the stable job. She gave notice anyway.", "Here is how asset ownership pays.",
                 "Your hourly wage has a hard ceiling."):
        assert ttpolicy.blockers(line), line


def test_budgeting_rewrites_pass():
    for line in ("Decide what your raise is for before it arrives.", "A royalty is a share that depends on how the work is later sold.",
                 "Fifty dollars a month adds up to six hundred dollars over a year.", "Read the lease before you sign it."):
        assert not ttpolicy.blockers(line), line


def test_spoken_lines_are_read():
    script = {"caption": "fine", "beats": [{"say": "This is a tax loophole.", "callout": ""}]}
    assert ttpolicy.blockers(ttpolicy.spoken_text(script))
