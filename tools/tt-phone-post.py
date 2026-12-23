#!/usr/bin/env python3
"""Post one video to TikTok through the app on the owner's phone (adb + UI tree). usage: tt-phone-post.py VIDEO.mp4 CAPTION.txt [--page-only] [--hold] [--confirm-preview]
--hold stops on the filled post page so a person or agent can look at it and tap Post; TT_NO_PROMO=1 skips the brand disclosure.
Flow: Create -> gallery -> '+' (grant the new file) -> pick the newest tile -> Next -> Next -> caption -> More options -> AI-generated content on -> Post."""
import re,subprocess,sys,time,html,difflib,os
SC=os.environ.get("TT_SCRATCH","/tmp")
def adb(c): return subprocess.run(["adb","shell",c],capture_output=True,text=True).stdout
def tree():
    x=subprocess.run("adb exec-out uiautomator dump /dev/tty",shell=True,capture_output=True,text=True).stdout
    out=[]
    for m in re.finditer(r'<node[^>]*?text="([^"]*)"[^>]*?content-desc="([^"]*)"[^>]*?bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"',x):
        t=html.unescape(m.group(1) or m.group(2)).replace("\n"," ")
        if t: out.append((t,(int(m.group(3))+int(m.group(5)))//2,(int(m.group(4))+int(m.group(6)))//2))
    return out
def find(pred,wait=0):
    end=time.time()+wait
    while True:
        for t,x,y in tree():
            if pred(t): return t,x,y
        if time.time()>=end: return None
        time.sleep(1.5)
def tap(p): adb(f"input tap {p[1]} {p[2]}")
def shot(n): subprocess.run(f"adb exec-out screencap -p > {SC}/tt_{n}.png",shell=True)
def die(msg): shot("fail"); print("FAIL:",msg); sys.exit(1)
def step(label,pred,wait=8):
    p=find(pred,wait)
    if not p: die(label)
    tap(p); time.sleep(2.5); return p
def ascii_safe(x): return x.replace("—",", ").replace("–","-").replace("’","'").replace("‘","'").replace("“",'"').replace("”",'"')
def rawtype(s):
    for pi,part in enumerate(s.split("'")):
        if pi: adb("input keyevent 75")
        for i in range(0,len(part),10):
            adb("input text '"+part[i:i+10].replace(" ","%s")+"'"); time.sleep(0.45)
def newlines_type(s):
    for li,line in enumerate(s.split("\n")):
        if li: adb("input keyevent 66"); time.sleep(0.2)
        rawtype(line)
def caption_text():
    c=[t for t,_,_ in tree() if t.startswith(want[:25])]
    return max(c,key=len) if c else None
def sync(rounds=5):
    wn=want.replace("\n"," ")
    for attempt in range(rounds):
        adb("input keycombination 113 29"); time.sleep(0.5); adb("input keyevent 67"); time.sleep(0.8)
        newlines_type(want); time.sleep(2)
        got=caption_text()
        if got and re.sub(r"\s+"," ",got).strip().lower()==re.sub(r"\s+"," ",wn).strip().lower(): return True   # the keyboard capitalizes a word after some hashtags or periods: cosmetic
        print("caption differs:",repr(got)[:200])
    return False
video,capfile=sys.argv[1],sys.argv[2]
page_only="--page-only" in sys.argv
dur=(sys.argv[sys.argv.index("--dur")+1] if "--dur" in sys.argv else "")   # mm:ss of the video, to pick the right tile
want=ascii_safe(open(capfile,encoding="utf-8").read().strip())
if re.search(r"#\w+\s*$",want): want+="\n\nEducation, not financial advice."   # a caption that ends on a hashtag gets the last tag autocompleted into another one (#quietmoney -> #quietmoneyclothing)
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),".."))
from faceless import ttpolicy                                      # skill faceless-tiktok-policy: refuse wording that can trip TikTok's rules
bad=ttpolicy.blockers(want)
if bad and "--allow-wording" not in sys.argv: die("risky wording, reword first:\n"+"\n".join(map(str,bad)))
PROMO=ttpolicy.needs_commercial_disclosure(want) and not os.environ.get("TT_NO_PROMO")
tags=re.findall(r"#\w+",want)
if len(tags)>5:
    for t in tags[5:]: want=want.replace(" "+t,"",1)
if any(ord(c)>127 for c in want): die("non-ASCII in caption")
if not page_only:
    fn=os.path.basename(os.path.dirname(os.path.abspath(video)))+"_"+os.path.basename(video)   # unique name per video: several packs all call theirs video.mp4 and overwrite each other on the phone
    subprocess.run(["adb","push",video,f"/sdcard/Download/QuietMoney/{fn}"],capture_output=True)
    adb(f"touch /sdcard/Download/QuietMoney/{fn}; am broadcast -a android.intent.action.MEDIA_SCANNER_SCAN_FILE -d file:///sdcard/Download/QuietMoney/{fn}")
    adb("am force-stop com.ss.android.ugc.trill"); time.sleep(1); adb("monkey -p com.ss.android.ugc.trill 1"); time.sleep(6)
    for _ in range(3):
        d=find(lambda t:t in("Don\u2019t allow","Not now","Dismiss"),2)    # permission and promo pop-ups: decline
        if d: tap(d); time.sleep(1.5)
    time.sleep(4)
    for attempt in range(4):                                           # the feed, camera and gallery load slowly when the phone is short of memory
        if not find(lambda t:t=="Recents",1):
            if not find(lambda t:t=="Add sound",1): adb("input tap 540 2272"); time.sleep(5)
            adb("input tap 113 2172"); time.sleep(4)                   # gallery thumbnail (bottom left of the camera)
            if not find(lambda t:t=="Recents",2): adb("input tap 113 2255"); time.sleep(4)   # same thumbnail when the camera permission screen shifts the layout
        if find(lambda t:t=="Recents",6): break
        adb("input keyevent 4"); time.sleep(2)
    if not find(lambda t:t=="Recents",3): die("gallery did not open")
    adb("input tap 185 808"); time.sleep(3)                            # '+' tile: pick more media for TikTok
    def _px(x,y):
        subprocess.run(f"adb exec-out screencap -p > {SC}/tt_px.png",shell=True)
        r=subprocess.run(f'ffmpeg -v error -i {SC}/tt_px.png -vf "crop=4:4:{x}:{y},scale=1:1" -frames:v 1 -f rawvideo -pix_fmt rgb24 -',shell=True,capture_output=True).stdout
        return list(r[:3]) if len(r)>=3 else [0,0,0]
    def _preview():   # pink Next at the bottom right, white AutoCut at the bottom left; the UI tree is empty while the preview plays
        n=_px(950,2240); a=_px(110,2240); return n[0]>200 and n[1]<110 and min(a)>220
    DIRECT=False
    for _ in range(5):
        if _preview(): DIRECT=True; break
        time.sleep(1.5)                                                # 2026-12 layout: that spot is the newest tile and opens its preview
    if DIRECT:
        shot("preview"); print("direct preview of the newest tile: check",SC+"/tt_preview.png")
        if "--confirm-preview" not in sys.argv: print("stopped at preview; rerun with --confirm-preview after checking"); sys.exit(2)
        adb("input tap 792 2240"); time.sleep(4)
        step("Next 2",lambda t:t=="Next",10); time.sleep(3)
    else:
        p=find(lambda t:t.startswith("Video taken on") and (not dur or t.endswith("duration "+dur)),8)
        if not p: die("system picker has no videos")
        tap(p); time.sleep(1.5)
        step("Done",lambda t:t=="Done",5); time.sleep(3)
    if not DIRECT:
        def avg(cmd):
            r=subprocess.run(cmd,shell=True,capture_output=True); return list(r.stdout[:3]) if len(r.stdout)>=3 else None
        want_rgb=avg(f'ffmpeg -v error -ss 0.3 -i "{video}" -frames:v 1 -vf scale=1:1 -f rawvideo -pix_fmt rgb24 -')
        def tile_diff(x,y):
            """average colour of the tile's thumbnail (the duration label sits at its bottom right) against the file's first frame"""
            subprocess.run(f"adb exec-out screencap -p > {SC}/tt_grid.png",shell=True)
            got=avg(f'ffmpeg -v error -i {SC}/tt_grid.png -vf "crop=200:200:{max(x-260,0)}:{max(y-300,0)},scale=1:1" -frames:v 1 -f rawvideo -pix_fmt rgb24 -')
            if not got or not want_rgb: return 999
            return sum(abs(a-b) for a,b in zip(got,want_rgb))
        try: _d=float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",video],text=True))
        except Exception: _d=None
        grid={dur} | ({f"{int(round(_d))//60:02d}:{int(round(_d))%60:02d}"} if _d else set())   # the system picker truncates the length, the gallery grid rounds it
        tiles=[(t,x,y) for t,x,y in tree() if t in grid]
        for _ in range(6):                                                                  # the granted file can sit below the first screen of the grid
            if tiles: break
            adb("input swipe 540 1700 540 700 400"); time.sleep(1.5)
            tiles=[(t,x,y) for t,x,y in tree() if t in grid]
        if "--grid" in sys.argv: print("grid tiles:",tiles); sys.exit(0)                   # stop at the gallery grid so the right tile can be picked by eye
        if os.environ.get("TT_PICK"): tiles=[(dur,)+tuple(map(int,os.environ["TT_PICK"].split(",")))]   # TT_PICK="x,y": tap this tile's duration label position
        scored=sorted(((tile_diff(x,y),x,y) for t,x,y in tiles),key=lambda r:r[0])
        print("tiles of that length (colour diff, x, y):",scored)
        if not scored: die("no gallery tile of that length")
        if len(scored)>1 and scored[0][0]>45: die("several tiles of that length and none clearly matches the file: pick the right one by hand")
        if len(scored)>1: print("several near-identical tiles: older copies of the same video, taking the first")
        _,x,y=scored[0]; adb(f"input tap {x-150} {y-150}"); time.sleep(2.5)
    if not DIRECT:
        nx=find(lambda t:t=="Next" or t.startswith("Next ("),8)
        if not nx: die("Next missing")
        tap(nx); time.sleep(3)
        step("Next 2",lambda t:t=="Next",10); time.sleep(3)
if not find(lambda t:t.startswith("Add description") or t.startswith(want[:20]),10): die("post page missing")
adb("input tap 344 477"); time.sleep(1.5)
if not sync(): die("caption does not match")
print("caption ok")
if "mInputShown=true" in adb("dumpsys input_method"): adb("input tap 900 785"); time.sleep(1.5)   # close the keyboard by tapping blank space (the back key can leave the page)
time.sleep(1.5)
_m=find(lambda t:t in("More","More options"),6)                    # More options: find it by text (its height moves with the caption length)
if _m: adb(f"input tap 540 {_m[2]}")
else: adb("input tap 540 1383")
time.sleep(3.5)
if not find(lambda t:"AI-generated content" in t,10): die("AI-generated content row missing")
if PROMO:                                                          # promoting our own offer: TikTok requires Content disclosure -> Your brand
    adb("input tap 540 2013"); time.sleep(3)
    adb("input tap 948 472"); time.sleep(1.5); adb("input tap 982 685"); time.sleep(1.5); adb("input tap 541 2208"); time.sleep(2.5)
    c=find(lambda t:t=="Continue",5)
    if c: tap(c); time.sleep(3)
    if not find(lambda t:"AI-generated content" in t,6): die("did not return to More options after the disclosure setting")
    print("brand disclosure on")
if "--explore" in sys.argv: print("explore: stopped with More options open"); sys.exit(0)
def ai_on():
    x=subprocess.run("adb exec-out uiautomator dump /dev/tty",shell=True,capture_output=True,text=True).stdout
    return bool(re.search(r'content-desc="AI-generated content,[^>]*checked="true"',x))
adb("input tap 924 2172"); time.sleep(2)
shot("ai_on")
if not ai_on(): die("AI-generated content label did not turn on")
adb("input keyevent 4"); time.sleep(2)
if not find(lambda t:t=="Post",6): die("post button missing")
shot("before_post")
if "--hold" in sys.argv: print("HOLD: on the post page, look at tt_before_post.png and tt_ai_on.png, then tap Post"); sys.exit(0)
step("Post",lambda t:t=="Post",6)
for i in range(40):
    if find(lambda t:t in("Uploading","Posting"),2) is None and i>2: break
    time.sleep(3)
time.sleep(6); shot("after_post"); print("POSTED",os.path.basename(video))
