#!/usr/bin/env python3
"""Build MORNING_REPORT.html from MORNING_REPORT.md: one file that opens by double-click or tap.

Usage:
    python3 build_report.py                    reads ./MORNING_REPORT.md, writes ./MORNING_REPORT.html
    python3 build_report.py --src PATH         another markdown file
    python3 build_report.py --out PATH         write somewhere else
    python3 build_report.py --css PATH         another app.css to take the colours from

Standard library only. No network. Nothing outside the output file is changed.

The colours and font stacks are not kept here: they are copied from the block between
"theme-tokens:start" and "theme-tokens:end" in app/site/app.css, so the report and the
scoreboard cannot drift apart. That block's comment in app.css says where each value comes
from (the company deck, not the website).

It handles exactly the markdown MORNING_REPORT.md uses: # and ## headings, paragraphs,
"- " and "1. " lists, pipe tables, **bold** and `code`. Anything else stops the build with
an error instead of guessing. The words are copied as written; only "&", "<", ">" are
escaped.
"""
import argparse
import html
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOKENS_START = "theme-tokens:start"
TOKENS_END = "/* theme-tokens:end */"

# Layout for the report. Every colour is a var() defined by the tokens taken from app.css.
CSS = """
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--text);border-top:4px solid var(--accent);font:16px/1.5 var(--font-body);overflow-wrap:anywhere}
main{max-width:760px;margin:0 auto;padding:16px 14px 40px}
h1,h2{font-family:var(--font-head);font-weight:800;text-transform:uppercase;letter-spacing:-0.01em}
h1{font-size:1.35rem;line-height:1.25;margin:0 0 8px}
h2{font-size:1.08rem;line-height:1.3;margin:0 0 8px}
p{margin:0 0 10px}
p:last-child,ul:last-child,ol:last-child{margin-bottom:0}
.lede{color:var(--text);padding:10px 12px;background:var(--surface);border:1px solid var(--border);border-left:4px solid var(--accent);border-radius:10px}
section{background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:14px 12px;margin-top:12px}
ul,ol{margin:0 0 10px;padding-left:22px}
li{margin:6px 0}
li:first-child{margin-top:0}
code{font:0.86em/1.4 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;background:var(--surface-2);border:1px solid var(--border);border-radius:4px;padding:0 4px}
.table-wrap{overflow-x:auto;margin:0 -4px}
table{width:100%;border-collapse:collapse;font-size:0.86rem;line-height:1.35}
th,td{text-align:left;vertical-align:top;padding:7px 4px;border-top:1px solid var(--border)}
thead th{border-top:0;color:var(--muted);font-size:0.8rem;font-weight:600}
td.nodata{color:var(--nodata);white-space:nowrap}
th:first-child,td:first-child{overflow-wrap:normal;word-break:normal}
@media (min-width:600px){main{padding:28px 20px 56px}section{padding:18px 18px}table{font-size:0.94rem}th,td{padding:8px 8px}}
"""


class BuildError(Exception):
    pass


def theme_tokens(css_path):
    """The palette block of app.css, copied as written (comments removed)."""
    try:
        with open(css_path, encoding="utf-8") as fh:
            css = fh.read()
    except OSError as err:
        raise BuildError("cannot read %s (%s)" % (css_path, err.strerror or err))
    if css.count(TOKENS_START) != 1 or css.count(TOKENS_END) != 1:
        raise BuildError("%s should contain one theme-tokens:start and one theme-tokens:end marker" % css_path)
    block = css[css.index(TOKENS_START):css.index(TOKENS_END)]
    block = block[block.index("*/") + 2:]
    block = re.sub(r"/\*.*?\*/", "", block, flags=re.S)
    if "</style" in block.lower() or "@import" in block or "url(" in block:
        raise BuildError("%s theme block contains something that must not be inlined" % css_path)
    lines = [ln.rstrip() for ln in block.split("\n") if ln.strip()]
    return "\n".join(lines)


def inline(text):
    out = []
    for i, part in enumerate(re.split(r"(`[^`]+`)", text)):
        if part.startswith("`") and part.endswith("`") and len(part) > 2:
            out.append("<code>%s</code>" % html.escape(part[1:-1], quote=False))
            continue
        bits = part.split("**")
        if len(bits) % 2 == 0:
            raise BuildError("unbalanced ** in: " + text)
        for j, b in enumerate(bits):
            b = html.escape(b, quote=False)
            out.append("<strong>%s</strong>" % b if j % 2 else b)
    return "".join(out)


def cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def convert(md):
    lines = md.split("\n")
    body, i, open_section, title, first_para = [], 0, False, None, True
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
        elif line.startswith("# "):
            title = line[2:]
            body.append("<h1>%s</h1>" % inline(title))
            i += 1
        elif line.startswith("## "):
            if open_section:
                body.append("</section>")
            body.append("<section>\n<h2>%s</h2>" % inline(line[3:]))
            open_section = True
            i += 1
        elif line.startswith("|"):
            head = cells(line)
            if not re.match(r"^\|(-+\|)+$", lines[i + 1].strip()):
                raise BuildError("table without separator row")
            i += 2
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append(cells(lines[i]))
                i += 1
            t = ['<div class="table-wrap"><table>', "<thead><tr>%s</tr></thead>" % "".join('<th scope="col">%s</th>' % inline(c) for c in head), "<tbody>"]
            for r in rows:
                if len(r) != len(head):
                    raise BuildError("ragged table row: %r" % r)
                t.append("<tr>%s</tr>" % "".join('<td%s>%s</td>' % (' class="nodata"' if c == "no data" else "", inline(c)) for c in r))
            t.append("</tbody></table></div>")
            body.append("\n".join(t))
        elif line.startswith("- ") or re.match(r"^\d+\. ", line):
            ordered = not line.startswith("- ")
            items = []
            expect = 1
            while i < len(lines) and (re.match(r"^\d+\. ", lines[i]) if ordered else lines[i].startswith("- ")):
                if ordered:
                    n, rest = lines[i].split(". ", 1)
                    if int(n) != expect:
                        raise BuildError("list numbering not 1..n at: " + lines[i])
                    expect += 1
                else:
                    rest = lines[i][2:]
                items.append("<li>%s</li>" % inline(rest))
                i += 1
            tag = "ol" if ordered else "ul"
            body.append("<%s>\n%s\n</%s>" % (tag, "\n".join(items), tag))
        elif line.startswith((" ", "\t", "#", ">", "```")):
            raise BuildError("unsupported markdown: " + line)
        else:
            para = []
            while i < len(lines) and lines[i].strip() and not lines[i].startswith(("#", "|", "- ")) and not re.match(r"^\d+\. ", lines[i]):
                para.append(lines[i])
                i += 1
            cls = ' class="lede"' if first_para and not open_section else ""
            first_para = False
            body.append("<p%s>%s</p>" % (cls, inline(" ".join(para))))
    if open_section:
        body.append("</section>")
    return title, "\n".join(body)


def build(src, css_path):
    try:
        with open(src, encoding="utf-8") as fh:
            md = fh.read()
    except OSError as err:
        raise BuildError("cannot read %s (%s)" % (src, err.strerror or err))
    title, body = convert(md)
    if title is None:
        raise BuildError("%s has no '# ' title line" % src)
    return """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="dark">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>%s</title>
<style>
%s
%s</style>
</head>
<body>
<main>
%s
</main>
</body>
</html>
""" % (html.escape(title, quote=False), theme_tokens(css_path), CSS.lstrip("\n"), body)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Build the single-file morning report (MORNING_REPORT.html).")
    parser.add_argument("--src", default=os.path.join(HERE, "MORNING_REPORT.md"),
                        help="markdown to read (default: ./MORNING_REPORT.md next to this script)")
    parser.add_argument("--out", default=os.path.join(HERE, "MORNING_REPORT.html"),
                        help="file to write (default: ./MORNING_REPORT.html next to this script)")
    parser.add_argument("--css", default=os.path.join(HERE, "app", "site", "app.css"),
                        help="stylesheet to take the theme block from (default: ./app/site/app.css)")
    args = parser.parse_args(argv)
    out_path = os.path.abspath(args.out)
    try:
        page = build(os.path.abspath(args.src), os.path.abspath(args.css))
    except BuildError as err:
        print("ERROR: %s" % err, file=sys.stderr)
        return 2
    tmp = out_path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="") as fh:
        fh.write(page)
    os.replace(tmp, out_path)
    print("wrote %s (%d bytes)" % (out_path, len(page.encode("utf-8"))))
    return 0


if __name__ == "__main__":
    sys.exit(main())

# DECISIONS
# - Moved here from a scratch script so the report HTML can be regenerated. The markdown
#   handling is the same code; it still refuses markdown it does not know.
# - Colours and font stacks are read from app/site/app.css (one marked block), not repeated
#   here, so the report follows the scoreboard theme automatically.
# - Dark only on screen, like the scoreboard, because the only brand source (the company
#   deck) is dark. The same block carries a plain ink-on-white fallback for printing.
# - "no data" cells use the scoreboard's no-data grey instead of the general muted colour.
# - The lede box's left rule and the bar across the top use the brand accent.
# - Output is deterministic: no build time is stamped.
