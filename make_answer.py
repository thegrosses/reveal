#!/usr/bin/env python3
"""Helper for the reveal page in docs/index.html.

  python3 make_answer.py encode boy      print a new answer token (or: encode girl)
  python3 make_answer.py test            build test copies of both endings in test/
  python3 make_answer.py check           check docs/index.html is ready to publish
  python3 make_answer.py check --show    the same, and also print which answer is set

Paste the token from "encode" into the answer line near the top of the
script in docs/index.html. Every run gives a different token, so a token
never looks the same twice, and a phone that played a test copy starts
fresh on the real page.
"""
import re
import secrets
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PAGE = HERE / "docs" / "index.html"
PREVIEW = HERE / "docs" / "preview.jpg"
TESTDIR = HERE / "test"
ANSWERS = ("boy", "girl")

ANSWER_LINE = re.compile(r'^(\s*answer:\s*")([^"]*)(")', re.M)
IRISH_LINE = re.compile(r"^(\s*irish:\s*)(true|false)", re.M)
TEST_LINE = re.compile(r"^(\s*test:\s*)(true|false)", re.M)
CONFIG_BLOCK = re.compile(r"const CONFIG = \{(.*?)\n\s*\};", re.S)
DASHES = re.compile("[-‐-―−]")


def h32(s):
    """Must match h32() in index.html."""
    m = 0xFFFFFFFF
    h = 0x811C9DC5
    for ch in s:
        h ^= ord(ch)
        h = (h * 0x01000193) & m
    h ^= h >> 16
    h = (h * 0x85EBCA6B) & m
    h ^= h >> 13
    h = (h * 0xC2B2AE35) & m
    h ^= h >> 16
    return "%08x" % h


def decode(token):
    token = token.strip().lower()
    if not re.fullmatch(r"[0-9a-f]{16}", token):
        return None
    salt, check = token[:8], token[8:]
    hits = [a for a in ANSWERS if h32(salt + "/" + a) == check]
    return hits[0] if len(hits) == 1 else None


def encode(answer):
    while True:
        salt = secrets.token_hex(4)
        token = salt + h32(salt + "/" + answer)
        if decode(token) == answer:  # re-roll on the 1 in 4 billion clash
            return token


def set_line(html, pattern, value):
    out, n = pattern.subn(lambda m: m.group(1) + value + (m.group(3) if m.re.groups >= 3 else ""), html, count=1)
    if n != 1:
        sys.exit("Could not find the line to change in docs/index.html (%s)" % pattern.pattern)
    return out


def cmd_encode(answer):
    answer = answer.strip().lower()
    if answer not in ANSWERS:
        sys.exit('Say "boy" or "girl", e.g.  python3 make_answer.py encode girl')
    token = encode(answer)
    print("Token for %s: %s" % (answer, token))
    print("Put it on the answer line near the top of the script in docs/index.html:")
    print('    answer: "%s",' % token)


TEST_INDEX = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Reveal test copies</title>
<style>
body{font:17px/1.4 -apple-system,BlinkMacSystemFont,Roboto,Arial,sans-serif;margin:0;padding:24px 18px;background:#f7f0e5;color:#3a3128}
h1{font-size:24px;margin:0 0 4px}p{margin:0 0 18px;color:#6c5e4f}
h2{font-size:18px;margin:22px 0 8px}
a{display:block;padding:14px 16px;margin:0 0 8px;border-radius:14px;background:#fff;color:#3a3128;text-decoration:none;border:1px solid #dcc9a3}
</style></head><body>
<h1>Test copies</h1>
<p>Fake answers only. Each copy has a Reset button at the bottom so you can play it again.</p>
%s
</body></html>
"""


def cmd_test():
    html = PAGE.read_text(encoding="utf-8")
    TESTDIR.mkdir(exist_ok=True)
    groups = []
    for answer in ANSWERS:
        token = encode(answer)  # same token for this ending's plain and Irish copies
        for irish in (False, True):
            out = set_line(html, ANSWER_LINE, token)
            out = set_line(out, IRISH_LINE, "true" if irish else "false")
            out = set_line(out, TEST_LINE, "true")
            name = answer + ("-irish" if irish else "") + ".html"
            (TESTDIR / name).write_text(out, encoding="utf-8")
        links = [
            (answer + ".html", "No ?g= (default greeting)"),
            (answer + ".html?g=1", "?g=1"),
            (answer + ".html?g=2", "?g=2"),
            (answer + "-irish.html", "With the Irish line"),
        ]
        groups.append("<h2>%s ending</h2>\n" % answer.capitalize() +
                      "\n".join('<a href="%s">%s</a>' % (href, label) for href, label in links))
    if PREVIEW.exists():
        shutil.copy2(PREVIEW, TESTDIR / "preview.jpg")
    (TESTDIR / "index.html").write_text(TEST_INDEX % "\n".join(groups), encoding="utf-8")
    print("Test copies written to %s" % TESTDIR)
    print("The boy and the Irish boy copy share a token, so they share one saved guess (same for girl).")


def cmd_check(show):
    html = PAGE.read_text(encoding="utf-8")
    problems = []
    m = ANSWER_LINE.search(html)
    answer = decode(m.group(2)) if m else None
    if not answer:
        problems.append('answer is not a valid token yet. Run: python3 make_answer.py encode boy   (or girl)')
    t = TEST_LINE.search(html)
    if t and t.group(2) == "true":
        problems.append("test is true. Set it back to false.")
    if "YOUR-NAME" in html or "YOUR-REPO" in html:
        problems.append("og:image still says YOUR-NAME / YOUR-REPO. Put in your GitHub Pages address.")
    block = CONFIG_BLOCK.search(html)
    if block:
        lines = [ln for ln in block.group(1).splitlines() if not ln.strip().startswith("//")]
        for s in re.findall(r'"([^"]*)"', "\n".join(lines)):
            if s.startswith("[") and s.endswith("]"):
                problems.append("%s is still a placeholder." % s)
            if DASHES.search(s):
                problems.append('This on screen text has a hyphen or dash: "%s"' % s)
    else:
        problems.append("Could not find the CONFIG block.")
    if not PREVIEW.exists():
        problems.append("docs/preview.jpg is missing.")

    if problems:
        print("Not ready:")
        for p in problems:
            print("  * " + p)
    else:
        print("Ready to publish. The answer token is valid.")
    if show and answer:
        print("Answer set: %s" % answer)
    return 1 if problems else 0


def main(argv):
    if len(argv) >= 2 and argv[0] == "encode":
        cmd_encode(argv[1])
        return 0
    if argv[:1] == ["test"]:
        cmd_test()
        return 0
    if argv[:1] == ["check"]:
        return cmd_check("--show" in argv)
    print(__doc__.strip())
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
