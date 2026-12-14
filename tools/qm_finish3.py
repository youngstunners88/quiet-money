#!/usr/bin/env python3
"""Finish the owner's three Flow videos of 2026-12-14 (Drive doc "QM videos"): brand mark, Andrew voice, coded ending
with the spoken follow CTA, music bed at 20 percent, loudnorm.
  v1  Beginning (cut before its trailing "we own the") + Fly, with the Underlay vocal "We own the skyline" laid over Fly
  v2  the cliff clip as is ("They're buying seconds. We're claiming years.")
  v3  silent skateboard-delivery clip + an Andrew voiceover
usage: .venv/bin/python tools/qm_finish3.py [v1 v2 v3]   sources: staging/qm3-1214/src/*.mp4
Output: staging/qm3-1214/out/<key>_final.mp4 and distribution/queue/2026-12-14/<key>/{video.mp4,tiktok.txt}."""
import asyncio, os, shutil, subprocess, sys, wave
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import qm_postedit as pe
FF, W, H, FPS, SR = pe.FF, pe.W, pe.H, pe.FPS, pe.SR
DAY = "2026-12-14"
BASE = f"{ROOT}/staging/qm3-1214"
SRC, TMP, OUT = f"{BASE}/src", f"{BASE}/tmp", f"{BASE}/out"
VOICE, RATE = "en-US-AndrewMultilingualNeural", "+0%"
CTA_SAY = "Follow Quiet Money for the money rules school never taught you."
CTA_CARD = "Follow for the money rules school never taught you."
END_LEN = 4.6
V3_SAY = "His sister cooks. The phone rings. He grabs the board and crosses town in minutes. Their kitchen, their business."
V = {  # key: ending style, music bed, caption
 "v1": ("sweep", "escape-2", "Account closed, boss. They own the desk. We own the skyline.\n\nEscaping the rat race starts the day you build something of your own."),
 "v2": ("spin", "playbook-2", "They're chasing seconds. We're claiming years.\n\nTime is the one thing you never get back."),
 "v3": ("drop", "story-1", "His sister cooks. He delivers on a skateboard.\n\nA family kitchen, one phone and a board: that's a business."),
}
HASH = "#QuietMoney #MoneyRules #RatRace #FinancialFreedom #SmallBusiness"

def run(cmd): subprocess.run(cmd, check=True, timeout=900, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
def dur(p): return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p], capture_output=True, text=True, timeout=60).stdout)

def tts(text, out):
    import edge_tts
    os.environ.setdefault("SSL_CERT_FILE", "/etc/ssl/certs/ca-certificates.crt")
    import time
    for i in range(6):  # edge's DNS name fails now and then; retry
        try: asyncio.run(edge_tts.Communicate(text, VOICE, rate=RATE).save(out + ".mp3")); break
        except Exception:
            if i == 5: raise
            time.sleep(5)
    run([FF, "-y", "-i", out + ".mp3", "-ar", str(SR), "-ac", "2", out])
    return dur(out)

def ending(key, style, out):
    """coded ending: house coin + wordmark animation, CTA card on the first spoken word, Andrew says the CTA"""
    pe.T_LESSON = 0.55                                    # the card lands with the voice
    L = pe.layers(CTA_CARD)
    parts = {"word_t": {"drop": 0.8, "spin": 0.9, "sweep": 0}[style]}
    sfx = f"{TMP}/{key}-sfx.wav"; pe.T_END_SAVE = pe.T_END; pe.T_END = END_LEN
    a = pe.sfx(style); pe.T_END = pe.T_END_SAVE
    with wave.open(sfx, "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(a.tobytes())
    cta = f"{TMP}/{key}-cta.wav"; d = tts(CTA_SAY, cta)
    assert d < END_LEN - 0.7, f"CTA voice {d:.2f}s too long"
    p = subprocess.Popen([FF, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-i", sfx, "-i", cta, "-filter_complex",
                          f"[1:a]aformat=channel_layouts=stereo,volume=0.6[s];[2:a]adelay=500|500,volume=1.6[c];[s][c]amix=inputs=2:duration=longest:normalize=0,apad[a];"
                          f"[0:v]fade=t=out:st={END_LEN-0.3}:d=0.3[v]", "-map", "[v]", "-map", "[a]",
                          "-c:v", "libx264", "-crf", "14", "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "aac", "-ar", str(SR), "-b:a", "192k",
                          "-t", str(END_LEN), out], stdin=subprocess.PIPE)
    for i in range(int(END_LEN * FPS)): p.stdin.write(pe.frame(style, i / FPS, L, parts).tobytes())
    p.stdin.close(); assert p.wait() == 0

def brandmark(inp, out, afilter="anull"):
    wm = f"{ROOT}/channel/brand-kit/watermark.png"
    run([FF, "-y", "-i", inp, "-i", wm, "-filter_complex",
         f"[0:v]scale={W}:{H}:flags=lanczos,format=yuv420p[b];[b][1:v]overlay=W-w-40:H-h-40:format=auto,fps={FPS}[v];"
         f"[0:a]aresample={SR},aformat=channel_layouts=stereo,{afilter}[a]",
         "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf", "14", "-preset", "slow", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", out])

def main_cut(key):
    m = f"{TMP}/{key}-main.mp4"
    if key == "v1":
        # Beginning to 7.2 s (its last words "we own the" are cut), then Fly with the Underlay line over its first 2.1 s
        run([FF, "-y", "-i", f"{SRC}/v1_beginning.mp4", "-i", f"{SRC}/v1_fly.mp4", "-i", f"{SRC}/v1_underlay.mp4", "-filter_complex",
             f"[0:v]trim=0:7.2,setpts=PTS-STARTPTS[a0v];[0:a]atrim=0:7.2,asetpts=PTS-STARTPTS,afade=t=out:st=7.0:d=0.2[a0a];"
             f"[1:v]setpts=PTS-STARTPTS[a1v];[1:a]aresample={SR},volume=0.35[fly];[2:a]aresample={SR},adelay=150|150,volume=1.5[ul];"
             f"[fly][ul]amix=inputs=2:duration=first:normalize=0[a1a];"
             f"[a0a]aresample={SR}[a0r];[a0v][a0r][a1v][a1a]concat=n=2:v=1:a=1[v][a]",
             "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf", "12", "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "256k", f"{TMP}/v1-raw.mp4"])
        brandmark(f"{TMP}/v1-raw.mp4", m)
    elif key == "v2":
        brandmark(f"{SRC}/v2.mp4", m)
    else:
        vo = f"{TMP}/v3-vo.wav"; d = tts(V3_SAY, vo)
        clip = dur(f"{SRC}/v3.mp4")
        assert d < clip + 0.4, f"v3 voiceover {d:.2f}s longer than the clip {clip:.2f}s"
        run([FF, "-y", "-i", f"{SRC}/v3.mp4", "-i", vo, "-filter_complex",
             f"[0:a]aresample={SR},volume=0.5[amb];[1:a]adelay=200|200,volume=1.5[vo];[amb][vo]amix=inputs=2:duration=first:normalize=0[a]",
             "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", f"{TMP}/v3-raw.mp4"])
        brandmark(f"{TMP}/v3-raw.mp4", m)
    return m

def build(key):
    style, music, cap = V[key]
    os.makedirs(TMP, exist_ok=True); os.makedirs(OUT, exist_ok=True)
    m = main_cut(key); end = f"{TMP}/{key}-ending.mp4"; ending(key, style, end)
    total = dur(m) + END_LEN; final = f"{OUT}/{key}_final.mp4"
    run([FF, "-y", "-i", m, "-i", end, "-stream_loop", "-1", "-i", f"{ROOT}/assets/music/{music}.mp3", "-filter_complex",
         f"[0:v][0:a][1:v][1:a]concat=n=2:v=1:a=1[v][ca];[ca]loudnorm=I=-14:TP=-1.5:LRA=11[vo];"
         f"[2:a]aresample={SR},aformat=channel_layouts=stereo,volume=0.2,afade=t=in:d=0.6[m];"
         f"[vo][m]amix=inputs=2:duration=first:normalize=0,afade=t=out:st={total-1.0:.2f}:d=1.0,alimiter=limit=0.95[a]",
         "-map", "[v]", "-map", "[a]", "-r", str(FPS), "-c:v", "libx264", "-crf", "14", "-preset", "slow", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", "-t", f"{total:.2f}", final])
    qd = f"{ROOT}/distribution/queue/{DAY}/{key}"; os.makedirs(qd, exist_ok=True)
    shutil.copy2(final, f"{qd}/video.mp4")
    open(f"{qd}/tiktok.txt", "w").write(f"{cap}\n\nFollow for the money rules school never taught you.\n\n{HASH}\n")
    return final, total

if __name__ == "__main__":
    for k in sys.argv[1:] or list(V):
        try: print("[THREAD 1] job=%s action=build result=%s" % (k, build(k)))
        except Exception as e: print("[THREAD 1] job=%s action=build result=FAIL %s" % (k, getattr(e, "stderr", b"") or e))
