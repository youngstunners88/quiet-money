"""Fetch the two freely licensed Clavicular photos for d22 video 04 from Wikimedia Commons, unaltered.

Run: PYTHONPATH=. python production/d22_photos.py
Photographer: Taryn Segal (https://www.tarynsegal.com). Licence: Free Art License 1.3 (https://artlibre.org/licence/lal/en/), checked 2026-12-22.
Credit line that MUST go in the video description is CREDIT below. Never add the mugshot that is in the same Commons category.
"""
import sys
import time
from pathlib import Path

import requests

OUT = Path(__file__).resolve().parents[1] / "production/cache/photos/d22-04"
CREDIT = "Photos: Taryn Segal (tarynsegal.com), Free Art License 1.3, artlibre.org/licence/lal/en, via Wikimedia Commons."
BASE = "https://commons.wikimedia.org/wiki/Special:FilePath/"
FILES = {"a.jpg": "Peters,%20Braden%20Eric%20(1%20out%20of%202).jpg", "b.jpg": "Peters,%20Braden%20Eric%20(2%20out%20of%202).jpg"}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, remote in FILES.items():
        r = requests.get(BASE + remote, headers={"User-Agent": "generic-media-fetch/1.0"}, timeout=200)
        if r.status_code != 200 or not r.content.startswith(b"\xff\xd8"):
            sys.exit(f"{name}: HTTP {r.status_code}. Wikimedia limits busy addresses: wait 10 minutes, or save the file from the Commons page in a browser to {OUT / name}")
        (OUT / name).write_bytes(r.content)
        print(OUT / name, len(r.content))
        time.sleep(20)
    print(CREDIT)


if __name__ == "__main__":
    main()
