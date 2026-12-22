"""07 Sam (hand-drawn stick film: 40 coins of $10 leave the pile as his load grows) and 04 (licensed photos cropped only, plus drawn cards)."""
import math, random
import cairo
from drawn import *

PAPER = (.965, .95, .91)


# ================================================================ 07
class Pen:
    """a black line that boils a little, redrawn 8 times a second"""
    def __init__(self, c, t): self.c, self.seed, self.k = c, int(t * 8), 0
    def line(self, pts, w=9, col=INK, close=False, fill=None):
        c = self.c; self.k += 1; r = random.Random(self.seed * 991 + self.k); q = []
        for i in range(len(pts) - 1 + close):
            a, b = pts[i], pts[(i + 1) % len(pts)]; m = max(1, int(math.dist(a, b) / 45))
            q += [(lerp(a[0], b[0], j / m) + r.uniform(-1.8, 1.8), lerp(a[1], b[1], j / m) + r.uniform(-1.8, 1.8)) for j in range(m)]
        q.append(q[0] if close else pts[-1]); c.move_to(*q[0])
        for p in q[1:]: c.line_to(*p)
        c.set_line_cap(1); c.set_line_join(1); c.set_line_width(w)
        if fill: rgb(c, fill); c.fill_preserve()
        rgb(c, col); c.stroke()
    def circ(self, x, y, r, w=9, col=INK, fill=None, ry=None, a0=0, a1=6.2832):
        n = max(8, int(r / 4)); self.line([(x + r * math.cos(a0 + (a1 - a0) * i / n), y + (ry or r) * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + (a1 - a0 < 6.2))], w, col, a1 - a0 > 6.2, fill)


def coin(P, x, y, r=27): P.circ(x, y, r, 5, fill=GOLD, ry=r * .42)


def pile(P, n, x, y, drop=None):
    """n coins in four columns of ten"""
    for i in range(n): coin(P, x + (i % 4) * 62, y - (i // 4) * 21)


def sam(P, x, y, s=1., mood="flat", arms="down", walk=0., lean=0., blink=False, look=0):
    """feet at (x, y); returns hand positions"""
    c = P.c; L = lambda px, py: (x + s * (px * math.cos(lean) - py * math.sin(lean)), y + s * (py * math.cos(lean) + px * math.sin(lean)))
    hip, neck, head = L(0, -125), L(0, -270), L(0, -340); st = 34 * math.sin(walk)
    P.line([hip, L(-24 - st, 0)], 10 * s); P.line([hip, L(24 + st, 0)], 10 * s); P.line([hip, neck], 10 * s)
    A = {"down": ((-62, -165), (62, -165)), "up": ((-90, -390), (90, -390)), "hold": ((-78, -262), (78, -262)), "shrug": ((-98, -285), (98, -285)), "phone": ((-60, -170), (74, -300)), "point": ((-60, -170), (122, -262)), "back": ((-105, -300), (105, -300)), "lift": ((-96, -455), (96, -455))}[arms]
    E = {"down": ((-44, -215), (44, -215)), "up": ((-72, -300), (72, -300)), "hold": ((-62, -200), (62, -200)), "shrug": ((-60, -205), (60, -205)), "phone": ((-44, -215), (60, -215)), "point": ((-44, -215), (62, -240)), "back": ((-60, -330), (60, -330)), "lift": ((-88, -335), (88, -335))}[arms]
    sh = L(0, -245)
    for e, h in zip(E, A): P.line([sh, L(*e), L(*h)], 10 * s)
    P.circ(*head, 66 * s, 10 * s, fill=(1, 1, 1)); P.line([L(-4, -405), L(10, -440), L(24, -428)], 9 * s)             # one tuft
    ex = 10 * look
    for sx in (-22, 22):
        q = L(sx + ex, -350)
        if blink: P.line([(q[0] - 9 * s, q[1]), (q[0] + 9 * s, q[1])], 7 * s)
        else: rgb(c, INK); c.arc(*q, 7.5 * s, 0, 7); c.fill()
    m = {"flat": [(-18, -314), (18, -314)], "smile": [(-26, -322), (-12, -308), (12, -308), (26, -322)], "sad": [(-22, -306), (-8, -318), (8, -318), (22, -306)], "worry": [(-22, -312), (-10, -318), (2, -310), (12, -318), (22, -311)]}
    if mood == "oh": P.circ(*L(ex, -312), 12 * s, 7 * s)
    elif mood == "grin": P.line([L(-30, -326), L(30, -326), L(14, -302), L(-14, -302)], 7 * s, close=True, fill=(1, 1, 1))
    else: P.line([L(a + ex, b) for a, b in m[mood]], 8 * s)
    return L(*A[0]), L(*A[1])


def item(P, k, x, y, s=1.):
    """the load: phone, takeaway bag and screen, car, lunch tray; (x, y) is the bottom centre, returns the height"""
    q = lambda a, b: (x + a * s, y + b * s)
    if k == "phone": P.line([q(-46, 0), q(-46, -128), q(46, -128), q(46, 0)], 8, close=True, fill=(1, 1, 1)); P.line([q(-34, -22), q(-34, -112), q(34, -112), q(34, -22)], 5, close=True); return 128 * s
    if k == "tv": P.line([q(-92, 0), q(-92, -106), q(92, -106), q(92, 0)], 8, close=True, fill=(1, 1, 1)); P.line([q(-20, -80), q(-20, -28), q(28, -54)], 7, close=True, fill=INK); return 106 * s
    if k == "bag": P.line([q(-62, 0), q(-54, -104), q(54, -104), q(62, 0)], 8, close=True, fill=(1, 1, 1)); P.circ(*q(0, -104), 26 * s, 7, a0=math.pi, a1=2 * math.pi); P.circ(*q(0, -48), 18 * s, 6); return 104 * s
    if k == "car":
        P.line([q(-150, -26), q(-150, -70), q(-92, -78), q(-58, -126), q(52, -126), q(92, -76), q(150, -66), q(150, -26)], 8, close=True, fill=(1, 1, 1)); P.line([q(-52, -82), q(-36, -112), q(38, -112), q(62, -82)], 6, close=True)
        for w in (-86, 88): P.circ(*q(w, -24), 26 * s, 8, fill=(1, 1, 1)); P.circ(*q(w, -24), 7 * s, 6)
        return 128 * s
    if k == "lunch":
        P.line([q(-96, 0), q(96, 0)], 9); P.circ(*q(0, -4), 78 * s, 8, fill=(1, 1, 1), ry=66 * s, a0=math.pi, a1=2 * math.pi); P.circ(*q(0, -78), 9 * s, 6)
        for d in (-24, 0, 24): P.line([q(d, -100), q(d + 9, -116), q(d - 5, -132)], 5)
        return 90 * s


LOAD = [("phone", 3, "nicer"), ("tv", 4, "two"), ("bag", 4, "delivery"), ("car", 5, "newer"), ("lunch", 6, "nicer")]
DROPS = {3: (12, "hundred"), 4: (9, "ninety"), 5: (11, "hundred"), 6: (8, "eighty")}


def jar(P, x, y, w, h, frac):
    c = P.c
    if frac > 0:
        n = int(frac * 84); rnd = random.Random(3)
        for i in range(n): r, k = divmod(i, 6); coin(P, x - w * .36 + k * w * .144 + rnd.uniform(-5, 5), y - 20 - r * h * .062, w * .10)
    P.line([(x - w / 2, y - h), (x - w / 2 - 14, y - h * .9), (x - w / 2 - 14, y - 26), (x - w / 2 + 10, y), (x + w / 2 - 10, y), (x + w / 2 + 14, y - 26), (x + w / 2 + 14, y - h * .9), (x + w / 2, y - h)], 10)
    P.circ(x, y - h, w / 2, 9, ry=16)


def film07(c, t, V):
    n = V.n(t); A = V.at; rgb(c, PAPER); c.paint(); P = Pen(c, t); lt = t - V.s(n); G = 1085; bl = (t % 3.1) < .12
    r = random.Random(1); c.set_line_width(2)
    for i in range(26): x, y = r.random() * W, r.random() * H; rgb(c, INK, .05); c.move_to(x, y); c.line_to(x + 40, y + r.uniform(-6, 6)); c.stroke()
    P.line([(60, G), (1020, G)], 9); hop = lambda f=6: -abs(math.sin(t * f)) * 26
    def num(s, p, col=INK, y=450, size=170): pop(c, s, 540, y, size, p, font="Anton", col=col, stroke=0)
    if n <= 2:
        t4 = A(1, "four"); k = int(cl((t - t4) / .9) * 40) if n == 1 else 40; h = 0
        if n == 1:
            for i in range(k, min(40, k + 5)): coin(P, 640 + (i % 4) * 62, G - 190 - 80 * (i - k) - 200)
            pile(P, k, 640, G - 16); sam(P, 330, G, 1.25, "oh" if .02 < k / 40 < 1 else ("grin" if k == 40 else "smile"), "up" if k > 0 else "down", blink=bl, look=.8 if k else 0)
        else:
            pile(P, 40, 720, G - 16); sam(P, 300 + 30 * math.sin(t * 3), G + hop(), 1.2, "grin", "up", walk=t * 9)
            if t > A(2, "tells"):
                for i, x in enumerate((90, 600)): sam(P, x, G - 2, .62, "flat", "down", blink=(t + i) % 2 < .15, look=1 if i == 0 else -1)
            num("$4,800 A YEAR", (t - A(2, "four")) * 3, size=130)
    elif n <= 7:
        coins = 40
        for b, (d, w) in DROPS.items():
            if n > b or (n == b and t >= A(b, w)):
                q = 1 if n > b else cl((t - A(b, w)) / .8); gone = int(d * q)
                if q < 1:                                                    # the coins fly off to the right
                    for j in range(gone, min(d, gone + 4)): e = (j - gone) / 4; coin(P, 800 + e * 330, G - 180 - 260 * math.sin(e * 2.6))
                coins -= gone
        have = [x for x in LOAD if n > x[1] or (n == x[1] and t >= A(x[1], x[2]) - .1)]; sway = math.sin(t * 2.2) * .012 * len(have); sag = 1.12 - .035 * len(have); sx = 330
        if n == 7: sway *= 1.5
        L, R_ = sam(P, sx, G, sag, ["smile", "smile", "flat", "flat", "worry", "sad"][len(have)], "lift", blink=bl, lean=sway, look=.6 if n < 7 else (1 if t > A(7, "gone") else 0))
        P.line([(L[0] - 40, L[1]), (R_[0] + 40, R_[1])], 11); y = (L[1] + R_[1]) / 2 - 6; top = y
        # the load is carried on the tray in front of him and grows past his head
        for i, (k, b, w) in enumerate(have):
            drop = (1 - back((t - A(b, w) + .1) / .45)) * 300 if n == b else 0; hh = {"phone": 128, "tv": 106, "bag": 104, "car": 128, "lunch": 90}[k] * .8
            item(P, k, sx + sway * (y - top) * 3 + math.sin(t * 2.2 + i) * 2 * i, top - drop, .8); top -= hh + 5
        pile(P, coins, 700, G - 16)
        if n == 7 and t > A(7, "gone"):
            for i in range(3): a = i * 2.1 + .4; P.line([(790 + 60 * math.cos(a), G - 60 + 34 * math.sin(a)), (790 + 95 * math.cos(a), G - 60 + 54 * math.sin(a))], 7)
        if n in DROPS: d, w = DROPS[n]; pop(c, f"-${d * 10}", 790, G - 330, 140, (t - A(n, w)) * 4, font="Anton", col=(.80, .16, .12))
        if n == 7: pop(c, "$400" if t < A(7, "gone") else "$0 LEFT", 790, G - 330, 140, (t - (A(7, "four") if t < A(7, "gone") else A(7, "gone"))) * 4, font="Anton", col=INK if t < A(7, "gone") else (.80, .16, .12))
    elif n == 8:                                                             # the creep: pay is a ladder, cost climbs one small yes at a time
        up = (t - V.s(8)) / (V.e(8) - V.s(8)); st = 6; k = min(st, 1 + int(up * 6.6))
        P.line([(110, 640), (970, 640)], 10); text(c, "PAY", 890, 615, 60, font="Anton", col=INK)
        for i in range(k): x = 150 + i * 125; hh = (i + 1) * (G - 660) / 6; p = back((up * 6.6 - i + (1 if i == 0 else 0)) * 2.5) if i == k - 1 else 1; P.line([(x, G), (x, G - hh * p), (x + 112, G - hh * p), (x + 112, G)], 9, fill=(1, 1, 1))
        x = 150 + (k - 1) * 125 + 56; sam(P, x, G - k * (G - 660) / 6 - abs(math.sin(up * 6.6 * math.pi)) * 26, .55, "smile" if k < 6 else "oh", "down" if k < 6 else "shrug", walk=t * 8, blink=bl)
        num("LIFESTYLE CREEP", (t - A(8, "lifestyle")) * 3, size=120, y=400)
    elif n == 9:                                                             # half the pile slides into the jar before he sees it
        h = A(9, "half"); q = cl((t - h) / 1.6); g = int(20 * q); jar(P, 815, G, 250, 330, g / 84); pile(P, 40 - g, 90, G - 16)
        if 0 < q < 1:
            for j in range(4): e = (q * 5 + j / 4) % 1; coin(P, 300 + e * 515, G - 330 - 260 * math.sin(e * math.pi))
        sam(P, 520, G, 1.08, "flat" if t < h else "smile", "back" if q > 0 else "shrug", blink=t > h and t < A(9, "see") + .5, look=1)
        if t > h: num("HALF FIRST", (t - h) * 3, size=150)
    elif n == 10:
        q = io((t - V.s(10) - .3) / (V.e(10) - V.s(10) - 2.2)); jar(P, 660, G, 480, 560, q); sam(P, 230, G + (hop(5) if q > .97 else 0), 1.0, "oh" if .4 < q < .97 else ("grin" if q >= .97 else "smile"), "point" if q < .97 else "up", blink=bl, look=1)
        num(f"${int(round(q * 60)) * 200:,}", lt * 3, size=170, y=420)
    elif n == 11:
        a = t * 5; sam(P, 420 + 60 * math.sin(t * 2.4), G + hop(7), 1.2, "grin", "up", walk=t * 11, lean=.10 * math.sin(t * 4.8), blink=bl)
        pile(P, 20, 780, G - 16); P.circ(860, 640, 62, 9, fill=(1, 1, 1))
        for i in range(10): b = i * .628 + t * .4; P.line([(860 + 82 * math.cos(b), 640 + 82 * math.sin(b)), (860 + 108 * math.cos(b), 640 + 108 * math.sin(b))], 8)
        num("GUILT FREE", (t - A(11, "guilt") + .2) * 3, size=150)
    else:
        w = A(12, "what"); sam(P, 540, G, 1.55, "smile", "shrug" if t < A(12, "follow") else "point", blink=bl, look=0); pile(P, 12, 90, G - 16)
        num("YOUR LAST RAISE?", (t - w) * 3, size=125, y=380)
        P.circ(810, 560, 40, 13, a0=math.pi, a1=2 * math.pi + 1.1); P.line([(812, 604), (810, 640)], 13); rgb(c, INK); c.arc(810, 672, 9, 0, 7); c.fill()


# ================================================================ 04: crops of the two licensed photos, never altered; the rest is drawn
_ph = {}
def photo(c, name, x, y, w, t=0):
    """crop: left x, top y, width w in a 0..1000-high copy; only crop, scale and an even grade"""
    if name not in _ph:
        import subprocess
        f = R / f".tmp/d22-{name}.png"
        if not f.is_file(): subprocess.run(["magick", str(R / f"production/cache/photos/d22-04/{name}.jpg"), "-auto-orient", "-resize", "x3600", str(f)], check=True, timeout=60)
        _ph[name] = cairo.ImageSurface.create_from_png(str(f))
    s = _ph[name]; k = 3.6; z = W / (w * k); c.save(); c.scale(z, z); c.set_source_surface(s, -x * k, -y * k); c.get_source().set_filter(cairo.FILTER_BEST); c.paint(); c.restore()
    g = cairo.LinearGradient(0, 1000, 0, 1500); g.add_color_stop_rgba(0, 0, 0, 0, 0); g.add_color_stop_rgba(1, 0, 0, 0, .55); c.set_source(g); c.paint()
    text(c, "Photo: Taryn Segal, Free Art License 1.3", 540, 1440, 25, font="Montserrat", a=.9, stroke=5)


def face(P, x, y, s, col, smile=0.):                                         # an anonymous person icon: no likeness of anyone
    c = P; rgb(c, col); c.arc(x, y - 150 * s, 46 * s, 0, 7); c.fill(); rr(c, x - 68 * s, y - 92 * s, 136 * s, 200 * s, 60 * s); c.fill()


def film04(c, t, V):
    n = V.n(t); A = V.at; lt = t - V.s(n); p = lt / (V.e(n) - V.s(n)); q = io(p)
    ph = {1: ("a", (100, 60, 420), (150, 95, 330)), 2: ("b", (327, 40, 336), (352, 62, 290)), 4: ("a", (190, 70, 250), (160, 90, 310)), 6: ("b", (345, 60, 300), (330, 42, 333)), 9: ("a", (130, 80, 360), (185, 85, 255)), 10: ("b", (360, 66, 270), (340, 48, 318))}
    if n in ph:
        nm, a, b = ph[n]; photo(c, nm, *[lerp(i, j, q) for i, j in zip(a, b)])
        if n == 2: pop(c, "LOOKSMAXXING", 540, 1020, 124, (t - A(2, "looksmaxxing")) * 3, font="Anton", col=GOLD, stroke=12)
        if n == 6: pop(c, "ABOVE AVERAGE: ABOUT +5%", 540, 1030, 84, (t - A(6, "five")) * 3, font="Anton", col=GREEN, stroke=12)
        if n == 9: pop(c, "CONFIDENCE TALKS", 540, 1030, 112, (t - A(9, "confidence")) * 3, font="Anton", col=GOLD, stroke=12)
        if n == 10: pop(c, "TRAINABLE", 540, 1030, 140, (t - A(10, "train")) * 3, font="Anton", col=GREEN, stroke=12)
        if n == 4:
            pop(c, "A SCORE?", 540, 1030, 140, (t - A(4, "score")) * 3, font="Anton", col=GOLD, stroke=12)
        return
    grad(c, (.09, .09, .13), (.04, .04, .06)); glow(c, 540, 700, 820, (.30, .32, .55), .28)
    if n == 3:
        text(c, "CONTEXT", 540, 420, 60, col=GOLD, stroke=0); rgb(c, WHITE, .25); c.rectangle(140, 455, 800 * out(lt * 1.5), 5); c.fill()
        pop(c, "HE FACES", 540, 600, 120, (t - A(3, "faces")) * 3, font="Anton"); pop(c, "CRIMINAL CHARGES", 540, 735, 120, (t - A(3, "charges")) * 3, font="Anton")
        z = A(3, "pleaded"); pop(c, "HE HAS PLEADED", 540, 905, 112, (t - z) * 3, font="Anton", col=GOLD); pop(c, "NOT GUILTY", 540, 1050, 140, (t - A(3, "not")) * 3, font="Anton", col=GOLD)
        text(c, "Allegations, not findings. Source: AP, December 2026.", 540, 1420, 27, font="Montserrat", a=.9)
    if n == 5:                                                               # pay against the average line
        y, hh = 690, 400; f = out((t - A(5, "five")) / 1.0); lo, hi = hh * .10 * f, hh * .05 * f                          # true scale: the red band is 5 to 10 percent of the bar
        for x, d, col in ((330, 0, (.55, .60, .78)), (750, lo, (.80, .50, .30))):
            h = (hh - d) * out(lt * 1.4); c.rectangle(x - 115, y + hh - h, 230, h); rgb(c, col); c.fill(); face(c, x, y + hh - h - 70, .62, col)
            if d: rgb(c, RED, .95); c.rectangle(x - 115, y + hi, 230, lo - hi); c.fill(); rgb(c, RED, .4); c.rectangle(x - 115, y, 230, hi); c.fill()
        rgb(c, WHITE, .9); c.set_line_width(5); c.set_dash([18, 12]); c.move_to(120, y); c.line_to(960, y); c.stroke(); c.set_dash([])
        text(c, "AVERAGE", 330, y + 210, 42, stroke=6); text(c, "RATED", 750, y + 190, 42, stroke=6); text(c, "BELOW", 750, y + 240, 42, stroke=6)
        if t > A(5, "five"): pop(c, "5 TO 10% LESS", 540, 420, 130, (t - A(5, "five")) * 3, font="Anton", col=RED, stroke=12)
        else: text(c, "PAY", 540, 420, 130, font="Anton", stroke=12)
        text(c, "Hamermesh and Biddle, 1994. Bars drawn to scale.", 540, 1420, 27, font="Montserrat", a=.9)
    if n in (7, 8):                                                          # the same two people: a gap when they bargain, no gap on the typed task
        k = out((t - A(7, "better")) / .9) if n == 7 else 1 - io((t - A(8, "typing")) / .9); top = "WHEN BARGAINING" if n == 7 else "ANALYSIS AND TYPING"; pop(c, top, 540, 430, 104, lt * 3, font="Anton", col=GOLD if n == 7 else WHITE, stroke=12)
        for x, col, hi in ((330, GOLD, 1), (750, (.55, .60, .78), 0)):
            m = 6 + round(2 * k) * hi
            for i in range(m):
                a = back((lt - .2 - i * .05) * 4) if n == 7 and i < 6 else 1; rgb(c, (.12, .42, .30)); rr(c, x - 95, 1000 - i * 32 - 28 * a, 190, 28, 6); c.fill_preserve(); rgb(c, (.45, .90, .66)); c.set_line_width(3); c.stroke()
            face(c, x, 1000 - m * 32 - 74, .62, col)
        rgb(c, WHITE); rr(c, 120, 1002, 840, 14, 7); c.fill()
        pop(c, "OFFERS GO UP" if n == 7 else "THE GAP IS GONE", 540, 535, 84, (t - (A(7, "better") if n == 7 else A(8, "disappeared"))) * 4, font="Anton", col=GREEN, stroke=12)
        text(c, "Lab experiments. Mobius and Rosenblat, 2006;" if n == 7 else "Deryugina and Shurchkov. Icons show the pattern, not amounts.", 540, 1410, 27, font="Montserrat", a=.9)
        if n == 7: text(c, "Deryugina and Shurchkov. Icons show the pattern, not amounts.", 540, 1448, 27, font="Montserrat", a=.9)
    if n == 11:
        for j, (s, w) in enumerate((("YOUR NUMBER", "number"), ("RESULT 1", "three"), ("RESULT 2", "three"), ("RESULT 3", "three"))):
            b = A(11, w) + (j - 1) * .22 * (j > 0); a = back((t - b) / .4) if t > b else 0
            if a <= 0: continue
            c.save(); c.translate(540, 460 + j * 150 + (1 - a) * 200); c.rotate((-.03, .02, -.015, .025)[j]); rgb(c, (1, .93, .60) if j else GOLD); rr(c, -330, -62, 660, 124, 12); c.fill(); text(c, s, 0, 33, 88, font="Anton", col=INK); c.restore()
        z = A(11, "five")
        for i in range(5):
            if t > z - .5 + i * .16:
                rgb(c, GREEN); c.set_line_width(16); c.set_line_cap(1); x = 440 + i * 50
                if i < 4: c.move_to(x, 1010); c.line_to(x, 1095)
                else: c.move_to(420, 1090); c.line_to(615, 1012)
                c.stroke()
    if n == 12:                                                              # the door opens on looks; the proof holds it open
        o = io((t - A(12, "open")) / .9); g0 = A(12, "keeps"); rgb(c, (1, .90, .62)); c.rectangle(330, 430, 420, 640); c.fill(); glow(c, 540, 740, 560 * o + 1, (1, .85, .45), .5 * o)
        if t > A(12, "proof"):
            for i in range(3): a = back((t - A(12, "proof") - i * .13) / .35) if t > A(12, "proof") + i * .13 else 0; rgb(c, INK); rr(c, 455 + 6 * i, 1010 - i * 66 - (1 - a) * 160, 230, 56, 8); c.fill() if a > 0 else c.new_path(); (text(c, "PROOF", 570 + 6 * i, 1052 - i * 66 - (1 - a) * 160, 42, font="Anton", col=GOLD) if a > 0 else None)
        w = 420 * (1 - .80 * o); c.move_to(330, 430); c.line_to(330 + w, 430 - 46 * o); c.line_to(330 + w, 1070 + 46 * o); c.line_to(330, 1070); c.close_path(); rgb(c, (.42, .20, .14)); c.fill(); rgb(c, GOLD); c.arc(330 + w * .86, 760, 13, 0, 7); c.fill()
        rgb(c, WHITE); c.set_line_width(12); c.rectangle(330, 430, 420, 640); c.stroke()
        pop(c, "LOOKS OPEN IT" if t < A(12, "proof") else "PROOF KEEPS IT", 540, 350, 112, (t - (V.s(12) if t < A(12, "proof") else A(12, "proof"))) * 4, font="Anton", col=WHITE if t < A(12, "proof") else GOLD, stroke=12)


FILMS2 = {7: film07, 4: film04}
