#!/usr/bin/env python3
"""TikTok photo carousels for Quiet Money: a JSON spec in, numbered 1080x1920 slides plus caption.txt out.

usage (from the repo root, with .venv/bin/python):
  carousel.py lint  SPEC.json [...]             rules: 5-8 slides, hook first, CTA last, mixed text modes, sourced numbers
  carousel.py plan  SPEC.json [...] -o PLAN.json  Flow stills plan (same shape as tools/flow_stills_plan.py) for the
                                                 phone lane (flow_phone_run.py) and the Chrome lane (flow_cdp.js)
  carousel.py build SPEC.json [...]             raw stills -> slides/NN.jpg + caption.txt + sheet.jpg
  carousel.py sheet SPEC.json [...]             contact sheet only (raw stills, for review before build)

Spec: id, slot, look_pack, look, research (path to the brief in channel/research/), hook_question, caption_lines,
hashtags (3-5), slides[]: {subject, mode: word|bubble|none|cta, text, sub, pos: top|center|bottom, bubbles: [{text,
at:[x,y], tail:[x,y]}] (fractions of the frame), variants: N (Flow takes to choose from), pick: "a"|"b"...}.
Skill: .claude/skills/qm-carousel.
"""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "production" / "carousel"
FONTS = ROOT / "assets" / "fonts"
W, H = 1080, 1920
SAFE_TOP, SAFE_BOTTOM = 210, 1480          # TikTok's top tabs and the caption/buttons at the bottom cover the rest
MODES = {"word", "bubble", "none", "cta"}
NEG = "No text, no letters, no numbers, no logos, no signage. Faces hidden, turned away or in silhouette."
ZONE = {"word": "Keep the {pos} third calm and empty for a title.", "cta": "Keep the top third calm and empty.",
        "bubble": "Keep the upper third calm and empty, plain background only.", "none": ""}


def load(p):
    s = json.loads(Path(p).read_text(encoding="utf-8"))
    s["_path"] = str(p)
    return s


def outdir(s): return OUT / s["id"]


def variants(sl): return [chr(97 + i) for i in range(int(sl.get("variants", 1)))] if int(sl.get("variants", 1)) > 1 else [""]


def prompt(s, sl):
    z = ZONE[sl["mode"]].format(pos=sl.get("pos", "top"))
    return " ".join(x for x in [s["look"].rstrip(".") + ".", sl["subject"].rstrip(".") + ".", z, NEG] if x)


def raw_file(s, i, v=""): return outdir(s) / "raw" / f"{i:02d}{v}.jpg"


def chosen_raw(s, i, sl):
    vs = variants(sl)
    pick = sl.get("pick", vs[0])
    return raw_file(s, i, pick if pick in vs else vs[0])


# ---------------------------------------------------------------- lint
NUM = re.compile(r"\d[\d,.]*\d|\d")


def slide_texts(sl):
    out = [sl.get("text", ""), sl.get("sub", "")]
    out += [b.get("text", "") for b in sl.get("bubbles", [])]
    return [t for t in out if t]


def lint(s):
    errs = []
    sl = s.get("slides", [])
    if not 5 <= len(sl) <= 8: errs.append(f"{len(sl)} slides (need 5-8)")
    modes = [x.get("mode") for x in sl]
    for i, m in enumerate(modes, 1):
        if m not in MODES: errs.append(f"slide {i}: mode {m!r}")
    if modes and modes[0] not in ("word", "bubble"): errs.append("slide 1 is the hook: give it a word or a bubble")
    if modes and modes[-1] != "cta": errs.append("last slide must be the follow CTA (mode cta)")
    for m in ("word", "bubble", "none"):
        if m not in modes: errs.append(f"no {m} slide: text has to vary on purpose")
    for i, x in enumerate(sl, 1):
        if x.get("mode") in ("word", "cta") and len(x.get("text", "").split()) > 2: errs.append(f"slide {i}: big word over 2 words")
        for b in x.get("bubbles", []):
            if len(b.get("text", "")) > 28: errs.append(f"slide {i}: bubble line over 28 chars, unreadable on a phone")
        if x.get("mode") == "bubble" and not x.get("bubbles"): errs.append(f"slide {i}: bubble slide without bubbles")
    tags = s.get("hashtags", [])
    if not 3 <= len(tags) <= 5: errs.append(f"{len(tags)} hashtags (need 3-5)")
    rp = ROOT / s.get("research", "")
    if not s.get("research") or not rp.is_file(): errs.append("research brief missing")
    else:
        brief = rp.read_text(encoding="utf-8").replace(",", "")
        texts = [t for x in sl for t in slide_texts(x)] + s.get("caption_lines", []) + [s.get("hook_question", "")]
        for t in texts:
            for n in NUM.findall(t):
                if n.replace(",", "").rstrip(".") not in brief: errs.append(f"number {n!r} in {t!r} is not in {s['research']}")
    try:
        sys.path.insert(0, str(ROOT / "tools"))
        from visual_range import BANNED
        for i, x in enumerate(sl, 1):
            for b in BANNED:
                if b in x.get("subject", "").lower(): errs.append(f"slide {i}: stock frame {b!r}")
    except Exception:
        pass
    return errs


# ---------------------------------------------------------------- plan
def plan(specs):
    vids = []
    for s in specs:
        beats, n = [], 0
        for i, sl in enumerate(s["slides"], 1):
            for v in variants(sl):
                n += 1
                beats.append({"beat": n, "slide": i, "variant": v, "prompt": prompt(s, sl), "file": str(raw_file(s, i, v))})
        vids.append({"slot": s["slot"], "job": f"carousel-{s['id']}", "look_pack": s["look_pack"], "beats": beats})
    return {"kind": "carousel", "videos": vids}


# ---------------------------------------------------------------- render
def font(name, size):
    from PIL import ImageFont
    return ImageFont.truetype(str(FONTS / name), size)


def cover(img):
    from PIL import Image
    img = img.convert("RGB")
    r = max(W / img.width, H / img.height)
    img = img.resize((round(img.width * r), round(img.height * r)), Image.LANCZOS)
    x, y = (img.width - W) // 2, (img.height - H) // 2
    return img.crop((x, y, x + W, y + H))


def shade(img, y0, y1, top=True, alpha=170):
    """Darken a band so white type reads on any picture."""
    from PIL import Image, ImageDraw
    ov = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(ov)
    span = max(1, y1 - y0)
    for y in range(y0, y1):
        t = (y - y0) / span
        a = alpha * (1 - t) if top else alpha * t
        d.line([(0, y), (W, y)], fill=int(a))
    black = Image.new("RGB", (W, H), (0, 0, 0))
    return Image.composite(black, img, ov)


def fit(draw, text, name, start, maxw, stroke):
    size = start
    while size > 40:
        f = font(name, size)
        b = draw.textbbox((0, 0), text, font=f, stroke_width=stroke)
        if b[2] - b[0] <= maxw: return f, b
        size -= 6
    f = font(name, size)
    return f, draw.textbbox((0, 0), text, font=f, stroke_width=stroke)


def wrap(draw, text, f, maxw):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=f) <= maxw or not cur: cur = t
        else: lines.append(cur); cur = w
    if cur: lines.append(cur)
    return lines


def word_slide(img, sl, cta=False):
    from PIL import ImageDraw
    pos = sl.get("pos", "top")
    text = sl["text"].upper()
    big_y = {"top": SAFE_TOP + 40, "center": 760, "bottom": 1100}[pos]
    if pos == "top": img = shade(img, 0, 900, True, 190)
    elif pos == "bottom": img = shade(img, 900, H, False, 190)
    else: img = shade(img, 500, 1300, True, 120)
    d = ImageDraw.Draw(img)
    gold = (255, 210, 63)
    f, b = fit(d, text, "Anton-Regular.ttf", 360, W - 120, 10)
    x = (W - (b[2] - b[0])) // 2 - b[0]
    d.text((x + 8, big_y + 10), text, font=f, fill=(0, 0, 0), stroke_width=10, stroke_fill=(0, 0, 0))
    d.text((x, big_y), text, font=f, fill=gold if any(c.isdigit() for c in text) or cta else (255, 255, 255),
           stroke_width=10, stroke_fill=(0, 0, 0))
    y = big_y + b[3] + 36
    if sl.get("sub"):
        fs = font("Montserrat-ExtraBold.ttf", 56)
        for line in wrap(d, sl["sub"], fs, W - 160):
            lw = d.textlength(line, font=fs)
            d.text(((W - lw) // 2, y), line, font=fs, fill=(255, 255, 255), stroke_width=5, stroke_fill=(0, 0, 0))
            y += 74
    if cta:
        fs = font("Montserrat-Black.ttf", 50)
        t = "@quiet.money28"
        lw = d.textlength(t, font=fs)
        d.rounded_rectangle([(W - lw) // 2 - 34, y + 30, (W + lw) // 2 + 34, y + 120], 45, fill=gold)
        d.text(((W - lw) // 2, y + 46), t, font=fs, fill=(0, 0, 0))
    return img


def bubble_slide(img, sl):
    """Comic panel: white gutter and black border, white speech balloons with a tail toward the speaker."""
    from PIL import Image, ImageDraw
    g, bw = 26, 9
    panel = Image.new("RGB", (W, H), (250, 248, 240))
    inner = img.resize((W - 2 * g, H - 2 * g), Image.LANCZOS)
    panel.paste(inner, (g, g))
    d = ImageDraw.Draw(panel)
    d.rectangle([g, g, W - g, H - g], outline=(0, 0, 0), width=bw)
    f = font("Montserrat-Black.ttf", 66)
    bubbles = sl["bubbles"]
    defaults = [((0.07, 0.12), (0.42, 0.58)), ((0.0, 0.0), (0.6, 0.62))]
    prev = 0
    for k, bb in enumerate(bubbles):
        (ax, ay), (tx, ty) = defaults[min(k, 1)]
        ax, ay = bb.get("at", (ax, ay)); tx, ty = bb.get("tail", (tx, ty))
        lines = wrap(d, bb["text"].upper(), f, 640 if d.textlength(bb["text"].upper(), font=f) > 760 else 800)
        lw = max(d.textlength(t, font=f) for t in lines)
        lh = 82 * len(lines)
        bwid, padv = (int(lw) + 110, 80) if len(lines) == 1 else (int(lw * 1.22) + 90, 130)   # an oval needs more room round two lines
        if k and "at" not in bb:
            x0, y0 = W - g - 50 - bwid, prev + 50          # answer line sits lower right, like a reply
        else:
            x0, y0 = int(ax * W), int(max(ay * H, SAFE_TOP))
        x0 = max(g + 40, min(x0, W - g - 40 - bwid))
        box = [x0, y0, x0 + bwid, y0 + lh + padv]
        prev = box[3]
        cx, cy = (box[0] + box[2]) // 2, box[3] - 10
        tip = (int(tx * W), int(ty * H))
        tip = (tip[0], max(tip[1], box[3] + 60))
        dx, dy = tip[0] - cx, tip[1] - cy
        dist = (dx * dx + dy * dy) ** 0.5
        if dist > 280:                                   # point toward the speaker, stop well short of them
            tip = (int(cx + dx * 280 / dist), int(cy + dy * 280 / dist))
        tail =[(cx - 40, cy), (cx + 40, cy), tip]
        d.polygon(tail, fill=(0, 0, 0))
        d.ellipse([box[0] - 8, box[1] - 8, box[2] + 8, box[3] + 8], fill=(0, 0, 0))
        inner_tail = [(cx - 28, cy - 6), (cx + 28, cy - 6), (tip[0] + (cx - tip[0]) * 0.1, tip[1] - 16)]
        d.polygon(inner_tail, fill=(255, 255, 255))
        d.ellipse(box, fill=(255, 255, 255))
        ty0 = (box[1] + box[3]) // 2 - lh // 2 - 6
        for t in lines:
            tw = d.textlength(t, font=f)
            d.text(((box[0] + box[2] - tw) // 2, ty0), t, font=f, fill=(0, 0, 0))
            ty0 += 82
    return panel


def caption(s):
    # caption_tail: the line before the disclaimer. Default is the old free-money link line; "" drops it (batch 3: no link in bio)
    tail = s.get("caption_tail", "Link in bio for the free money rules.")
    parts = [s["hook_question"], "", *s["caption_lines"], "", *([tail] if tail else []),
             "Education, not financial advice.", " ".join(s["hashtags"])]
    return "\n".join(parts).strip() + "\n"


def build(s):
    from PIL import Image
    od = outdir(s); (od / "slides").mkdir(parents=True, exist_ok=True)
    made = []
    for i, sl in enumerate(s["slides"], 1):
        src = chosen_raw(s, i, sl)
        if not src.exists(): raise SystemExit(f"{s['id']}: missing still {src}")
        img = cover(Image.open(src))
        m = sl["mode"]
        if m == "word": img = word_slide(img, sl)
        elif m == "cta": img = word_slide(img, sl, cta=True)
        elif m == "bubble": img = bubble_slide(img, sl)
        out = od / "slides" / f"{i:02d}.jpg"
        img.save(out, quality=94, subsampling=0)
        made.append(out)
    (od / "caption.txt").write_text(caption(s), encoding="utf-8")
    sheet(made, od / "sheet.jpg", s["id"])
    return made


def sheet(files, out, title=""):
    from PIL import Image, ImageDraw
    tw, th, cols = 270, 480, 4
    rows = (len(files) + cols - 1) // cols
    im = Image.new("RGB", (cols * tw + (cols + 1) * 10, rows * th + (rows + 1) * 10 + 50), (20, 20, 20))
    d = ImageDraw.Draw(im)
    d.text((12, 12), title, fill=(255, 255, 255), font=font("Montserrat-ExtraBold.ttf", 30))
    for k, f in enumerate(files):
        t = Image.open(f).convert("RGB"); t = cover(t).resize((tw, th))
        x, y = 10 + (k % cols) * (tw + 10), 60 + (k // cols) * (th + 10)
        im.paste(t, (x, y)); d.text((x + 6, y + 4), Path(f).stem, fill=(255, 230, 0), font=font("Montserrat-Black.ttf", 28))
    im.save(out, quality=88)


def main(argv):
    if len(argv) < 2: raise SystemExit(__doc__)
    cmd, args = argv[1], argv[2:]
    o = None
    if "-o" in args: k = args.index("-o"); o = args[k + 1]; args = args[:k] + args[k + 2:]
    specs = [load(p) for p in args]
    if cmd == "lint":
        bad = 0
        for s in specs:
            e = lint(s); bad += bool(e)
            print(("FAIL " if e else "PASS ") + s["id"] + "".join("\n  - " + x for x in e))
        return 1 if bad else 0
    if cmd == "plan":
        for s in specs:
            if lint(s): raise SystemExit(f"{s['id']} fails lint; fix it before spending Flow time")
        p = json.dumps(plan(specs), indent=1)
        (Path(o).write_text(p) if o else print(p)); return 0
    if cmd == "sheet":
        for s in specs:
            files = sorted((outdir(s) / "raw").glob("*.jpg"))
            if files: sheet(files, outdir(s) / "raw_sheet.jpg", s["id"] + " raw"); print(outdir(s) / "raw_sheet.jpg")
        return 0
    if cmd == "build":
        for s in specs:
            build(s); print("BUILT", outdir(s))
        return 0
    raise SystemExit(__doc__)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
