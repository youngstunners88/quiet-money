"""Designed covers and thumbnails: per-video style, the right sizes, under 2 MB, type kept clear of the brand mark, the script field
sanitised, the thumbnail carried into the posting pack, and the old template kept for scripts without a design."""

import json
from pathlib import Path

from PIL import Image

from faceless.pipeline import render
from faceless.pipeline.script import _cover

FIXED = Path(__file__).resolve().parents[1] / "script-lab" / "fixed"


def _still(tmp_path: Path) -> str:
    f = tmp_path / "still.jpg"
    Image.new("RGB", (768, 1376), (30, 20, 40)).save(f)
    return str(f)


def test_every_style_makes_a_cover_and_a_thumbnail_of_the_right_size(tmp_path):
    still = _still(tmp_path)
    for style in render.COVER_STYLES:
        for pos in render.COVER_POSITIONS:
            d = {"words": "BIG WEDDING SHORT MARRIAGE", "accent_word": "SHORT", "style": style, "position": pos,
                 "palette": ["#E8C27A", "#141414", "#FFFFFF"]}
            c = render.designed_image(still, d, tmp_path / f"{style}-{pos}.jpg")
            t = render.designed_image(still, d, tmp_path / f"{style}-{pos}-t.jpg", size=(1280, 720))
            assert Image.open(c).size == (1080, 1920) and Image.open(t).size == (1280, 720)
            assert t.stat().st_size < 2_000_000


def test_type_never_runs_into_the_brand_mark(tmp_path):
    still = _still(tmp_path)
    d = {"words": "ONE TWO THREE FOUR FIVE SIX", "style": "split", "position": "lower", "palette": ["#FF0000", "#000000", "#FFFFFF"]}
    out = render.designed_image(still, d, tmp_path / "c.jpg", brand=False)
    im = Image.open(out).convert("L")
    band = im.crop((0, 1920 - int(1920 * 0.14), 1080, 1920))     # where the brand mark sits: no white type there
    assert band.getextrema()[1] < 200


def test_script_cover_field_is_sanitised_and_optional():
    assert _cover(None) is None and _cover({"words": "  "}) is None
    c = _cover({"words": "a b c d e f g h", "palette": ["#FFFFFF", "red", "#000000"], "beat": "x", "style": "<script>"})
    assert c["words"] == "a b c d e f" and c["palette"] == ["#FFFFFF", "#000000"] and c["beat"] == 0
    assert render.cover_design({"cover": c}) == c and render.cover_design({}) is None


def test_the_next_ten_have_ten_different_treatments():
    designs = [json.loads(f.read_text())["cover"] for f in sorted(FIXED.glob("n10-*.json"))]
    assert len(designs) == 10
    assert len({(d["style"], d["font"]) for d in designs}) == 10                 # no two share a type treatment
    assert len({d["palette"][0] for d in designs}) == 10                        # nor an accent colour
    for f in sorted(FIXED.glob("n10-*.json")):
        s = json.loads(f.read_text())
        assert 2 <= len(s["cover"]["words"].split()) <= 5 and s["cover"]["accent_word"].upper() in s["cover"]["words"].upper()


def test_local_pack_carries_the_thumbnail(tmp_path, monkeypatch):
    from faceless.providers import publish
    monkeypatch.setattr(publish.Paths, "queue", tmp_path / "queue")
    video, cover, thumb = tmp_path / "v.mp4", tmp_path / "c.jpg", tmp_path / "t.jpg"
    for f in (video, cover, thumb):
        f.write_bytes(b"x")
    job = type("J", (), {"day": "2026-12-03", "slot": 0, "pillar": "myth",
                         "artifacts": {"video": str(video), "cover": str(cover), "thumbnail": str(thumb)}})()
    res = publish.local_pack(job, {"title": "t", "description": "d", "hashtags": [], "caption": "c"})
    assert (Path(res["folder"]) / "thumbnail.jpg").exists()
