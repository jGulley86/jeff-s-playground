#!/usr/bin/env python3
"""Build scoreboard.html: the scoreboard as ONE file that opens by double-click or tap.

Usage:
    python3 build_standalone.py                       reads ./app, writes ./scoreboard.html
    python3 build_standalone.py --app PATH            another app folder (needs site/ and data/)
    python3 build_standalone.py --out PATH            write somewhere else

Run it after snapshot.py and focus.py each day; it overwrites the output file.
Standard library only. No network. It reads five files and writes one:

    <app>/site/index.html, app.css, app.js            copied in unchanged
    <app>/data/latest.json                            required
    <app>/data/focus/latest.json                      optional; if absent the page shows the
                                                      same "No focus note found" as the served site

How it works: the stylesheet and app.js are inlined verbatim. The two JSON files are put in
inert <script type="application/json"> blocks, and a few lines placed before app.js make
fetch() answer the two paths app.js asks for (read from its CONFIG) out of those blocks.
Any other fetch is refused, and a Content-Security-Policy in the file blocks every outside
request. app.js itself is not edited, so the page renders exactly what serve.py shows for
the same data, including the "not current" banner when the snapshot is more than a day old.

This script computes no metric and changes no value: the JSON is embedded as written.
"""
import argparse
import base64
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CSS_TAG = '<link rel="stylesheet" href="app.css">'
JS_TAG = '<script src="app.js"></script>'

# Placed before app.js. Answers the two data paths from the embedded blocks; refuses the rest.
SHIM = """(function () {
  "use strict";
  var blocks = document.querySelectorAll('script[type="application/json"][data-inline-for]');
  var inlined = {};
  for (var i = 0; i < blocks.length; i++) inlined[blocks[i].getAttribute("data-inline-for")] = blocks[i];
  var missing = __MISSING__;
  window.fetch = function (url) {
    var key = String(url);
    if (Object.prototype.hasOwnProperty.call(inlined, key)) {
      var text = inlined[key].textContent;
      return Promise.resolve({
        ok: true, status: 200,
        json: function () { return Promise.resolve(JSON.parse(text)); },
        text: function () { return Promise.resolve(text); }
      });
    }
    if (missing.indexOf(key) !== -1) {
      return Promise.resolve({ ok: false, status: 404 });
    }
    return Promise.reject(new TypeError("standalone file: no request is made for " + key));
  };
})();"""


class BuildError(Exception):
    pass


def read_text(path):
    try:
        with open(path, "r", encoding="utf-8", newline="") as fh:
            return fh.read()
    except OSError as err:
        raise BuildError("cannot read %s (%s)" % (path, err.strerror or err))


def sha256_hex(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def csp_hash(text):
    return "'sha256-%s'" % base64.b64encode(hashlib.sha256(text.encode("utf-8")).digest()).decode("ascii")


def config_url(js, key):
    """The path app.js asks for, read from its CONFIG so the two never drift apart."""
    found = re.findall(r'\b%s:\s*"([^"\\]+)"' % re.escape(key), js)
    if len(found) != 1:
        raise BuildError("expected exactly one %s: \"...\" in site/app.js, found %d" % (key, len(found)))
    return found[0]


def replace_once(html, tag, replacement, what):
    if html.count(tag) != 1:
        raise BuildError("site/index.html should contain %s exactly once (%s); found %d"
                         % (tag, what, html.count(tag)))
    return html.replace(tag, replacement)


def json_block(url, text, path):
    try:
        json.loads(text)
    except ValueError as err:
        raise BuildError("%s is not valid JSON (%s)" % (path, err))
    # "<" can only occur inside a JSON string, where \\u003c means the same character.
    # Escaping it keeps any "</script>" in the data from ending the block early.
    safe = text.replace("<", "\\u003c")
    return '<script type="application/json" data-inline-for="%s">%s</script>' % (url, safe)


def build(app):
    site = os.path.join(app, "site")
    snap_path = os.path.join(app, "data", "latest.json")
    focus_path = os.path.join(app, "data", "focus", "latest.json")

    html = read_text(os.path.join(site, "index.html"))
    css = read_text(os.path.join(site, "app.css"))
    js = read_text(os.path.join(site, "app.js"))
    if not os.path.isfile(snap_path):
        raise BuildError("%s not found. Run snapshot.py (and focus.py) first." % snap_path)
    snap = read_text(snap_path)
    focus = read_text(focus_path) if os.path.isfile(focus_path) else None

    if "</style" in css.lower():
        raise BuildError("site/app.css contains '</style', which cannot be inlined safely")
    if "</script" in js.lower() or "<!--" in js:
        raise BuildError("site/app.js contains '</script' or '<!--', which cannot be inlined safely")

    snap_url = config_url(js, "snapshotUrl")
    focus_url = config_url(js, "focusUrl")
    for url in (snap_url, focus_url):
        if '"' in url or "<" in url or "&" in url:
            raise BuildError("unexpected character in data path %r" % url)

    blocks = [json_block(snap_url, snap, snap_path)]
    missing = []
    if focus is None:
        missing.append(focus_url)
    else:
        blocks.append(json_block(focus_url, focus, focus_path))
    shim = SHIM.replace("__MISSING__", json.dumps(missing))

    csp = ("default-src 'none'; script-src %s %s; style-src %s; base-uri 'none'; form-action 'none'"
           % (csp_hash(shim), csp_hash(js), csp_hash(css)))
    snapshot_date = json.loads(snap).get("snapshot_date", "unknown")
    sources = [("site/index.html", html), ("site/app.css", css), ("site/app.js", js),
               ("data/latest.json", snap)]
    if focus is not None:
        sources.append(("data/focus/latest.json", focus))
    note = ["Standalone copy made by build_standalone.py. Do not edit; regenerate.",
            "Snapshot date: %s" % str(snapshot_date).replace("--", "- -")]
    note += ["%s sha256 %s" % (name, sha256_hex(text)) for name, text in sources]
    if focus is None:
        note.append("data/focus/latest.json was absent when this was built")
    comment = "<!--\n  " + "\n  ".join(note) + "\n-->"

    out = html
    out = replace_once(out, CSS_TAG,
                       '<meta http-equiv="Content-Security-Policy" content="%s">\n  <style>%s</style>' % (csp, css),
                       "the stylesheet link")
    out = replace_once(out, JS_TAG,
                       "%s\n  <script>%s</script>\n  <script>%s</script>" % ("\n  ".join(blocks), shim, js),
                       "the script tag")
    out = replace_once(out, "<!doctype html>", "<!doctype html>\n" + comment, "the doctype")
    return out, snapshot_date, focus is not None


def main(argv=None):
    parser = argparse.ArgumentParser(description="Build the single-file scoreboard (scoreboard.html).")
    parser.add_argument("--app", default=os.path.join(HERE, "app"),
                        help="app folder holding site/ and data/ (default: ./app next to this script)")
    parser.add_argument("--out", default=os.path.join(HERE, "scoreboard.html"),
                        help="file to write (default: ./scoreboard.html next to this script)")
    args = parser.parse_args(argv)
    app = os.path.abspath(args.app)
    out_path = os.path.abspath(args.out)
    try:
        page, snapshot_date, has_focus = build(app)
    except BuildError as err:
        print("ERROR: %s" % err, file=sys.stderr)
        return 2
    tmp = out_path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="") as fh:
        fh.write(page)
    os.replace(tmp, out_path)
    print("wrote %s (%d bytes), snapshot %s, focus note %s"
          % (out_path, len(page.encode("utf-8")), snapshot_date, "included" if has_focus else "ABSENT"))
    return 0


if __name__ == "__main__":
    sys.exit(main())

# DECISIONS
# - app.js, app.css and index.html are inlined byte for byte; only the two tags that pointed
#   at app.css and app.js are replaced. Nothing in the rendering code is patched.
# - fetch() is replaced inside the generated file only. The paths it answers are read from
#   CONFIG in app.js, so a path change there is picked up or fails the build loudly.
# - A Content-Security-Policy with hashes of the three inlined blocks is added, so the file
#   cannot load or call anything outside itself even if the data held markup.
# - The JSON is embedded as written (only "<" is escaped inside strings). No value is touched.
# - Output is deterministic: no build time is stamped, so the same inputs give the same file.
#   The snapshot date and input hashes are in an HTML comment, not in the visible page.
# - The footer line still reads "Read from ../data/latest.json and ../data/focus/latest.json",
#   because it comes from app.js unchanged and the brief asks for the same rendered content.
