"""Checks a chapter's prose for the slips STYLE.md rules out.

It looks outside code blocks, inline code and link addresses, and reports:
- em and en dashes;
- American spellings where the series writes British ones (colour, centre);
- the -ise forms of words the series writes with -ize (organize, optimize).

Usage: python3 -I check_prose.py CHAPTER...
"""
import pathlib
import re
import sys

AMERICAN = {
    "color": "colour", "colors": "colours", "colored": "coloured", "colorful": "colourful",
    "center": "centre", "centers": "centres", "centered": "centred",
    "behavior": "behaviour", "behaviors": "behaviours",
    "favorite": "favourite", "gray": "grey", "math": "maths", "neighbor": "neighbour",
    "neighbors": "neighbours", "analyze": "analyse", "catalog": "catalogue",
}
ISE = re.compile(r"\b((?:organ|optim|real|recogn|initial|serial|normal|summar|custom|final|special"
                 r"|visual|minim|maxim|priorit|synchron|categor|memor|author|util|emphas|apolog"
                 r"|standard|central|local|parallel|random)is(?:e|es|ed|ing|ation|ations))\b", re.I)
WORD = re.compile(r"[A-Za-z]+")


def prose_lines(text):
    """The chapter's prose lines, numbered, with inline code, HTML tags and link addresses removed."""
    fenced, front = False, text.startswith("---\n")
    for number, line in enumerate(text.splitlines(), 1):
        if front:
            front = number == 1 or line != "---"
            continue
        if line.lstrip().startswith("```"):
            fenced = not fenced
            continue
        if fenced:
            continue
        line = re.sub(r"`[^`]*`", "", line)
        line = re.sub(r"\]\([^)]*\)", "]", line)
        line = re.sub(r"<[^>]*>", "", line)
        yield number, line


problems = 0
for path in map(pathlib.Path, sys.argv[1:]):
    for number, line in prose_lines(path.read_text()):
        found = []
        if "—" in line or "–" in line:
            found.append("a dash; use a full stop or a comma")
        for word in WORD.findall(line):
            if word.lower() in AMERICAN:
                found.append(f"{word!r}; write {AMERICAN[word.lower()]!r}")
        for word in ISE.findall(line):
            found.append(f"{word!r}; write it with -ize")
        for item in found:
            print(f"{path.name}:{number}: {item}")
            problems += 1
print(f"prose: {problems} problem(s) in {len(sys.argv) - 1} chapter(s)")
sys.exit(1 if problems else 0)
