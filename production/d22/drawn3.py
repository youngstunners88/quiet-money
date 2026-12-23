"""14 (replaces the removed 04): same work, bigger offer. One neon maze world, no people shown, every event on its spoken word."""
import math, random
from drawn import *
INTRO_CLEAR = 3.2                                                           # the hook label sits on top until then

CY, AM, PK = (.30, .92, 1), (1, .74, .22), (1, .38, .62)


def _maze(n=9, seed=5):
    r = random.Random(seed); op = set(); seen = {(0, 0)}; st = [(0, 0)]; par = {}
    while st:
        x, y = st[-1]; nb = [(x + a, y + b) for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)) if 0 <= x + a < n and 0 <= y + b < n and (x + a, y + b) not in seen]
        if not nb: st.pop(); continue
        q = r.choice(nb); op.add(frozenset(((x, y), q))); par[q] = (x, y); seen.add(q); st.append(q)
    p = [(n - 1, n - 1)]
    while p[-1] in par: p.append(par[p[-1]])
    return n, op, p[::-1]


N9, OPEN, PATH = _maze()
WALLS = [((x + 1, y), (x + 1, y + 1)) for x in range(N9 - 1) for y in range(N9) if frozenset(((x, y), (x + 1, y))) not in OPEN] + \
        [((x, y + 1), (x + 1, y + 1)) for x in range(N9) for y in range(N9 - 1) if frozenset(((x, y), (x, y + 1))) not in OPEN]


def neon(c, pts, col, w=6, a=1., close=False):
    c.set_line_cap(1); c.set_line_join(1)
    for k, al in ((5, .07), (3, .13), (1.7, .25), (1, 1)):
        c.move_to(*pts[0]); [c.line_to(*p) for p in pts[1:]]; close and c.close_path()
        rgb(c, col, al * a); c.set_line_width(w * k); c.stroke()
    c.move_to(*pts[0]); [c.line_to(*p) for p in pts[1:]]; close and c.close_path(); rgb(c, WHITE, .75 * a); c.set_line_width(w * .35); c.stroke()


def maze(c, x, y, s, q, col, grow=1., w=5):
    """top left x, y; side s; q = how far the runner is along the solution; grow draws the walls in"""
    k = s / N9; neon(c, [(x, y), (x + s, y), (x + s, y + s), (x, y + s)], (.45, .50, 1), w, .9 * cl(grow * 2), True)
    rgb(c, (.50, .55, 1), .75); c.set_line_width(w * .8); c.set_line_cap(1)
    for i, (a, b) in enumerate(WALLS):
        g = cl(grow * 1.6 - i / len(WALLS) * .6)
        if g > 0: c.move_to(x + a[0] * k, y + a[1] * k); c.line_to(x + lerp(a[0], b[0], g) * k, y + lerp(a[1], b[1], g) * k); c.stroke()
    P = [(x + (a + .5) * k, y + (b + .5) * k) for a, b in PATH]; u = cl(q) * (len(P) - 1); i = int(u)
    pts = P[:i + 1]; b = P[min(i + 1, len(P) - 1)]; h = (lerp(P[i][0], b[0], u - i), lerp(P[i][1], b[1], u - i)); pts.append(h)
    if q > 0: neon(c, pts, col, k * .20)
    glow(c, *h, k * 1.9, col, .8); rgb(c, WHITE); c.arc(*h, k * .23, 0, 7); c.fill()


def coins(c, x, y, m, col=GOLD, w=88, t0=9):
    """a stack standing on y; the coins drop in one after another"""
    for i in range(int(m + .999)):
        a = back(cl(m - i)); yy = y - i * 27 - (1 - a) * 160
        rgb(c, (.52, .32, .05), min(1, a * 2)); c.save(); c.translate(x, yy); c.scale(1, .32); c.arc(0, 24, w, 0, 7); c.restore(); c.fill()
        rgb(c, col, min(1, a * 2)); c.save(); c.translate(x, yy); c.scale(1, .32); c.arc(0, 0, w, 0, 7); c.restore(); c.fill()
        rgb(c, (1, .95, .70), min(1, a * 2) * .8); c.save(); c.translate(x, yy); c.scale(1, .32); c.arc(0, 0, w * .66, 0, 7); c.restore(); c.set_line_width(4); c.stroke()


def tick(c, x, y, p, s=1.):
    p = cl(p)
    if p <= 0: return
    a, b, d = (x - 38 * s, y), (x - 8 * s, y + 32 * s), (x + 46 * s, y - 40 * s)
    neon(c, [a, (lerp(a[0], b[0], min(1, p * 2)), lerp(a[1], b[1], min(1, p * 2)))] + ([(lerp(b[0], d[0], p * 2 - 1), lerp(b[1], d[1], p * 2 - 1))] if p > .5 else []), GREEN, 13 * s)


def orb(c, x, y, r, col, t):                                                 # a worker is only a light: no body, no face
    glow(c, x, y, r * 3.2, col, .55 + .1 * math.sin(t * 4)); rgb(c, col); c.arc(x, y, r, 0, 7); c.fill(); rgb(c, WHITE, .9); c.arc(x - r * .22, y - r * .22, r * .5, 0, 7); c.fill()


def card(c, s, x, y, p, col, rot, w=760, size=88):
    if p <= 0: return
    a = back(p); c.save(); c.translate(x, y + (1 - a) * 260); c.rotate(rot * a); rgb(c, (0, 0, 0), .4); rr(c, -w / 2 + 10, -66 + 14, w, 132, 20); c.fill(); rgb(c, col); rr(c, -w / 2, -66, w, 132, 20); c.fill(); text(c, s, 0, 32, size, font="Anton", col=INK); c.restore()


def door(c, o, t, x=540, y0=440, y1=1080, w=400):
    L = x - w / 2; g = cairo.LinearGradient(0, y0, 0, y1); g.add_color_stop_rgb(0, 1, .95, .75); g.add_color_stop_rgb(1, 1, .68, .28); c.set_source(g); c.rectangle(L, y0, w, y1 - y0); c.fill()
    glow(c, x, (y0 + y1) / 2, 80 + 760 * o, (1, .78, .35), .5 * o)
    for i in range(7):                                                       # rays spill out as it opens
        a = -.9 + i * .3 + .04 * math.sin(t + i); c.move_to(x, y0 + 300); c.line_to(x + 1300 * math.sin(a - .05), y0 + 300 + 1300 * math.cos(a - .05)); c.line_to(x + 1300 * math.sin(a + .05), y0 + 300 + 1300 * math.cos(a + .05)); c.close_path(); rgb(c, (1, .8, .4), .10 * o); c.fill()
    ww = w * (1 - .80 * o); c.move_to(L, y0); c.line_to(L + ww, y0 - 46 * o); c.line_to(L + ww, y1 + 46 * o); c.line_to(L, y1); c.close_path(); rgb(c, (.17, .16, .42)); c.fill(); rgb(c, GOLD); c.arc(L + ww * .86, (y0 + y1) / 2, 13, 0, 7); c.fill()
    neon(c, [(L, y1), (L, y0), (L + w, y0), (L + w, y1)], CY, 9)


STARS = [(random.Random(i).random() * W, random.Random(i + 900).random() * H, random.Random(i + 77).random()) for i in range(90)]


def film14(c, t, V):
    n = V.n(t); A = V.at; lt = t - V.s(n); grad(c, (.05, .04, .16), (.01, .02, .07))
    glow(c, 540 + 220 * math.sin(t * .31), 760 + 120 * math.cos(t * .23), 900, (.30, .16, .75), .38); glow(c, 860, 1500, 700, (.05, .45, .60), .22)
    for x, y, z in STARS: rgb(c, WHITE, .10 + .35 * z * (.6 + .4 * math.sin(t * 2 + z * 40))); c.arc(x, (y - t * (6 + 22 * z)) % H, 1 + 2.4 * z, 0, 7); c.fill()
    say = lambda s, at, size=120, col=WHITE, y=430: pop(c, s, 540, y, size, (t - at) * 3, font="Anton", col=col, stroke=14)
    note = lambda s: text(c, s, 540, 1440, 27, font="Montserrat", a=.9)
    if n == 1:
        q = io(t / (A(1, "well") + .25)); b = A(1, "bigger"); o = A(1, "one")
        for x, col in ((80, CY), (580, AM)): maze(c, x, 475, 420, q, col); tick(c, x + 210, 685, (t - A(1, "well") - .2) * 3, 2)
        coins(c, 290, 1088, 3 * cl((t - o) / .7)); coins(c, 790, 1088, 3 * cl((t - o) / .7) + 3 * cl((t - b) / .6))
        if t > INTRO_CLEAR: say("BIGGER OFFER" if t > b else "ONE OFFER", b if t > b else o, 140, GOLD)
    elif n == 2:
        z = 1 + .04 * lt / 7; c.save(); c.translate(540, 780); c.scale(z, z); c.translate(-540, -780)
        maze(c, 220, 460, 640, io((t - A(2, "economists")) / (A(2, "employers") - A(2, "economists") + .5)), CY, grow=lt / 1.0, w=7); c.restore()
        if t > A(2, "employers"):
            a = back((t - A(2, "employers")) / .4); c.save(); c.translate(540, 780); c.scale(max(.01, a), max(.01, a)); c.rotate(-.06); rgb(c, GOLD); rr(c, -250, -110, 500, 220, 28); c.fill(); rgb(c, INK); c.arc(-195, 0, 18, 0, 7); c.fill(); text(c, "PAY: ?", 25, 52, 150, font="Anton", col=INK); c.restore()
        (say("THE MAZE TEST", A(2, "tested")) if t > A(2, "tested") else say("BETTER WORK = BETTER PAY?", A(2, "better"), 96)); t > A(2, "tested") and note("Lab experiment: Mobius and Rosenblat, 2006")
    elif n == 3:
        m = A(3, "more"); nb = A(3, "no")
        for x, col in ((80, CY), (580, AM)): maze(c, x, 475, 420, 1, col); tick(c, x + 210, 685, 1 if t > nb else 0, 2)
        coins(c, 290, 1088, 3); coins(c, 790, 1088, 3 + 3 * cl((t - m) / .7))
        if t > nb: say("NO BETTER AT IT", nb, 130)
        else: say("OFFERED MORE", m, 140, GOLD)
    elif n == 4:
        o = io((t - A(4, "first") + .3) / 1.0); door(c, max(.03, o), t); orb(c, 540, 930 + 10 * math.sin(t * 3), 58 * out(o), AM, t); say("FIRST IMPRESSION", A(4, "first"), 130, GOLD, 350) if t > A(4, "first") else say("PAYING FOR WHAT?", A(4, "paying"), 130, WHITE, 350)
    elif n == 5:
        p = io((t - A(5, "confidence") + .1) / .9); v = .12 + .8 * p + .02 * math.sin(t * 9) * p; X, Y, Rr = 540, 960, 340
        for i in range(41):
            f = i / 40; a = math.pi * (1 + f); on = f <= v; col = (lerp(.3, 1, f), lerp(.92, .55, f), lerp(1, .22, f)); neon(c, [(X + Rr * math.cos(a), Y + Rr * math.sin(a)), (X + (Rr + 62) * math.cos(a), Y + (Rr + 62) * math.sin(a))], col if on else (.3, .3, .5), 9 if on else 5, 1 if on else .4)
        a = math.pi * (1 + v); neon(c, [(X, Y), (X + 290 * math.cos(a), Y + 290 * math.sin(a))], WHITE, 13); orb(c, X, Y, 44, AM, t)
        say("CONFIDENCE", A(5, "confidence"), 170, GOLD); [text(c, s, x, 1060, 46, col=(.75, .78, 1)) for s, x in (("LOW", 170), ("HIGH", 915))]
        if t < A(5, "confidence"): say("+ PAY", A(5, "raised"), 150, GREEN)
    elif n == 6:
        k = A(6, "talked"); m = A(6, "more"); orb(c, 210, 780, 74, AM, t); neon(c, [(800, 690), (960, 690), (960, 860), (800, 860)], CY, 9, close=True); text(c, "BOSS", 880, 795, 56, font="Anton")
        for i in range(6):
            u = ((t - V.s(6)) * .55 + i / 6) % 1; amp = .35 + .65 * cl((t - k + 1.5) / 1.2); r = 100 + 520 * u; c.new_sub_path(); c.arc(210, 780, r, -.42, .42); rgb(c, AM, (1 - u) * amp); c.set_line_width(10); c.stroke()
        coins(c, 540, 1088, 2 + 4 * cl((t - m) / .9)); say("OFFERED MORE" if t > m else "EXPECTED TO DO WELL", m if t > m else A(6, "expected"), 140 if t > m else 104, GOLD)
    elif n == 7:
        p = io((t - A(7, "explaining")) / (A(7, "clearly") + .4 - A(7, "explaining"))); pts = []
        for i in range(241):
            f = i / 240; w = 6.283 * f; e = math.sin(math.pi * f) * (1 - p); pts.append((130 + 820 * f + e * 210 * math.sin(w * 5 + t * .5), 780 + e * 230 * math.sin(w * 7 + 1 + t * .4)))
        neon(c, pts, PK if p < .5 else GREEN, 9); u = (t * .5) % 1; h = pts[int(u * 240)]; orb(c, *h, 26, AM, t)
        say("HOW THEY SPOKE" if t < A(7, "clearly") else "SPEAK CLEARLY", A(7, "how") if t < A(7, "clearly") else A(7, "clearly"), 140, WHITE if t < A(7, "clearly") else GREEN); coins(c, 540, 1088, 5 * cl((t - A(7, "worth")) / .6))
    elif n == 8:
        say("PRACTISE BOTH", A(8, "practise"), 150, GREEN)
        for j, (s, at) in enumerate((("CONFIDENCE", A(8, "practise")), ("CLEAR SPEECH", A(8, "both")))):
            y = 640 + j * 270; o = io((t - at) / .3); col = tuple(lerp(a, b, o) for a, b in zip((.25, .25, .42), GREEN)); glow(c, 780, y, 260, GREEN, .5 * o); rgb(c, col); rr(c, 640, y - 78, 290, 156, 78); c.fill(); rgb(c, WHITE); c.arc(lerp(718, 852, o), y, 62, 0, 7); c.fill(); text(c, s, 350, y + 28, 84, font="Anton")
    elif n in (9, 10):
        x = 540; card(c, "MY NUMBER", x, 520, (t - A(9, "number")) / .4 if n == 9 else 1, GOLD, -.03, size=100)
        if n == 9:
            if t < A(9, "number") + .1: neon(c, [(160, 454), (920, 454), (920, 586), (160, 586)], GOLD, 5, .5 + .3 * math.sin(t * 5), close=True)
            if t < A(9, "write"): say("NEXT PAY TALK", A(9, "next"), 120, y=390)
            p = cl((t - A(9, "pay", 1)) / 1.2); say("WRITE IT DOWN", A(9, "write"), 120, y=390) if t > A(9, "write") else None; glow(c, 540, 850, 420, GOLD, .25 * p)
            text(c, "$", 260, 960, 300, font="Anton", col=GOLD, a=p); L = [(380 + 440 * f, 930 + 8 * math.sin(f * 18)) for f in [i / 40 * max(.02, p) for i in range(41)]]; neon(c, L, WHITE, 10); rgb(c, AM); (c.arc(*L[-1], 20, 0, 7), c.fill()) if p > 0 else None
        else:
            if t > A(10, "three"): say("3 RESULTS YOU CAN PROVE", A(10, "three"), 92, y=390)
            for j, (s, w, col) in enumerate((("MONEY SAVED", "saved", CY), ("PROBLEMS FIXED", "problems", GREEN), ("CUSTOMERS KEPT", "customers", PK))): card(c, s, x, 690 + j * 160, (t - A(10, w)) / .4, col, (.02, -.02, .015)[j])
    elif n == 11:
        b = A(11, "five"); m = min(5, max(0, int((t - b + .2) / .32) + 1)) if t > b - .2 else 0; say("OUT LOUD x5", A(11, "loud"), 150, GOLD); orb(c, 540, 740, 70, AM, t)
        for i in range(5):
            u = (t * .7 + i / 5) % 1; rgb(c, AM, (1 - u) * .8); c.set_line_width(9); c.new_sub_path(); c.arc(540, 740, 90 + 230 * u, 0, 7); c.stroke()
            x = 220 + i * 160; on = i < m; rgb(c, GREEN if on else (.25, .25, .42)); c.new_sub_path(); c.arc(x, 1070, 54 * (1 + .25 * max(0, 1 - abs(t - b + .2 - i * .32) * 5)), 0, 7); c.fill(); text(c, str(i + 1), x, 1094, 66, font="Anton", col=INK if on else (.6, .6, .8))
    else:
        o = io((t - A(12, "opens") + .1) / .9); g0 = A(12, "proof"); door(c, max(.03, o), t)
        for i in range(3):
            q = cl((t - g0 - i * .16) / .4)
            if q > 0: y = 1040 - i * 92 - (1 - back(q)) * 300; rgb(c, INK); rr(c, 440, y - 42, 280, 84, 12); c.fill(); neon(c, [(446, y - 36), (714, y - 36), (714, y + 36), (446, y + 36)], GREEN, 4, close=True); text(c, "PROOF", 580, y + 24, 62, font="Anton", col=GOLD)
        if t < g0: say("OPENS THE DOOR", A(12, "opens"), 130, WHITE, 350)
        else: say("PROOF KEEPS YOU IN", g0, 118, GOLD, 350)


FILMS3 = {14: film14}
