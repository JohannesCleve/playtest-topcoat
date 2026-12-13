"""Checks a tutorial chapter's code blocks against its replay.

Every ```rust, ```toml, ```css, ```html, ```sh and ```sql block must appear, as
written or indented by four spaces (a test shown without its module), in one
of the replay script's strings, in the step folder's files, or in the replay's
snapshots of each stage. A ```css block is a stylesheet, and an ```sh block
is a shell script file and an ```sql block a migration, where a ```bash block is a command to type. Every line of a ```text block must be a line of one of the replay's
saved outputs, except a line of three dots, which marks lines left out. A
```json block may be laid out over many lines, but must hold the same data as
one line of an output.
Blocks listed with --allow are skipped, by their first line.

Usage: python3 -I check_chapter.py CHAPTER REPLAY_SCRIPT REPLAY_OUT STEP_DIR [--allow FIRST_LINE ...]
"""
import ast
import json
import pathlib
import re
import sys

chapter, script, out, step = (pathlib.Path(a) for a in sys.argv[1:5])
allow = sys.argv[sys.argv.index("--allow") + 1:] if "--allow" in sys.argv else []

# The replay's snippets as Python reads them, so that a block that shows an
# escape such as \" or \n, where the snippet means a quote or a line break,
# matches nothing.
snippets = [node.value for node in ast.walk(ast.parse(script.read_text()))
            if isinstance(node, ast.Constant) and isinstance(node.value, str)]
sources = snippets + [p.read_text() for p in step.rglob("*")
                      if p.suffix in (".rs", ".toml", ".css", ".html", ".sh", ".sql") and "target" not in p.parts]
# Replays that keep snapshots of each stage's files.
sources += [p.read_text() for p in out.glob("snapshots/*/**/*") if p.suffix in (".rs", ".toml", ".css", ".html", ".sh", ".sql")]
THREAD = re.compile(r"^(thread '[^']+') \(\d+\)")
TIMING = re.compile(r"finished in \d+\.\d+s$")
BUILD_TIME = re.compile(r"(target\(s\) in )[\dm. ]+s$")
STAMP = re.compile(r"^\d{4}-\d\d-\d\dT[\d:.]+Z")


def normal(line):
    """A line with the parts that change from run to run made the same."""
    line = BUILD_TIME.sub(r"\1Ns", line.rstrip())
    return STAMP.sub("TIME", TIMING.sub("finished in Ns", THREAD.sub(r"\1 (N)", line)))


output_lines = set()
for p in out.glob("*.txt"):
    output_lines.update(normal(line) for line in p.read_text().splitlines())


def as_json(line):
    try:
        return json.loads(line)
    except ValueError:
        return None


output_json = [as_json(line) for line in output_lines if line.startswith("{")]

blocks = re.findall(r"^( *)```(\w+)\n(.*?)^\1```$", chapter.read_text(), re.M | re.S)
problems, counts = [], {"rust": 0, "toml": 0, "css": 0, "html": 0, "sh": 0, "sql": 0, "text": 0, "json": 0}
CODE = ("rust", "toml", "css", "html", "sh", "sql")
for indent, kind, body in blocks:
    body = "\n".join(line[len(indent):] for line in body.splitlines()) + "\n"
    first = body.splitlines()[0] if body.strip() else ""
    if first in allow or kind not in counts:
        continue
    counts[kind] += 1
    indented = "".join("    " + line if line.strip() else line for line in body.splitlines(True))
    if kind in CODE and not any(body.rstrip("\n") in source or indented.rstrip("\n") in source
                                for source in sources):
        problems.append(f"{kind} block not in the replay or the step folder:\n{body}")
    if kind == "text":
        for line in body.splitlines():
            if line.strip() and line != "..." and normal(line) not in output_lines:
                problems.append(f"text line not in any output: {line!r}")
    if kind == "json" and as_json(body) not in output_json:
        problems.append(f"json block not the data of any output line:\n{body}")

others = "".join(f", {counts[kind]} {kind}" for kind in ("css", "html", "sh", "sql", "json") if counts[kind])
print(f"checked {counts['rust']} rust, {counts['toml']} toml{others} and {counts['text']} text blocks")
for problem in problems:
    print("PROBLEM:", problem)
sys.exit(1 if problems else 0)
