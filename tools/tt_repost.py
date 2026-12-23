#!/usr/bin/env python3
"""Second chance for TikTok posts almost nobody was shown (skill faceless-tiktok-repost).

usage: .venv/bin/python tools/tt_repost.py scan [--under 10] [--min-age-days 3]   list the channel's posts, add the low ones to the queue
       .venv/bin/python tools/tt_repost.py fetch              download each queued video (exact copy by post id), find our full-quality original
       .venv/bin/python tools/tt_repost.py hear               write down what each video says (local Whisper), then lint words and caption
       .venv/bin/python tools/tt_repost.py hold ID "reason"   never repost this one | ready ID [--caption FILE]  cleared by a person or agent
       .venv/bin/python tools/tt_repost.py next [N]           what to post today: never on the weekday it failed on, best source first
       .venv/bin/python tools/tt_repost.py stage ID           put file and caption in .tmp/repost/ready/ and print the post command
       .venv/bin/python tools/tt_repost.py done ID            record the repost (once per post, ever)
       .venv/bin/python tools/tt_repost.py report             reposts against their first run, by weekday
Nothing here touches the phone, deletes a post or presses Post. Removed posts are not public, so scan can never list them.
"""
import argparse, collections, datetime as dt, functools, json, os, re, shutil, subprocess as sp, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from faceless import fsutil, ttpolicy  # noqa: E402

URL = "https://www.tiktok.com/@quiet.money28"
QUEUE = ROOT / "state" / "repost" / "queue.json"
WORK = ROOT / ".tmp" / "repost"
DL = WORK / "dl"
WHISPER = Path.home() / "tools/voice-assistant/.venv/bin/python"
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
TIMEOUT = 240


def load(): return json.loads(QUEUE.read_text(encoding="utf-8")) if QUEUE.exists() else {}


def save(q):
    QUEUE.parent.mkdir(parents=True, exist_ok=True)
    fsutil.write_atomic(QUEUE, json.dumps(q, indent=1, ensure_ascii=False, sort_keys=True) + "\n")


def listing():
    r = sp.run(["yt-dlp", "--flat-playlist", "-J", URL], capture_output=True, text=True, timeout=TIMEOUT)
    rows = (json.loads(r.stdout or "{}") or {}).get("entries") or []
    if not rows: raise SystemExit("STOP: TikTok gave no list. Try again later.\n" + r.stderr[-300:])
    return [e for e in rows if e.get("view_count") is not None and e.get("timestamp")]


def local(ts): return dt.datetime.fromtimestamp(ts).astimezone()


def clean_caption(text):
    """The first caption without the offer line, with at most five clean hashtags, and never ending on a hashtag."""
    text = re.sub(r"\s+", " ", text or "")
    tags = list(dict.fromkeys(t.lower() for t in re.findall(r"#(\w+)", text)))
    body = re.sub(r"#\w+", "", text)
    body = re.sub(r"(?:The Quiet Money Daily Planner|The Money Reset \w+|Free (?:money )?reset checklist|Link in bio[^.]*)(?:: link in bio)?(?: \(paid\))?\.?", "", body, flags=re.I)
    body = re.sub(r"(?:Educational content|(?:General )?Education)(?: only)?, not (?:\w+ )*advice\.?g?", "", body, flags=re.I)
    body = re.sub(r"\s+", " ", body).strip()
    skip = {"sidehustle", "makemoney", "passiveincome", "financialfreedom", "looksmaxxing", "ratrace", "wealthbuilding", "ownership", "incomefirst"}
    tags = [t for t in tags if t not in skip][:5]
    return (body + "\n\n" + " ".join("#" + t for t in tags)).strip() + "\n\nEducation, not financial advice.\n"


def same_post(q, rows):
    """A low post whose caption is already up again with real views had its second run: hold it."""
    key = lambda t: re.sub(r"[^a-z0-9]", "", re.sub(r"#\S+", "", t.lower()))[:55]  # noqa: E731
    for v in q.values():
        k = key(v["title"])
        twin = [e for e in rows if e["id"] not in (v["id"], v.get("reposted_as")) and len(k) > 20 and key(e.get("title") or "") == k and e["view_count"] >= 10]
        if twin and v["status"] in ("new", "ready"): v["status"], v["why"] = "hold", f"already up again as {twin[0]['id']} ({twin[0]['view_count']} views)"


def scan(a):
    q, now, new = load(), dt.datetime.now().astimezone(), 0
    rows = listing()
    again = {v["reposted_as"] for v in q.values() if v.get("reposted_as")}
    for e in rows:
        i, when = e["id"], local(e["timestamp"])
        if i in q: q[i]["views_now"] = e["view_count"]; continue
        if e["view_count"] >= a.under or (now - when).days < a.min_age_days or i in again: continue
        q[i] = {"id": i, "url": e["url"], "posted": when.isoformat(timespec="minutes"), "weekday": DAYS[when.weekday()], "views": e["view_count"],
                "seconds": e.get("duration"), "title": e.get("title") or "", "status": "new"}
        new += 1
    same_post(q, rows); save(q); print(f"{len(rows)} public posts, {new} new under {a.under} views, {len(q)} in the queue")


def fetch(a):
    q = load(); DL.mkdir(parents=True, exist_ok=True)
    want = [v for v in q.values() if v["status"] == "new" and not (DL / f"{v['id']}.info.json").exists()]
    if want:
        (WORK / "urls.txt").write_text("\n".join(v["url"] for v in want) + "\n")
        sp.run(["yt-dlp", "-q", "--no-warnings", "--ignore-errors", "--write-info-json", "-f", "best[vcodec^=h264]/bestaudio", "-o", "%(id)s.%(ext)s",
                "-a", str(WORK / "urls.txt")], cwd=DL, timeout=1800)
    for v in q.values():
        p = DL / f"{v['id']}.info.json"
        if not p.exists(): continue
        v["caption_was"] = (json.loads(p.read_text(encoding="utf-8")).get("description") or "").strip()
        v["kind"] = "video" if (DL / f"{v['id']}.mp4").exists() else "carousel"
        v.setdefault("caption", clean_caption(v["caption_was"]))
        if v["kind"] == "video": v.setdefault("copy", str(DL / f"{v['id']}.mp4"))
    slides(q); save(q); originals(q); save(q)
    print(collections.Counter((v.get("kind"), "original" if v.get("original") else "TikTok copy only") for v in q.values()))


def slides(q):
    """A photo post's original is the carousel folder whose caption starts the same way and still has its slides."""
    key = lambda t: re.sub(r"\W+", "", t.lower())[:60]  # noqa: E731
    have = {}
    for c in sp.run(["find", str(Path.home()), "-xdev", "-path", "*/production/carousel/*/caption.txt"], capture_output=True, text=True, timeout=TIMEOUT).stdout.splitlines():
        d = Path(c).parent
        if any((d / "slides").glob("*.jpg")): have[key(Path(c).read_text(encoding="utf-8").strip().split("\n", 2)[-1])] = str(d)
    for v in q.values():
        if v.get("kind") != "carousel" or v["status"] != "new": continue
        d = have.get(key(v["caption_was"]))
        if d: v["carousel"] = v["original"] = d


def probe(p):
    try:
        r = sp.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration", "-of", "json", p],
                   capture_output=True, text=True, timeout=30)
        j = json.loads(r.stdout); s = j["streams"][0]
        return [float(j["format"]["duration"]), s["width"], s["height"]]
    except Exception: return None  # noqa: BLE001 - a broken file is simply not a match


@functools.lru_cache(maxsize=20000)
def frame(p, t):
    import numpy as np
    b = sp.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", p, "-frames:v", "1", "-vf", "scale=18:32", "-pix_fmt", "gray", "-f", "rawvideo", "-"],
               capture_output=True, timeout=30).stdout
    return np.frombuffer(b, np.uint8).astype(float) if len(b) == 576 else None


def originals(q):
    """Same length (0.6 s) and the same picture at four moments (correlation above 0.9): that file is the original. Widest wins."""
    import numpy as np
    todo = [v for v in q.values() if v.get("kind") == "video" and not v.get("original") and v["status"] == "new"]
    if not todo: return
    cp = WORK / "dur.json"; cache = json.loads(cp.read_text()) if cp.exists() else {}
    found = sp.run(["find", str(Path.home()), "-xdev", "-name", "*.mp4", "-size", "+500k", "-ipath", "*quiet*money*", "-not", "-path", "*/repost/*"],
                   capture_output=True, text=True, timeout=TIMEOUT).stdout.split("\n")
    fresh = [p for p in found if p and p not in cache]
    with ThreadPoolExecutor(5) as ex: cache.update(zip(fresh, ex.map(probe, fresh)))
    cp.write_text(json.dumps(cache))

    def one(v):
        d = (cache.get(v["copy"]) or probe(v["copy"]))[0]
        ts = [round(d * x) for x in (.12, .37, .63, .88)]   # whole seconds, so one decoded frame serves every video of that length
        mine = [frame(v["copy"], t) for t in ts]; best = None
        for p, e in cache.items():
            if not e or abs(e[0] - d) > .6 or e[2] < e[1] or e[1] < 720 or not os.path.exists(p): continue
            low = 1.0
            for t, x in zip(ts, mine):
                y = frame(p, t)
                low = min(low, 0 if x is None or y is None or x.std() < 1 or y.std() < 1 else float(np.corrcoef(x, y)[0, 1]))
                if low < .9: break
            if low >= .9 and (best is None or (e[1], low) > best[:2]): best = (e[1], low, p)
        if best: v["original"], v["original_width"], v["match"] = best[2], best[0], round(best[1], 3)
    with ThreadPoolExecutor(4) as ex: list(ex.map(one, todo))


HEAR = """import sys,json,subprocess,numpy as np
from faster_whisper import WhisperModel
m=WhisperModel('base.en',device='cpu',compute_type='int8',cpu_threads=6)
for p in sys.argv[1:]:
    a=np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',p,'-ac','1','-ar','16000','-f','f32le','-'],capture_output=True,timeout=120).stdout,np.float32)
    s,_=m.transcribe(a,beam_size=1); print(json.dumps([p,' '.join(x.text.strip() for x in s)]),flush=True)
"""


def hear(a):
    q = load(); todo = [v for v in q.values() if v.get("kind") == "video" and v["status"] == "new" and "says" not in v]
    got = {}
    if todo:
        r = sp.run([str(WHISPER), "-c", HEAR] + [v["copy"] for v in todo], capture_output=True, text=True, timeout=3000)
        got = dict(json.loads(line) for line in r.stdout.splitlines() if line.startswith("["))
        for v in todo:
            if v["copy"] in got: v["says"] = got[v["copy"]]
        if len(got) < len(todo): print("not heard:", len(todo) - len(got), r.stderr[-300:])
    for v in q.values():
        if v["status"] == "new": v["flags"] = [str(f) for f in ttpolicy.blockers(v.get("says", "") + "\n" + v.get("caption", ""))]
    save(q); print(len(got), "heard;", sum(bool(v.get("flags")) for v in q.values()), "flagged")


def ready_today(q):
    day = DAYS[dt.datetime.now().astimezone().weekday()]
    out = [v for v in q.values() if v["status"] == "ready" and v["weekday"] != day and v.get("not_before", "") <= dt.date.today().isoformat()]
    return day, sorted(out, key=lambda v: (v.get("prio", 5), not v.get("original") and v["kind"] == "video", v["posted"]))


def nxt(a):
    q = load(); day, rows = ready_today(q)
    today = dt.datetime.now().astimezone().date().isoformat()
    print(f"{day}: {sum(v.get('reposted', '')[:10] == today for v in q.values())} reposted today, {len(rows)} can go today, "
          f"{sum(v['status'] == 'ready' for v in q.values())} ready in all")
    for v in rows[:a.id and int(a.id) or 5]: print(v["id"], v["kind"], f"first {v['weekday']} {v['posted'][:10]}, {v['views']} views |", v["title"][:80])


def one_of(q, i):
    if i not in q: raise SystemExit(f"{i} is not in the queue")
    return q[i]


def stage(a):
    v = one_of(load(), a.id)
    if v["status"] != "ready": raise SystemExit(f"STOP: {a.id} is {v['status']}, not ready")
    bad = ttpolicy.blockers(v["caption"])
    if bad: raise SystemExit("STOP: caption: " + "; ".join(map(str, bad)))
    if v["kind"] == "carousel":
        src = Path(v["carousel"]); out = WORK / "ready" / src.name; (out / "slides").mkdir(parents=True, exist_ok=True)
        for f in sorted((src / "slides").glob("*.jpg")): shutil.copyfile(f, out / "slides" / f.name)
        cap = re.sub(r"(?im)^.*link in bio.*\n", "", (src / "caption.txt").read_text(encoding="utf-8"))
        (out / "caption.txt").write_text(cap, encoding="utf-8")
        print(f".venv/bin/python tools/tt-carousel-post.py {src.name} --repost --from {out.relative_to(ROOT)}"); return
    out = WORK / "ready"; out.mkdir(parents=True, exist_ok=True)
    src = Path(v.get("original") or v["copy"]); mp4 = out / f"qmr_{v['id'][-8:]}.mp4"; cap = out / f"qmr_{v['id'][-8:]}.txt"
    if not mp4.exists(): shutil.copyfile(src, mp4)
    cap.write_text(v["caption"], encoding="utf-8")
    print(f"TT_SCRATCH=.tmp TT_NO_PROMO=1 python3 tools/tt-phone-post.py {mp4.relative_to(ROOT)} {cap.relative_to(ROOT)} --hold")


def mark(a):
    q = load(); v = one_of(q, a.id)
    if a.cmd == "hold": v["status"], v["why"] = "hold", a.note or "held"
    elif a.cmd == "ready":
        if v["status"] == "reposted": raise SystemExit("already reposted once: never a third time")
        if a.caption: v["caption"] = Path(a.caption).read_text(encoding="utf-8").strip() + "\n"
        if a.prio is not None: v["prio"] = a.prio
        v["status"] = "ready"; v.pop("why", None)
    else:
        if v["status"] != "ready": raise SystemExit(f"STOP: {a.id} is {v['status']}, not ready")
        now = dt.datetime.now().astimezone()
        v.update(status="reposted", reposted=now.isoformat(timespec="minutes"), repost_weekday=DAYS[now.weekday()], reposted_as=a.note or "")
    save(q); print(a.id, v["status"])


def report(a):
    q = load(); rows = {e["id"]: e for e in listing()}; by = collections.defaultdict(list)
    for v in q.values():
        if v["status"] != "reposted": continue
        when = dt.datetime.fromisoformat(v["reposted"]).timestamp()
        if not v.get("reposted_as"):                                # the post that appeared closest to the moment we pressed Post
            near = min(rows.values(), key=lambda e: abs(e["timestamp"] - when))
            if abs(near["timestamp"] - when) < 900: v["reposted_as"] = near["id"]
        e = rows.get(v.get("reposted_as"))
        if not e: print(v["id"], "repost not found on the profile: check it was not removed"); continue
        v["repost_views"] = e["view_count"]; by[v["repost_weekday"]].append(e["view_count"])
        print(f"{v['weekday']} {v['views']:>3} -> {v['repost_weekday']} {e['view_count']:>5}  {v['title'][:70]}")
    save(q)
    for d in DAYS:
        if by[d]: print(d, f"{len(by[d])} reposts, average {sum(by[d]) / len(by[d]):.0f} views")
    print("statuses:", dict(collections.Counter(v["status"] for v in q.values())))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cmds = {"scan": scan, "fetch": fetch, "hear": hear, "hold": mark, "ready": mark, "next": nxt, "stage": stage, "done": mark, "report": report}
    p.add_argument("cmd", choices=cmds); p.add_argument("id", nargs="?"); p.add_argument("note", nargs="?")
    p.add_argument("--under", type=int, default=10); p.add_argument("--min-age-days", type=int, default=3); p.add_argument("--caption"); p.add_argument("--prio", type=int, help="1 goes first, 5 is normal, 9 last")
    a = p.parse_args(); cmds[a.cmd](a)


if __name__ == "__main__": main()
