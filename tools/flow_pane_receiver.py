#!/usr/bin/env python3
"""Pane half of the dual Flow lane: a localhost-only receiver that saves the stills the browser pane sends it.

usage: python3 tools/flow_pane_receiver.py PLAN.json     (prints PORT and TOKEN once; stop it when the batch is done)

The pane page (flow.google.com, already signed in) fetches its own image and POSTs the bytes to
http://127.0.0.1:PORT/save?token=TOKEN&key=s221b05. Only beats named in PLAN.json can be written, to the plan's own
paths; the caller never supplies a path. No cookies or tokens of the page are read. See qm-flow-dual-lane.
"""
import json, secrets, subprocess, sys, tempfile
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
import flow_queue as q

PORT = 8765
ORIGIN = "https://flow.google.com"
LIMIT = 8_000_000


def main():
    plan = sys.argv[1]
    files = {b["key"]: b["file"] for b in q.beats(plan)}
    token = secrets.token_hex(8)

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a): pass

        def reply(self, code, body=""):
            self.send_response(code)
            self.send_header("Access-Control-Allow-Origin", ORIGIN)
            self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "content-type")
            self.send_header("Access-Control-Allow-Private-Network", "true")
            self.send_header("Content-Length", str(len(body.encode())))
            self.end_headers()
            self.wfile.write(body.encode())

        def do_OPTIONS(self): self.reply(204)

        def do_POST(self):
            u = urlparse(self.path); a = parse_qs(u.query)
            key = a.get("key", [""])[0]
            n = int(self.headers.get("Content-Length") or 0)
            if (u.path != "/save" or a.get("token", [""])[0] != token or self.headers.get("Origin") != ORIGIN
                    or key not in files or not 10_000 < n <= LIMIT):
                return self.reply(403, "refused")
            data = self.rfile.read(n)
            if not (data[:3] == b"\xff\xd8\xff" or data[:8] == b"\x89PNG\r\n\x1a\n" or data[8:12] == b"WEBP"):
                return self.reply(415, "not an image")
            out = Path(files[key])
            if out.exists(): return self.reply(409, "already saved")
            out.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile() as t:
                t.write(data); t.flush()
                subprocess.run(["magick", t.name, "-filter", "Lanczos", "-resize", "1080x1920!", "-unsharp", "0x1", str(out)],
                               check=True, timeout=90)
            q.claim_path(files[key]).unlink(missing_ok=True)
            print("SAVED", key, n, flush=True)
            self.reply(200, "saved " + key)

    print(json.dumps({"port": PORT, "token": token}), flush=True)
    HTTPServer(("127.0.0.1", PORT), H).serve_forever()


if __name__ == "__main__":
    main()
