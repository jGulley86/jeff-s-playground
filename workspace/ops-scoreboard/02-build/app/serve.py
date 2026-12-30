#!/usr/bin/env python3
"""Local viewer for the scoreboard. Standard library only.

Usage:
    python3 serve.py                      real data: this folder's data/
    python3 serve.py --root PATH          another root's data/ (for example a synthetic one built
                                          by: python3 validate.py --materialize S48 --out PATH)
    python3 serve.py --port 8765

Then open http://127.0.0.1:8765/site/

What it serves, and nothing else:
    /site/...   the three site files from this folder's site/
    /data/...   JSON and markdown from <root>/data/

It listens on 127.0.0.1 only, answers GET and HEAD only, lists no directories, and never
writes. The site code always comes from this folder, so a synthetic root can be viewed
without copying any code into it and without touching the real data/.
"""
import argparse
import http.server
import os
import posixpath
import sys
import urllib.parse

APP = os.path.dirname(os.path.abspath(__file__))
TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".md": "text/markdown; charset=utf-8",
}


def make_handler(root):
    mounts = {"site": os.path.join(APP, "site"), "data": os.path.join(root, "data")}

    class Handler(http.server.BaseHTTPRequestHandler):
        server_version = "ScoreboardViewer/1.0"

        def resolve(self):
            path = urllib.parse.unquote(urllib.parse.urlsplit(self.path).path)
            parts = [p for p in posixpath.normpath(path).split("/") if p and p not in (".", "..")]
            if not parts or parts[0] not in mounts:
                return None
            if parts == ["site"]:
                parts.append("index.html")
            base = os.path.realpath(mounts[parts[0]])
            target = os.path.realpath(os.path.join(base, *parts[1:]))
            if os.path.commonpath([base, target]) != base or not os.path.isfile(target):
                return None
            if os.path.splitext(target)[1] not in TYPES:
                return None
            return target

        def respond(self, send_body):
            url = urllib.parse.urlsplit(self.path)
            if url.path in ("", "/", "/site"):
                # keep the query string (for example ?today=YYYY-MM-DD) across the redirect
                self.send_response(302)
                self.send_header("Location", "/site/" + ("?" + url.query if url.query else ""))
                self.end_headers()
                return
            target = self.resolve()
            if target is None:
                self.send_error(404, "Not found")
                return
            with open(target, "rb") as fh:
                body = fh.read()
            self.send_response(200)
            self.send_header("Content-Type", TYPES[os.path.splitext(target)[1]])
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            # the page needs nothing from anywhere else, so say so
            self.send_header("Content-Security-Policy",
                             "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self'")
            self.end_headers()
            if send_body:
                self.wfile.write(body)

        def do_GET(self):
            self.respond(True)

        def do_HEAD(self):
            self.respond(False)

        def log_message(self, fmt, *args):
            sys.stderr.write("%s %s\n" % (self.address_string(), fmt % args))

    return Handler


def main(argv=None):
    parser = argparse.ArgumentParser(description="Serve the scoreboard locally. Read-only.")
    parser.add_argument("--root", default=APP, help="folder whose data/ is shown (default: this folder)")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args(argv)
    root = os.path.abspath(args.root)
    if not os.path.isfile(os.path.join(root, "data", "latest.json")):
        print("ERROR: %s has no data/latest.json. Run snapshot.py (and focus.py) for that root first." % root, file=sys.stderr)
        return 2
    server = http.server.ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(root))
    print("data from %s" % os.path.join(root, "data"))
    print("open http://127.0.0.1:%d/site/" % args.port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
