"""d22 code-drawn films (02 Bitcoin hike, 09 the hour tiles, 07 Sam, 04 cards): one continuous time line each, drawn with cairo, timed to the spoken words.
usage: python3 production/d22/drawn.py SLOT [beat ...] | SLOT --sheet      (system python: needs cairo + numpy)"""
import bisect, json, math, os, random, subprocess, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

R = Path(__file__).resolve().parents[2]
_fc = R / ".tmp/d22-fonts.conf"; _fc.parent.mkdir(exist_ok=True)               # the repo's own fonts, without installing anything
_fc.write_text(f'<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd"><fontconfig><include>/etc/fonts/fonts.conf</include><dir>{R}/assets/fonts</dir></fontconfig>')
os.environ["FONTCONFIG_FILE"] = str(_fc)
import cairo
W, H, FPS = 1080, 1920, 30
GOLD, WHITE, GREEN, RED, INK = (1, .82, .25), (1, 1, 1), (.18, .90, .62), (1, .36, .28), (.07, .07, .09)
cl = lambda p: min(1, max(0, p))
def io(p): p = cl(p); return p * p * (3 - 2 * p)
def out(p): return 1 - (1 - cl(p)) ** 3
def back(p): p = cl(p); return 1 + 2.7 * (p - 1) ** 3 + 1.7 * (p - 1) ** 2
lerp = lambda a, b, p: a + (b - a) * p


class Voice:
    def __init__(self, slot):
        v = json.loads((R / f"production/voice/d22-2026-12-22/{slot:02d}.voice.json").read_text())
        self.beats, self.words, self.dur = v["beats"], v["words"], v["duration"]
    def s(self, n): return self.beats[n - 1][0]
    def e(self, n): return self.beats[n - 1][1]
    def n(self, t): return max(1, min(len(self.beats), bisect.bisect_right([b[0] for b in self.beats], t + 1e-6)))
    def at(self, n, word, k=0):
        """start time of the k-th word in beat n that begins with `word`"""
        hits = [w["start"] for w in self.words if self.s(n) - .02 <= w["start"] < self.e(n) and w["w"].lower().strip(".,'?!\"").startswith(word)]
        if len(hits) <= k: raise KeyError((n, word))
        return hits[k]


def rgb(c, col, a=1): c.set_source_rgba(*col, a)
def text(c, s, x, y, size, col=WHITE, font="Montserrat Black", a=1, anchor=.5, stroke=0, sc=(0, 0, 0)):
    c.select_font_face("Montserrat ExtraBold" if font == "Montserrat" else font, 0, 0); c.set_font_size(size); e = c.text_extents(s)
    c.move_to(x - e.width * anchor - e.x_bearing, y); c.text_path(s)
    if stroke: c.set_line_width(stroke); c.set_line_join(1); rgb(c, sc, a); c.stroke_preserve()
    rgb(c, col, a); c.fill()
def pop(c, s, x, y, size, p, **k):
    if p <= 0: return
    c.save(); c.translate(x, y); z = max(.01, back(p)); c.scale(z, z); text(c, s, 0, 0, size, **k); c.restore()
def rr(c, x, y, w, h, r):
    r = min(r, w / 2, h / 2); c.new_sub_path(); c.arc(x + w - r, y + r, r, -math.pi / 2, 0); c.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    c.arc(x + r, y + h - r, r, math.pi / 2, math.pi); c.arc(x + r, y + r, r, math.pi, 1.5 * math.pi); c.close_path()
def grad(c, a, b, y0=0, y1=H):
    g = cairo.LinearGradient(0, y0, 0, y1); g.add_color_stop_rgb(0, *a); g.add_color_stop_rgb(1, *b); c.set_source(g); c.paint()
def glow(c, x, y, r, col, a):
    g = cairo.RadialGradient(x, y, 0, x, y, r); g.add_color_stop_rgba(0, *col, a); g.add_color_stop_rgba(1, *col, 0); c.set_source(g); c.arc(x, y, r, 0, 7); c.fill()


# ================================================================ 02: the hike
PTS = [(2015.04, 210.56, "JAN 2015", "$210"), (2017.96, 19423.58, "DEC 2017", "$19K"), (2018.96, 3216.15, "DEC 2018", "$3.2K"),
       (2021.86, 67538.88, "NOV 2021", "$67K"), (2022.89, 15794.33, "NOV 2022", "$16K"), (2025.77, 124739.81, "OCT 2025", "$125K"), (2026.97, 45543, "TODAY", "$46K")]
lx = lambda yr: (yr - 2015.04) * 420
ly = lambda p: -(math.log10(p) - math.log10(210.56)) * 1000
P2 = [(lx(a), ly(b)) for a, b, *_ in PTS]
FALLS = [(1, 2), (3, 4), (5, 6)]


def ridge(u):                                                               # u = 0..6 along the snapshots
    i = min(5, int(u)); f = u - i; a, b = P2[i], P2[i + 1]; return lerp(a[0], b[0], f), lerp(a[1], b[1], f)


def film02(c, t, V):
    n = V.n(t); A = V.at
    keys = [(0, 0), (V.s(2), 0), (A(3, "nineteen") - .9, .02), (A(3, "nineteen") + .1, 1), (A(3, "three") - .5, 1.02), (A(3, "three") + .3, 2), (V.s(5), 2), (A(5, "sixty") + .1, 3),
            (A(5, "sixteen") - .7, 3.02), (A(5, "sixteen") + .2, 4), (V.s(6) + .2, 4), (A(6, "one") + .3, 5), (A(6, "today"), 5.02), (A(6, "forty") + .3, 6), (99, 6)]
    k = max(i for i, q in enumerate(keys) if q[0] <= t); a, b = keys[k], keys[min(k + 1, len(keys) - 1)]
    u = lerp(a[1], b[1], io((t - a[0]) / max(.01, b[0] - a[0]))); hx, hy = ridge(u)
    full = (P2[6][0] / 2 + 80, -1480, .180)                                   # camera: x, y, zoom
    near = (hx + 40, hy - 60, .60)
    if n == 1: q = io((t - (V.e(1) - 2.2)) / 2.0); cam = [lerp(i, j, q) for i, j in zip((full[0], full[1], .186), near)]
    elif n <= 6: q = io((t - (V.e(6) - .8)) / .8); cam = [lerp(i, j, q) for i, j in zip(near, full)]
    else: cam = list(full); cam[2] *= 1 + .02 * math.sin((t - V.s(7)) * .5); cam[0] += 1950 * (io((t - V.s(10)) / 1.1) - io((t - V.s(11)) / .8))
    if n == 4: cam[2] *= 1 + .05 * math.sin(io((t - V.s(4)) / 2) * math.pi)
    X = lambda x: (x - cam[0]) * cam[2] + W / 2
    Y = lambda y: (y - cam[1]) * cam[2] + 760
    danger = max([math.exp(-abs(u - m) * 3.2) for m in (1.6, 3.6, 5.6)]) if n <= 6 else 0
    grad(c, (.03 + .10 * danger, .05, .13), (.10 + .14 * danger, .11, .24))
    r = random.Random(4)
    for i in range(150):
        x, y, z = r.random() * W * 1.3, r.random() * 1250, r.random(); rgb(c, WHITE, (.25 + .6 * z) * (.6 + .4 * math.sin(t * 2 + i)))
        c.arc((x - cam[0] * .03 * (z + .4)) % (W * 1.2) - 60, y, .8 + 1.8 * z, 0, 7); c.fill()
    for d, (sp, base, amp, col) in enumerate(((.10, 1080, 190, (.10, .13, .27)), (.22, 1230, 150, (.08, .10, .22)))):      # far ranges, parallax
        c.move_to(-20, H)
        for i in range(-1, 60):
            x = i * 20; wx = x + cam[0] * sp; c.line_to(x, base - amp * (math.sin(wx / 170 + d) * .5 + math.sin(wx / 71 + d * 3) * .3 + math.sin(wx / 37) * .12))
        c.line_to(W + 20, H); c.close_path(); rgb(c, col); c.fill()
    ghost = 1 if n == 1 else 0
    uu = 6 if ghost else u; pts = [P2[i] for i in range(int(uu) + 1)] + ([ridge(uu)] if uu < 6 else [])
    if len(pts) > 1:                                                         # the mountain under the line
        c.move_to(X(pts[0][0]) - 900, H + 10); c.line_to(X(pts[0][0]) - 900, Y(pts[0][1]) + 30)
        for p in pts: c.line_to(X(p[0]), Y(p[1]))
        c.line_to(X(pts[-1][0]), H + 10); c.close_path(); g = cairo.LinearGradient(0, Y(-2800), 0, Y(260))
        g.add_color_stop_rgba(0, .36, .30, .30, .95); g.add_color_stop_rgba(1, .06, .07, .15, 1); c.set_source(g); c.fill()
        ex, ey = X(pts[-1][0]), Y(pts[-1][1]); c.push_group(); c.rectangle(ex - 1, ey, 430, H); c.set_source(g); c.fill(); c.pop_group_to_source()      # past today the ground fades into the dark: no future is drawn
        m = cairo.LinearGradient(ex, 0, ex + 420, 0); m.add_color_stop_rgba(0, 0, 0, 0, 1); m.add_color_stop_rgba(1, 0, 0, 0, 0); c.mask(m)
        for i in range(len(pts) - 1):
            dn = pts[i + 1][1] > pts[i][1]; col = RED if dn else GOLD
            for lw, al in ((26, .13), (13, .25), (6, 1)):
                c.move_to(X(pts[i][0]), Y(pts[i][1])); c.line_to(X(pts[i + 1][0]), Y(pts[i + 1][1])); c.set_line_cap(1); c.set_line_width(lw * (1 if n <= 6 else .85)); rgb(c, col, al); c.stroke()
    if ghost:                                                                # declared finished, again and again: red crosses stamp the chart
        for j, (yr, pr) in enumerate(((2015.1, 230), (2017, 3000), (2018.9, 3400), (2020.2, 14000), (2022.8, 17000), (2024.4, 52000), (2026.8, 48000))):
            p = cl((t - 1.2 - j * .24) * 6)
            if p > 0 and t < V.e(1) - 2.2 + .5:
                x, y, z = X(lx(yr)), Y(ly(pr)), 46 * (2.2 - 1.2 * out(p)); rgb(c, RED, p); c.set_line_width(15); c.set_line_cap(1)
                c.move_to(x - z, y - z); c.line_to(x + z, y + z); c.move_to(x + z, y - z); c.line_to(x - z, y + z); c.stroke()
    if n >= 2:                                                               # posts at each snapshot
        for i, (_, _, d, s) in enumerate(PTS):
            p = cl((u - i + .02) * 40) if i else cl((t - A(2, "two") + .1) * 4)
            if p <= 0: continue
            x, y = X(P2[i][0]), Y(P2[i][1]); big = n <= 6; low = i in (0, 2, 4)
            if big and abs(u - i) < .75 and n != 4 and t < V.e(6) - .75:
                yy = y - 210; c.move_to(x, y); c.line_to(x, yy + 40); c.set_line_width(5); rgb(c, WHITE, .8 * p); c.stroke()
                pop(c, s, x, yy, 150, p, font="Anton", col=RED if i in (2, 4, 6) else GOLD, stroke=12); text(c, d, x, yy - 165, 42, a=p, stroke=8)
            elif not big:
                hot = n == 8 and low
                rgb(c, WHITE); c.arc(x, y, 11, 0, 7); c.fill()
                if n in (7, 11, 12) or (n >= 8 and low): text(c, s, x + (88 if i == 0 else 0), y + (12 if i == 0 else 62 if low or i == 6 else -34), 40 if not hot else 46, col=WHITE, stroke=8)
    if n >= 7:
        for i, (w8) in ((0, "two"), (2, "three"), (4, "sixteen")):             # the lows light up and climb
            p = cl((t - (V.s(7) + 1.6 + i * .15)) * 3) if n == 7 else 1
            if n == 8: p = 1 + 1.3 * math.exp(-max(0, t - A(8, w8)) * 3) * (t >= A(8, w8))
            if n > 9 and n != 11: p *= .5
            x, y = X(P2[i][0]), Y(P2[i][1]); glow(c, x, y, 95 * p, GREEN, .7 * min(1, p)); rgb(c, GREEN); c.arc(x, y, 17 * min(1.6, p), 0, 7); c.fill()
        if n in (8, 9):
            q = 1 if n == 9 else out((t - A(8, "above") + 1.2) / 1.2); L = [P2[0], P2[2], P2[4]]; c.set_dash([18, 14]); c.set_line_width(8); rgb(c, GREEN)
            c.move_to(X(L[0][0]), Y(L[0][1])); f = q * 2
            for j in (0, 1):
                g = cl(f - j)
                if g > 0: c.line_to(X(lerp(L[j][0], L[j + 1][0], g)), Y(lerp(L[j][1], L[j + 1][1], g)))
            c.stroke(); c.set_dash([])
        if n == 7: pop(c, "LOOK AT", 540, 340, 130, (t - A(7, "look")) * 3, font="Anton", col=GREEN, stroke=12); pop(c, "THE LOWS", 540, 480, 130, (t - A(7, "lows")) * 3, font="Anton", col=GREEN, stroke=12)
        if n == 8: pop(c, "HIGHER LOWS", 540, 430, 130, (t - A(8, "far")) * 3, font="Anton", col=GREEN, stroke=12)
        if n == 9: pop(c, "A PAST PATTERN", 540, 350, 112, (t - A(9, "pattern")) * 3, font="Anton", col=GREEN, stroke=12); pop(c, "NOT A PROMISE", 540, 470, 112, (t - A(9, "not")) * 3, font="Anton", col=WHITE, stroke=12)
        if n == 10:                                                          # fog on the path ahead, many dotted ways out of it, none favoured
            x0, y0 = X(P2[6][0]), Y(P2[6][1])
            for j in range(9):
                p = out((t - V.s(10) - .2 - j * .12) / 1.4); an = (-62 + j * 15.5) * math.pi / 180; c.set_dash([10, 13], -t * 30); c.set_line_width(6); rgb(c, WHITE, .75)
                c.move_to(x0, y0); c.curve_to(x0 + 50 * p, y0, x0 + 80 * p, y0 + 90 * p * math.sin(an), x0 + 175 * p, y0 + 330 * p * math.sin(an)); c.stroke()
            c.set_dash([])
            for j in range(12): glow(c, x0 + 90 + 45 * math.sin(j * 2 + t * .4), y0 - 330 + j * 60, 190, (.75, .80, .92), .15)
            pop(c, "NOBODY KNOWS", 540, 430, 130, (t - V.s(10)) * 3, font="Anton", stroke=12); pop(c, "?", x0 + 270, y0 + 40, 230, (t - A(10, "bottoms")) * 3, font="Anton", stroke=12)
        if n == 11: pop(c, "UP OVER YEARS", 540, 320, 118, (t - A(11, "up")) * 3, font="Anton", col=GOLD, stroke=12); pop(c, "WITH BRUTAL FALLS", 540, 435, 100, (t - A(11, "falls")) * 3, font="Anton", col=RED, stroke=12)
        if n >= 11:
            for j, (i, k2) in enumerate(FALLS):
                p = cl((t - (A(11, "falls") if n == 11 else V.s(12))) * 4 - j * .7); d = round(100 * (1 - PTS[k2][1] / PTS[i][1])); mx, my = X((P2[i][0] + P2[k2][0]) / 2), Y((P2[i][1] + P2[k2][1]) / 2)
                if n == 12 and p > 0:
                    z = 1 + .18 * math.exp(-((t - A(12, "which") - j * .55) % 9) * 4) * (t > A(12, "which") + j * .55); pop(c, f"-{d}%", X(P2[k2][0]) - (30 if k2 == 6 else 0), Y(P2[k2][1]) + 142, 78 * z, p, font="Anton", col=RED, stroke=9)
        if n == 12: pop(c, "WHICH FALL", 540, 320, 118, (t - A(12, "which")) * 3, font="Anton", stroke=12); pop(c, "SHAKES YOU OUT?", 540, 435, 104, (t - A(12, "shaken")) * 3, font="Anton", stroke=12)
    if n == 4: pop(c, "-83%", 540, 520, 230, (t - V.s(4)) * 3, font="Anton", col=RED, stroke=16)
    if n > 1 or t > V.e(1) - 1.4:                                             # the walker with a lantern
        z = 1.0 if n <= 6 else .62; x, y = X(hx), Y(hy); fall = n <= 6 and abs(keys[min(k + 1, len(keys) - 1)][1] - int(keys[k][1])) > .5 and b[1] > a[1] and ridge(min(6, u + .01))[1] > hy
        st = math.sin(u * 60) if a[1] != b[1] else 0; c.save(); c.translate(x, y); c.scale(z, z); c.rotate(.5 if fall else 0); glow(c, 34, -52, 170, GOLD, .55); rgb(c, WHITE); c.set_line_width(9); c.set_line_cap(1)
        c.arc(0, -98, 17, 0, 7); c.fill(); c.move_to(0, -80); c.line_to(0, -38); c.line_to(-16 * st - 6, 0); c.move_to(0, -38); c.line_to(16 * st + 6, 0)
        c.move_to(0, -70); c.line_to(32, -60 - (22 if fall else 0)); c.move_to(0, -70); c.line_to(-22, -52 - (44 if fall else 0)); c.stroke(); rgb(c, GOLD); rr(c, 25, -62, 18, 24, 5); c.fill(); c.restore()
    text(c, "CoinGecko daily snapshots. Log scale. Lines join the dated points.", 540, 1395, 25, font="Montserrat", a=.8, stroke=5)
    text(c, "Not financial advice.", 540, 1432, 25, font="Montserrat", a=.8, stroke=5)


# ================================================================ 09: forty gold tiles, ten grey ones, and the gold levels out
def film09(c, t, V):
    n = V.n(t); A = V.at; grad(c, (.04, .17, .19), (.02, .08, .11)); glow(c, 540, 700, 900, (.10, .42, .42), .35)
    def tile(x, y, s, fill, col=GOLD, a=1, hand=0., grey=False, wob=0.):
        """an hour: a rounded tile holding liquid gold up to `fill`, clock hands on top"""
        c.save(); c.translate(x, y); rr(c, -s / 2, -s / 2, s, s, s * .2); rgb(c, (.13, .30, .32) if not grey else (.27, .30, .34), a); c.fill()
        if fill > .002:
            c.save(); rr(c, -s / 2, -s / 2, s, s, s * .2); c.clip(); top = s / 2 - s * fill; c.move_to(-s / 2, s / 2)
            for i in range(9): c.line_to(-s / 2 + s * i / 8, top + (s * .035 * math.sin(t * 5 + i * .9 + x * .05) * (1 if .01 < fill < .99 else 0)) * (1 + wob))
            c.line_to(s / 2, s / 2); c.close_path(); g = cairo.LinearGradient(0, -s / 2, 0, s / 2); g.add_color_stop_rgba(0, *(min(1, v * 1.12) for v in col), a); g.add_color_stop_rgba(1, *(v * .80 for v in col), a); c.set_source(g); c.fill(); c.restore()
        rgb(c, WHITE, .85 * a); c.set_line_width(max(2, s * .045)); c.set_line_cap(1); c.arc(0, 0, s * .30, 0, 7); c.stroke(); c.move_to(0, 0); c.line_to(0, -s * .2); c.move_to(0, 0)
        c.line_to(s * .15 * math.cos(hand), s * .15 * math.sin(hand)); c.stroke(); c.restore()
    if n == 1:
        q = io((t - A(1, "except")) / 1.6); s = 470 * back(t * 2.4 + .55); f = lerp(1, .72, q); tile(540, 820, s, f, hand=t * 1.5, wob=3 * q * (1 - q) * 4)
        if q > 0:
            for i in range(16):
                a = (t * 1.3 + i / 16) % 1; c.arc(540 + 245 + 12 * math.sin(i * 5), 820 - 100 + a * 520, 9 * (1 - a) + 3, 0, 7); rgb(c, GOLD, (1 - a) * cl(q * 3) * cl((V.e(1) - t) * 2)); c.fill()
        text(c, "$20", 540, 1165 - 325 + 45, 150, font="Anton", stroke=14) if q < .5 else pop(c, "$20?", 540, 885, 150, (q - .5) * 4, font="Anton", stroke=14, col=RED)
    elif n <= 7:
        t10, tc, tl = A(4, "ten"), A(5, "say"), A(6, "divided"); s = 88; g = 100
        lev = io((t - tl) / 1.7); zoom = io((t - V.s(7)) / .8)
        c.save(); c.translate(540, 760); c.scale(1 + 2.6 * zoom, 1 + 2.6 * zoom); c.translate(-540 - 0 * zoom, -760 + 0 * zoom)
        drain = [cl((t - tc - .15 * j) / .7) for j in range(4)]                                          # $80 = four of the $20 tiles
        for i in range(50):
            r, k = divmod(i, 10); x, y = 540 + (k - 4.5) * g, 560 + r * g + (0 if r < 4 else 14)
            if i < 40: born = V.s(2) + .1 + i * .035; f0 = 1 - (drain[39 - i] if i >= 36 else 0)
            else: born = V.s(3) + .4 + (i - 40) * ((t10 - V.s(3)) / 10); f0 = 0
            p = back((t - born) / .35)
            if t < born: continue
            fx = lerp(f0, .72, lev); a = 1 if zoom == 0 or i == 24 else max(0, 1 - zoom * 1.6)
            if zoom and i == 24: x, y = lerp(x, 540, zoom), lerp(y, 760, zoom)
            if a > 0: tile(x, y + (1 - p) * (-120 if i < 40 else 160), s * max(.05, p) * (1 + .10 * lev * (1 - lev) * 4), fx, grey=i >= 40, hand=t * 2 + i, a=a, wob=lev * (1 - lev) * 14)
        c.restore()
        cnt = 800 if n > 2 else round(cl((t - V.s(2) - .1) / 1.4) * 40) * 20
        if n == 2: text(c, f"${cnt}", 540, 440, 170, font="Anton", col=GOLD, stroke=14); text(c, "40 PAID HOURS", 540, 1080, 44, stroke=8)
        if n in (3, 4):
            for j, (lab, w) in enumerate((("COMMUTING", "commuting"), ("GETTING READY", "getting"), ("ANSWERING MESSAGES", "answering"))):
                on = t >= A(3, w) if n == 3 else True; nxt = [A(3, "getting"), A(3, "answering"), V.s(4)][j]
                if n == 3 and on and t < nxt: pop(c, lab, 540, 440, 84, (t - A(3, w)) * 4, font="Anton", stroke=12)
            if n == 3 and t < A(3, "commuting"): text(c, "UNPAID HOURS", 540, 440, 100, font="Anton", stroke=12)
            if n == 4: pop(c, "+10 HOURS", 540, 440, 150, (t - V.s(4)) * 3, font="Anton", stroke=14)
        if n == 5:
            for lab, w, nx in (("FUEL", "fuel", "lunches"), ("LUNCHES", "lunches", "work"), ("WORK CLOTHES", "clothes", "say")):
                if A(5, w) <= t and (t < (A(5, nx, 1) if nx == "work" else A(5, nx))): pop(c, "- " + lab, 540, 440, 110, (t - A(5, w)) * 4, font="Anton", col=RED, stroke=12)
            if t >= tc: pop(c, f"${800 - round(20 * sum(drain))}", 540, 440, 170, (t - tc) * 4, font="Anton", col=RED if t < tc + 1.2 else GOLD, stroke=14)
        if n == 6: pop(c, "$720" if t < tl else "$720 ÷ 50 HOURS", 540, 440, 170 if t < tl else 112, (t - (V.s(6) if t < tl else tl)) * 4, font="Anton", col=GOLD, stroke=14)
        if n == 7: pop(c, "$14.40", 540, 420, 220, (t - A(7, "fourteen")) * 3, font="Anton", col=GOLD, stroke=16); text(c, "PER REAL HOUR", 540, 1040, 50, a=cl((t - A(7, "fourteen")) * 3), stroke=8)
    elif n in (8, 9):
        ts = A(8, "ten"); shoe = back((t - A(8, "hundred")) / .5) if t > A(8, "hundred") else 0; tilt = 0
        if n == 9: v = A(9, "others"); tilt = .13 * math.sin(io((t - V.s(9)) / 1.2) * math.pi / 2) * (1 if t < v else 1 - 2 * io((t - v) / .8))
        cy = 640
        c.save(); c.translate(540, 860); c.rotate(tilt); rgb(c, WHITE); c.set_line_width(14); c.set_line_cap(1); c.move_to(-400, 0); c.line_to(400, 0); c.stroke()
        if shoe > 0:                                                         # one shoe, drawn in lines
            c.save(); c.translate(-245, -16); z = 1.12 * shoe; c.scale(z, z); rgb(c, RED if n == 8 or tilt < 0 else GREEN); c.move_to(-140, -26); c.line_to(-134, -140); c.curve_to(-100, -112, -62, -112, -34, -144); c.curve_to(10, -92, 60, -76, 118, -62); c.curve_to(146, -52, 150, -38, 146, -26); c.close_path(); c.fill()
            rgb(c, WHITE); rr(c, -148, -28, 302, 28, 14); c.fill(); c.set_line_width(7)
            for j in range(3): c.move_to(-14 + j * 27, -108 + j * 13); c.line_to(6 + j * 27, -132 + j * 14)
            c.stroke(); c.restore()
        for i in range(10):
            b0 = ts - .9 + i * .13 if n == 8 else 0
            if t < b0: continue
            p = back((t - b0) / .3) if n == 8 else 1; r, k = divmod(i, 5); tile(70 + k * 78, -52 - r * 80 - (1 - p) * 300, 70, 1, hand=t * 2 + i)
        c.restore(); rgb(c, WHITE); c.move_to(540, 872); c.line_to(480, 1010); c.line_to(600, 1010); c.close_path(); c.fill()
        if n == 8:
            if t > A(8, "hundred"): pop(c, "$144" if t < ts else "= 10 HOURS", 540, 420, 170, (t - (A(8, "hundred") if t < ts else ts)) * 4, font="Anton", col=GOLD, stroke=14)
            else: pop(c, "PRICE IT IN HOURS", 540, 420, 104, (t - V.s(8)) * 3, font="Anton", stroke=12)
        else: pop(c, "WORTH EVERY HOUR" if t < v else "NOT EVEN CLOSE", 540, 420, 110, (t - (V.s(9) if t < v else v)) * 4, font="Anton", col=GREEN if t < v else RED, stroke=12)
    elif n == 10:
        p = back((t - V.s(10)) / .5); op = io((t - A(10, "numbers")) / .9); c.save(); c.translate(540, 760 + 10 * math.sin(t * 2)); c.scale(p, p); c.rotate(-.05)
        rgb(c, (.02, .05, .06)); rr(c, -205, -285, 440, 600, 16); c.fill(); rgb(c, (.96, .93, .86)); rr(c, -205, -290, 425, 590, 12); c.fill(); rgb(c, (.72, .20, .18)); rr(c, -225, -300, 430, 600, 14); c.fill(); rgb(c, (.55, .13, .12)); c.rectangle(-225, -300, 44, 600); c.fill()
        for j, s in enumerate(("YOUR", "MONEY", "OR YOUR", "LIFE")): text(c, s, 12, -150 + j * 98, 88, font="Anton")
        text(c, "Vicki Robin, Joe Dominguez", 12, 260, 24, font="Montserrat"); c.restore()
        pop(c, "THE IDEA", 540, 390, 104, (t - V.s(10)) * 3, font="Anton", col=GOLD, stroke=12) if op == 0 else pop(c, "EXAMPLE NUMBERS", 540, 390, 104, op * 3, font="Anton", stroke=12)
    else:
        z = 1; c.save(); c.translate(540, 760); c.rotate(-.025 + .01 * math.sin(t * 1.4)); rgb(c, (0, 0, 0), .35); c.rectangle(-385, -325, 790, 680); c.fill(); rgb(c, (1, .93, .60)); c.rectangle(-395, -340, 790, 680); c.fill()
        if n == 11:
            for j, (s, w, col) in enumerate((("WEEKLY PAY", "weekly", INK), ("- WHAT WORK COSTS", "subtract", (.80, .16, .12)), ("÷ EVERY HOUR", "divide", INK), ("= YOUR REAL HOUR", "takes", (.05, .45, .30)))):
                if t >= A(11, w): pop(c, s, 0, -195 + j * 145, 84, (t - A(11, w)) * 4, font="Anton", col=col)
        else:
            text(c, "MY REAL HOUR", 0, -200, 84, font="Anton", col=INK); pop(c, "$", -170, 70, 230, (t - V.s(12)) * 3, font="Anton", col=INK); rgb(c, INK); c.set_line_width(12); q = out((t - V.s(12) - .3) / .7); c.move_to(-90, 75); c.line_to(-90 + 330 * q, 75); c.stroke()
            if t > A(12, "what"): pop(c, "?", 80, 55, 210, (t - A(12, "what")) * 3, font="Anton", col=(.80, .16, .12))
            text(c, "write it where you will see it", 0, 215, 36, font="Montserrat", col=INK)
        c.restore()
    if 2 <= n <= 10: text(c, "Made-up example worker. Education, not financial advice.", 540, 1420, 26, font="Montserrat", a=.75, stroke=5)


try: from drawn2 import FILMS2
except ImportError: FILMS2 = {}
try: from drawn3 import FILMS3
except ImportError: FILMS3 = {}
FILMS = {2: film02, 9: film09, **FILMS2, **FILMS3}
INTRO_CLEAR = 3.2


def frame(slot, t, V):
    s = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H); c = cairo.Context(s); FILMS[slot](c, t, V); s.flush(); return s


def job(slot): return next(x for x in json.loads((R / "production/d22-plan.json").read_text())["videos"] if x["slot"] == slot)["job"]


def render(a):
    slot, n = a; V = Voice(slot); j = job(slot); o = R / "production/output" / j[:10] / j / "clips" / f"beat{n:02d}.mp4"; o.parent.mkdir(parents=True, exist_ok=True)
    f0 = round(V.s(n) * FPS); N = round((V.e(n) if n < len(V.beats) else V.dur) * FPS) - f0 + 8
    p = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr0", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "12",
                          "-pix_fmt", "yuv420p", str(o)], stdin=subprocess.PIPE)
    last = (V.e(n) if n < len(V.beats) else V.dur) - .002
    for i in range(N):
        s = frame(slot, min(max(V.s(n), (f0 + i) / FPS), last), V); p.stdin.write(bytes(s.get_data()))
        if i == N // 2: still = R / "production/cache/flow" / j[:10] / j / f"beat{n:02d}.png"; still.parent.mkdir(parents=True, exist_ok=True); s.write_to_png(str(still))
    p.stdin.close()
    if p.wait(timeout=120): raise RuntimeError(o)
    return n


def sheet(slot, times=None):
    V = Voice(slot); ts = times or [V.s(n) + (V.e(n) - V.s(n)) * q for q in (.45, .93) for n in range(1, 13)]; k = .2; cw, ch = int(W * k), int(H * k); cols = 12
    S = cairo.ImageSurface(cairo.FORMAT_RGB24, cw * cols, ch * math.ceil(len(ts) / cols)); c = cairo.Context(S)
    for i, t in enumerate(ts):
        f = frame(slot, t, V); c.save(); c.translate(i % cols * cw, i // cols * ch); c.scale(k, k); c.set_source_surface(f); c.get_source().set_filter(cairo.FILTER_GOOD); c.rectangle(0, 0, W, H); c.fill(); c.restore()
    S.write_to_png(str(R / f".tmp/draw{slot:02d}.png"))


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).parent)); slot = int(sys.argv[1])
    if "--sheet" in sys.argv: sheet(slot)
    else:
        with ProcessPoolExecutor(3) as ex: print(slot, list(ex.map(render, [(slot, n) for n in ([int(x) for x in sys.argv[2:]] or range(1, 13))])))
