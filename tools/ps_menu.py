# -*- coding: utf-8 -*-
"""
"Gamepad Setup" screen for the PlayStation version of the mod.

- The controller picture is package/playstation/source/ps_controller.jpg (turned into textures
  by ps_controller_image.py). This module sets where it goes in the menu.
- The original menu draws the lines that link each label to its button as a single vector shape
  (id 891 in Libs/UI/FrontEnd/Options.gfx). For the PlayStation controller every line is redrawn
  to point at the buttons in that picture.

Coordinates are menu pixels (shape 891 is placed at (555.3, 253.05)).
"""
import math

from swf_shape import decode_shape, encode_shape2, find_shape, long_tag, polygon_outline, replace_tag

# ----------------------------------------------------------------------------- picture
# Where the controller picture sits in the menu (same rectangle as the original textures: 248x157)
IMAGE_RECT = (623.9, 318.0, 248.0, 157.0)
MENU_CENTER = (747.9, 396.5)
# In ps_controller.jpg (2000x926) the controller spans x 698 to 1314 and y 274 to 670, centered on x = 1005
IMAGE_CENTER = (1005.0, 472.0)
SCALE = 0.39                      # menu pixels per picture pixel


def image_to_menu(x, y):
    return (MENU_CENTER[0] + (x - IMAGE_CENTER[0]) * SCALE, MENU_CENTER[1] + (y - IMAGE_CENTER[1]) * SCALE)


def menu_to_image(x, y):
    return (IMAGE_CENTER[0] + (x - MENU_CENTER[0]) / SCALE, IMAGE_CENTER[1] + (y - MENU_CENTER[1]) / SCALE)


# Positions measured in ps_controller.jpg (circles fitted to the pixels of each button)
IMAGE_POS = {
    'l2': (812.0, 291.0), 'l1': (790.0, 310.0), 'r2': (1198.0, 291.0), 'r1': (1220.0, 310.0),
    'share': (876.5, 357.4), 'options': (1133.5, 357.4),
    'dpad_up': (812.6, 381.8), 'dpad_left': (780.8, 414.1),
    'dpad_right': (838.5, 418.0), 'dpad_down': (812.6, 445.4),
    'triangle': (1197.45, 370.2), 'circle': (1242.0, 414.0),
    'cross': (1197.45, 458.0), 'square': (1152.9, 414.0),
    'left_stick': (906.0, 498.9), 'right_stick': (1104.0, 499.0),
    'left_ring': (905.9, 500.9), 'right_ring': (1104.0, 500.9),
}
BUTTON_RADIUS = 20.0 * SCALE      # face buttons
RING_RADIUS = 55.5 * SCALE        # outer ring around each stick

POS = {k: image_to_menu(*v) for k, v in IMAGE_POS.items()}

# ----------------------------------------------------------------------------- lines
HALF_WIDTH = 0.5                  # the menu's lines are 1 px wide
DOT_RADIUS = 2.5
LEFT_X, RIGHT_X = 555.3, 945.4    # where the lines start, next to the labels
# y of each row of labels (same as in the original menu)
LEFT_ROWS = (253.05, 284.05, 315.05, 350.05, 385.05, 417.05, 457.05, 483.05, 515.05)
RIGHT_ROWS = (253.05, 284.05, 315.05, 349.6, 386.05, 416.95, 450.45, 482.05, 515.05)
# Original outlines that are kept (two tiny marks next to the labels on the right)
KEEP = (2, 3)


def _down_to(x0, row, p):
    """Across to just above the point, then straight down to its edge."""
    return [(x0, row), (p[0], row), (p[0], p[1] - DOT_RADIUS)]


def _up_to(x0, row, p, stop_y=None):
    """Across to just below the point, then straight up to its edge (or up to stop_y)."""
    return [(x0, row), (p[0], row), (p[0], stop_y if stop_y is not None else p[1] + DOT_RADIUS)]


def _diagonal_to(x0, row, end):
    """Across, then diagonally at 45 degrees to end."""
    dx = abs(end[1] - row)
    elbow = end[0] - dx if x0 < end[0] else end[0] + dx
    return [(x0, row), (elbow, row), end]


def _on_circle(c, r, angle):
    a = math.radians(angle)
    return (c[0] + r * math.cos(a), c[1] + r * math.sin(a))


def _ring_y(c, r, x):
    """y of the bottom edge of a ring at x."""
    return c[1] + math.sqrt(r * r - (x - c[0]) ** 2)


def lines():
    """(name, path, end dot or None) for every line. Angles go clockwise from the right."""
    k = DOT_RADIUS / math.sqrt(2)
    left, right = LEFT_ROWS, RIGHT_ROWS
    lring, rring = POS['left_ring'], POS['right_ring']
    x_view = rring[0] + 10.6                     # the movement line on the left mirrors it
    x_move = 2 * MENU_CENTER[0] - x_view
    x_square = POS['square'][0] + 4.4            # right of the button's center, clear of the stick
    y_square = POS['square'][1] + math.sqrt(BUTTON_RADIUS ** 2 - 4.4 ** 2)
    tri = _on_circle(POS['triangle'], BUTTON_RADIUS, -45)
    circ = _on_circle(POS['circle'], BUTTON_RADIUS, 45)
    return [
        # ---- left side: SHARE, L2, L1, D-pad, left stick
        ('share', _down_to(LEFT_X, left[0], POS['share']), POS['share']),
        ('l2', _down_to(LEFT_X, left[1], POS['l2']), POS['l2']),
        ('l1', _down_to(LEFT_X, left[2], POS['l1']), POS['l1']),
        ('dpad_up', _diagonal_to(LEFT_X, left[3], (POS['dpad_up'][0] - k, POS['dpad_up'][1] - k)), POS['dpad_up']),
        ('dpad_left', _diagonal_to(LEFT_X, left[4], (POS['dpad_left'][0] - k, POS['dpad_left'][1] + k)), POS['dpad_left']),
        ('dpad_down', _diagonal_to(LEFT_X, left[5], (POS['dpad_down'][0] - k, POS['dpad_down'][1] + k)), POS['dpad_down']),
        ('dpad_right', _up_to(LEFT_X, left[6], POS['dpad_right']), POS['dpad_right']),
        ('movement', _up_to(LEFT_X, left[7], (x_move, 0), _ring_y(lring, RING_RADIUS, x_move)), None),
        ('l3', _up_to(LEFT_X, left[8], POS['left_stick']), POS['left_stick']),
        # ---- right side: OPTIONS, R2, R1, face buttons, right stick
        ('options', _down_to(RIGHT_X, right[0], POS['options']), POS['options']),
        ('r2', _down_to(RIGHT_X, right[1], POS['r2']), POS['r2']),
        ('r1', _down_to(RIGHT_X, right[2], POS['r1']), POS['r1']),
        ('triangle', _diagonal_to(RIGHT_X, right[3], tri), None),
        ('circle', _diagonal_to(RIGHT_X, right[4], circ), None),
        ('cross', _up_to(RIGHT_X, right[5], POS['cross'], POS['cross'][1] + BUTTON_RADIUS), None),
        ('square', _up_to(RIGHT_X, right[6], (x_square, 0), y_square), None),
        ('view', _up_to(RIGHT_X, right[7], (x_view, 0), _ring_y(rring, RING_RADIUS, x_view)), None),
        ('r3', _up_to(RIGHT_X, right[8], POS['right_stick']), POS['right_stick']),
    ]


# ----------------------------------------------------------------------------- checks
def _dist_to_segment(p, a, b):
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    t = 0 if l2 == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / l2))
    return math.hypot(p[0] - ax - t * dx, p[1] - ay - t * dy)


def _segments_cross(a, b, c, d):
    def orient(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return orient(a, b, c) * orient(a, b, d) < 0 and orient(c, d, a) * orient(c, d, b) < 0


def check(min_gap=2.5):
    """Return the problems found: lines that cross or touch each other (or another line's dot)."""
    ls = lines()
    problems = []
    for i, (n1, path1, dot1) in enumerate(ls):
        s1 = list(zip(path1, path1[1:]))
        for n2, path2, dot2 in ls[i + 1:]:
            s2 = list(zip(path2, path2[1:]))
            dmin = min(_dist_to_segment(q, a, b) for c, d in s2 for q in (c, d) for a, b in s1)
            dmin = min(dmin, min(_dist_to_segment(q, c, d) for a, b in s1 for q in (a, b) for c, d in s2))
            crossing = any(_segments_cross(a, b, c, d) for a, b in s1 for c, d in s2)
            if crossing or dmin < min_gap:
                problems.append('%s / %s: %s (%.1f px)' % (n1, n2, 'crossing' if crossing else 'too close', dmin))
            for p, n in ((dot2, n2),):
                if p and min(_dist_to_segment(p, a, b) for a, b in s1) < DOT_RADIUS + 2:
                    problems.append('%s runs over the dot of %s' % (n1, n))
            if dot1 and min(_dist_to_segment(dot1, c, d) for c, d in s2) < DOT_RADIUS + 2:
                problems.append('%s runs over the dot of %s' % (n2, n1))
    return problems


# ----------------------------------------------------------------------------- geometry
def _stroke_outline(pts):
    """Polygon of the stroke (1 px wide, mitered joins) with a round cap at the start."""
    hw = HALF_WIDTH
    dirs = []
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        l = math.hypot(x2 - x1, y2 - y1)
        dirs.append(((x2 - x1) / l, (y2 - y1) / l))
    normals = [(dy, -dx) for dx, dy in dirs]

    def offset(sign):
        out = []
        for i, p in enumerate(pts):
            if i == 0 or i == len(pts) - 1:
                n = normals[0] if i == 0 else normals[-1]
                out.append((p[0] + sign * hw * n[0], p[1] + sign * hw * n[1]))
            else:
                n1, n2 = normals[i - 1], normals[i]
                m = (n1[0] + n2[0], n1[1] + n2[1])
                scale = hw / (1 + n1[0] * n2[0] + n1[1] * n2[1])
                out.append((p[0] + sign * m[0] * scale, p[1] + sign * m[1] * scale))
        return out

    left, right = offset(1), offset(-1)
    p0, d0 = pts[0], dirs[0]
    back = math.atan2(-d0[1], -d0[0])
    arc = [(p0[0] + hw * math.cos(back + math.radians(a)), p0[1] + hw * math.sin(back + math.radians(a)))
           for a in (-60, -30, 0, 30, 60)]
    # the arc runs from right[0] to left[0] around the back of the start point
    if math.hypot(arc[0][0] - right[0][0], arc[0][1] - right[0][1]) > math.hypot(arc[-1][0] - right[0][0], arc[-1][1] - right[0][1]):
        arc = arc[::-1]
    return left + right[::-1] + arc


def _circle(cx, cy, r, n):
    return [(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def _area(p):
    return sum(p[i][0] * p[(i + 1) % len(p)][1] - p[(i + 1) % len(p)][0] * p[i][1] for i in range(len(p))) / 2


def _to_twips(poly):
    """Twips relative to the shape, counterclockwise on screen with the fill on the left (f0)."""
    pts = [((x - 555.3) * 20, (y - 253.05) * 20) for x, y in poly]
    if _area(pts) > 0:
        pts = pts[::-1]
    return polygon_outline(pts, f0=1, f1=0)


def new_outlines():
    out = []
    for _, path, dot in lines():
        out.append(_to_twips(_stroke_outline(path)))
        if dot:
            out.append(_to_twips(_circle(dot[0], dot[1], DOT_RADIUS, 16)))
    return out


def ps_shape(data):
    """Return the (decompressed) .gfx with shape 891 redrawn for the PlayStation controller."""
    problems = check()
    if problems:
        raise SystemExit('The PlayStation menu lines have problems:\n  ' + '\n  '.join(problems))
    tag = find_shape(data, 891)
    if tag[0] != 22:
        raise SystemExit('Shape 891 is not of the expected type (DefineShape2)')
    original = decode_shape(data, tag)
    if len(original) != 29:
        raise SystemExit('Shape 891 does not have the expected structure (%d outlines)' % len(original))
    outlines = [original[i] for i in KEEP] + new_outlines()
    body = encode_shape2(891, outlines)
    return replace_tag(data, tag, long_tag(22, body)), outlines
