"""The repost tool: one second run per post, never on the same weekday, with a clean caption."""
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

SPEC = importlib.util.spec_from_file_location("tt_repost", Path(__file__).resolve().parent.parent / "tools" / "tt_repost.py")
rp = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(rp)


@pytest.fixture
def queue(tmp_path, monkeypatch):
    monkeypatch.setattr(rp, "QUEUE", tmp_path / "queue.json")
    base = {"kind": "video", "posted": "2026-11-01T10:00+09:00", "views": 1, "title": "t", "caption": "A fact.\n", "status": "ready"}
    rp.save({d: dict(base, id=d, weekday=d) for d in rp.DAYS})
    return tmp_path


def test_caption_drops_offers_and_keeps_five_clean_tags():
    c = rp.clean_caption("Save flat. Free reset checklist: link in bio. #a #b #sidehustle #c #d #e #f Education, not financial advice.g")
    assert "bio" not in c and "checklist" not in c and "sidehustle" not in c
    assert c.count("#") == 5 and c.startswith("Save flat.") and c.endswith("Education, not financial advice.\n")
    assert "(paid)" not in rp.clean_caption("One idea. The Quiet Money Daily Planner: link in bio (paid). #money")


def test_next_never_offers_the_weekday_it_failed_on(queue):
    day, rows = rp.ready_today(rp.load())
    assert len(rows) == 6 and day not in {v["weekday"] for v in rows}


def test_a_post_gets_one_second_run(queue):
    rp.mark(NS(cmd="done", id="Mon", note=None, caption=None, prio=None))
    assert rp.load()["Mon"]["status"] == "reposted"
    for cmd in ("done", "ready"):
        with pytest.raises(SystemExit):
            rp.mark(NS(cmd=cmd, id="Mon", note=None, caption=None, prio=None))


def test_scan_takes_only_old_low_posts(queue, monkeypatch):
    rp.QUEUE.write_text(json.dumps({}))
    now = rp.dt.datetime.now().timestamp()
    rows = [("low", 2, 9), ("fresh", 0, 1), ("seen", 300, 9)]
    monkeypatch.setattr(rp, "listing", lambda: [{"id": i, "url": "u", "view_count": n, "timestamp": now - d * 86400} for i, n, d in rows])
    rp.scan(NS(under=10, min_age_days=3))
    assert list(rp.load()) == ["low"]
