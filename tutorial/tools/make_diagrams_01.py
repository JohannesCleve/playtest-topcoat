"""Writes the diagram of tutorial chapter 1. Usage: make_diagrams_01.py OUT_DIR"""
import math
import sys

OUT = sys.argv[1]
NAVY, RAISED, LINE = "#0B1530", "#16244A", "#3D4F7F"
CREAM, CORAL, LIME, DIM = "#F7ECD6", "#FF8D75", "#C6FF2E", "#9AA8CC"
GOLD = "#F4CD6C"  # Pip's own gold
FONT = "Fredoka, ui-rounded, system-ui, sans-serif"
WIDTH = 684


def text(x, y, body, color=DIM, size=13, anchor="start"):
    return (f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-family="{FONT}" font-weight="600" '
            f'font-size="{size}" fill="{color}">{body}</text>')


def box(left, top, width, height, fill=RAISED, stroke=None, radius=8):
    line = f' stroke="{stroke}" stroke-width="1.5"' if stroke else ""
    return f'<rect x="{left}" y="{top}" width="{width}" height="{height}" rx="{radius}" fill="{fill}"{line}/>'


def star(cx, cy, outer, filled):
    points = []
    for i in range(10):
        radius = outer if i % 2 == 0 else outer * 0.45
        angle = math.radians(-90 + 36 * i)
        points.append(f"{cx + radius * math.cos(angle):.1f},{cy + radius * math.sin(angle):.1f}")
    fill = GOLD if filled else "none"
    return f'<polygon points="{" ".join(points)}" fill="{fill}" stroke="{GOLD}" stroke-width="1.2"/>'


def stars(left, y, count):
    return "".join(star(left + 7 + i * 15, y, 6, i < count) for i in range(5))


def pill(left, top, label, color=DIM, stroke=LINE):
    width = 14 + 7 * len(label)
    return box(left, top, width, 22, fill="none", stroke=stroke, radius=11) + text(
        left + width / 2, top + 15, label, color, 11, "middle"), left + width


# The browser window, with its address bar.
win_left, win_top, win_w, win_h, bar_h = 20, 20, WIDTH - 40, 448, 40
win_right, win_bottom = win_left + win_w, win_top + win_h
body = [box(win_left, win_top, win_w, win_h, fill=NAVY, stroke=LINE, radius=12)]
body.append(f'<line x1="{win_left}" y1="{win_top + bar_h}" x2="{win_right}" y2="{win_top + bar_h}" '
            f'stroke="{LINE}" stroke-width="1.5"/>')
for i in range(3):
    body.append(f'<circle cx="{win_left + 20 + i * 16}" cy="{win_top + bar_h / 2}" r="5" fill="{LINE}"/>')
body.append(box(win_left + 80, win_top + 9, win_w - 100, 22, fill=RAISED, radius=11))
body.append(f'<text x="{win_left + 96}" y="{win_top + 25}" font-family="{FONT}" font-weight="600" font-size="12">'
            f'<tspan fill="{LIME}">127.0.0.1:3000</tspan><tspan fill="{DIM}">/boards/3</tspan></text>')

# The site's header.
head_y = win_top + bar_h + 32
body.append(text(win_left + 22, head_y, "Plus Out playtest", LIME, 17))
body.append(text(win_right - 84, head_y, "Boards", CREAM, 12, "end") + text(win_right - 22, head_y, "Sign in", DIM, 12, "end"))
body.append(f'<line x1="{win_left + 22}" y1="{head_y + 14}" x2="{win_right - 22}" y2="{head_y + 14}" '
            f'stroke="{LINE}" stroke-width="1"/>')

# The boards, down the left.
side_left, side_top = win_left + 22, head_y + 40
body.append(text(side_left, side_top, "BOARDS", DIM, 10))
for i in range(1, 6):
    y = side_top + 16 + (i - 1) * 30
    if i == 3:
        body.append(box(side_left - 8, y, 122, 26, fill=RAISED))
    body.append(text(side_left + 4, y + 18, f"Board {i}", CREAM if i == 3 else DIM, 12))

# One board: its notes, a bar that sorts and filters them, and the form for a new one.
main_left, main_right = win_left + 170, win_right - 22
main_w = main_right - main_left
body.append(text(main_left, side_top + 6, "Board 3", CREAM, 16))
bar_y = side_top + 20
left = main_left
for label, on in [("Newest", True), ("Most stars", False), ("Open only", False)]:
    part, left = pill(left, bar_y, label, CREAM if on else DIM, CREAM if on else LINE)
    body.append(part)
    left += 8

notes = [
    ("The taps you get on this board feel one too few.", 2, 4, "Planned"),
    ("Love the sound when the last tile goes dark!", 5, 2, None),
    ("The hint ring stayed on after I pressed Undo.", 3, 1, "Fixed"),
]
card_top, card_h = bar_y + 36, 56
for i, (words, count, too, status) in enumerate(notes):
    top = card_top + i * (card_h + 8)
    body.append(box(main_left, top, main_w, card_h))
    body.append(text(main_left + 12, top + 22, words, CREAM, 12))
    body.append(stars(main_left + 10, top + 40, count))
    part, _ = pill(main_right - 92, top + 17, f"Me too {too}", DIM)
    body.append(part)
    if status:
        part, _ = pill(main_left + 100, top + 29, status, CORAL, CORAL)
        body.append(part)

form_top = card_top + 3 * (card_h + 8) + 4
body.append(box(main_left, form_top, main_w, 64, fill="none", stroke=LINE))
body.append(text(main_left + 12, form_top + 22, "Leave a note", CREAM, 12))
body.append(box(main_left + 12, form_top + 32, main_w - 110, 20, fill=RAISED, radius=6))
body.append(stars(main_right - 90, form_top + 42, 0))
assert form_top + 64 == win_bottom - 20, f"the form should end 20 above the window's edge, not at {form_top + 64}"

body.append(text(WIDTH / 2, win_bottom + 30,
                 "Lime marks what this chapter builds. Later chapters fill in the rest.", DIM, 13, "middle"))
height = win_bottom + 50

svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {height}" width="{WIDTH}" '
       f'height="{height}" role="img">\n<title>The playtest site this series builds</title>\n'
       f'<desc>A wireframe of the finished site in a browser window. The address bar reads '
       f'127.0.0.1:3000/boards/3, and its first part, 127.0.0.1:3000, is lime. The site\'s name at the top '
       f'left, Plus Out playtest, is lime too, because the site and its name are what this chapter builds. At the '
       f'top right are two links, Boards and Sign in. Down the left side is a list of five boards, Board 1 to '
       f'Board 5, with Board 3 selected. The rest of the page shows Board 3. '
       f'Under its name are three buttons, Newest, Most stars and Open only, with Newest selected. Three notes '
       f'follow, each with its text, a row of five stars and a Me too button. The taps you get on this board '
       f'feel one too few has 2 stars, 4 Me toos and the label Planned. Love the sound when the last tile goes '
       f'dark! has 5 stars and 2 Me toos. The hint ring stayed on after I pressed Undo has 3 stars, 1 Me too and '
       f'the label Fixed. Under the notes is a '
       f'form called Leave a note, with a text field and five empty stars. A caption under the window says that '
       f'lime marks what this chapter builds.</desc>\n'
       f'<rect width="{WIDTH}" height="{height}" rx="18" fill="{NAVY}"/>\n{"".join(body)}\n</svg>\n')
open(f"{OUT}/01-the-site.svg", "w").write(svg)
print("wrote 01-the-site.svg", WIDTH, height)
