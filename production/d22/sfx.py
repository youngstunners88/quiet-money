"""word-timed sound effects per video -> production/d22/sfxNN.json (kinds: coin ding chomp gulp pop thud gasp)"""
import json
from drawn import Voice, R
H = {2: [(2, "two", "ding"), (3, "nineteen", "coin"), (3, "three", "thud"), (4, "eighty", "thud"), (5, "sixty", "coin"), (5, "sixteen", "thud"), (6, "one", "coin"), (6, "forty", "thud"), (8, "two", "ding"), (8, "three", "ding"), (8, "sixteen", "ding"), (10, "nobody", "gulp"), (12, "which", "thud")],
     9: [(1, "twenty", "coin"), (1, "except", "gulp"), (2, "eight", "coin"), (4, "ten", "thud"), (5, "fuel", "chomp"), (5, "lunches", "chomp"), (5, "clothes", "chomp"), (6, "divided", "gulp"), (7, "fourteen", "ding"), (8, "ten", "ding"), (9, "others", "thud"), (11, "divide", "pop"), (12, "what", "pop")],
     7: [(1, "four", "coin"), (2, "four", "coin"), (3, "hundred", "chomp"), (4, "ninety", "chomp"), (5, "hundred", "chomp"), (6, "eighty", "chomp"), (7, "gone", "thud"), (8, "lifestyle", "pop"), (9, "half", "coin"), (10, "twelve", "ding"), (11, "guilt", "ding"), (12, "what", "pop")],
     4: [(2, "looksmaxxing", "pop"), (4, "score", "pop"), (5, "five", "thud"), (6, "five", "ding"), (7, "better", "coin"), (8, "disappeared", "thud"), (9, "confidence", "ding"), (10, "train", "ding"), (11, "number", "pop"), (12, "open", "thud"), (12, "proof", "ding")],
     1: [(7, "forty", "ding"), (7, "four", "thud")], 5: [(2, "hour", "gulp")], 6: [(1, "costs", "thud"), (3, "sixth", "ding"), (4, "twentieth", "ding")],
     8: [(7, "warranty", "pop"), (7, "part", "pop"), (7, "repairer", "pop"), (9, "thirty", "coin"), (9, "three", "thud")], 10: [(4, None, "gulp")], 3: []}
for s, hs in H.items():
    V = Voice(s); o = []
    for n, w, k in hs:
        try: o.append([round(V.at(n, w) if w else V.s(n), 2), k])
        except KeyError: print("no word", s, n, w, "|", " ".join(x["w"] for x in V.words if V.s(n) <= x["start"] < V.e(n)))
    (R / f"production/d22/sfx{s:02d}.json").write_text(json.dumps(o))
