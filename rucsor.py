#!/usr/bin/env python3
"""Draws the Rucsor cursors.

  ~/.local/share/icons/Rucsor     the cursor theme
  ~/.local/share/rucsor/frames    closing, click and waiting frames for the Hyprland plugin

The colors come from the current Omarchy theme. Without one, DEFAULT is used.
"""
import math, os, shutil, struct, tomllib
import cairo

HOME = os.path.expanduser("~")
THEME = os.path.join(HOME, ".local/share/icons/Rucsor")
FRAMES = os.path.join(HOME, ".local/share/rucsor/frames")
OMARCHY_COLORS = os.path.join(HOME, ".local/state/omarchy/current/theme/colors.toml")

DEFAULT = "#d79921", "#fbf1c7", "#cc241d", "#1d2021"     # dot, link, forbidden, outline
SIZES = [24, 30, 36, 48, 72]
PI = math.pi

# The plugin has the same numbers. Change them in both places.
STEPS, STEP_MS = 16, 10                 # one shape opening or closing
SQUISH, PRESS, RELEASE = 0.62, 6, 10    # a click: how small it gets, frames down, frames up
CRUMBS, CHEW, CHEW_MS = 8, 6, 30        # waiting: crumbs in the circle, frames per bite
LAP = CRUMBS * CHEW
HOLD = 24 * 3600 * 1000                 # the last frame stays, so the opening plays only once


def rgb(h):
    return [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]


def oklab(h):
    r, g, b = (v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in rgb(h))
    l, m, s = ((0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3),
               (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3),
               (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3))
    return (0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
            1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
            0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s)


def distance(a, b):
    return math.dist(oklab(a), oklab(b))


def calm(color, link):
    """Darkens a color that glares or gets too close to the link color. Keeps the hue."""
    while oklab(color)[0] > 0.77 or (distance(color, link) < 0.16 and oklab(color)[0] > 0.6):
        color = "#" + "".join(f"{round(v * 255 * 0.98):02x}" for v in rgb(color))
    return color


def palette(path=OMARCHY_COLORS):
    """Colors for the dot, links, forbidden and the outline."""
    try:
        with open(path, "rb") as f:
            t = tomllib.load(f)
        back = t.get("dark_background", t["background"])
        link = max(t.get("bright_foreground", t["foreground"]), t["foreground"], key=lambda c: distance(c, back))
        dots = [t[k] for k in ("accent", "yellow", "blue", "orange") if k in t]
        if t.get("mode") != "light":
            dots = [calm(c, link) for c in dots]
        # the dot has to stand out from both the link color and the outline
        dot = next((c for c in dots if distance(c, link) > 0.15 and distance(c, back) > 0.25), dots[0])
        red = t.get("red", DEFAULT[2])
        _, a, b = oklab(red)
        if a < 0.08 or b < -0.02 or b > a or distance(red, dot) < 0.08:     # "red" isn't red in every theme
            red = DEFAULT[2]
        return dot, link, red, back
    except (OSError, KeyError, ValueError, IndexError):
        return DEFAULT


DOT, LINK, RED, OUTLINE = palette()


# Shapes live in a 24 x 24 box. The hotspot is always the center, (12, 12).
def dot(r=3, x=12, y=12):
    return ("dot", x, y, r)

def ring(r):
    return ("arc", 12, 12, r, 0, 2 * PI)

def line(*points):
    return ("line", points)

def tip(angle, reach=9, wing=3):
    """A small arrowhead pointing away from the center."""
    a = math.radians(angle)
    def p(x, y):
        return 12 + x * math.cos(a) - y * math.sin(a), 12 + x * math.sin(a) + y * math.cos(a)
    return line(p(reach - wing, -wing), p(reach, 0), p(reach - wing, wing))

def tips(angle, middle=None):
    size = (6 * 2 ** 0.5, 2 * 2 ** 0.5) if angle % 90 else (9, 3)   # diagonal tips land on whole pixels
    return [middle or dot(), tip(angle, *size), tip(angle + 180, *size)]

def plus(x, y, r):
    return [line((x - r, y), (x + r, y)), line((x, y - r), (x, y + r))]


UPRIGHT, FLAT = line((12, 6), (12, 18)), line((6, 12), (18, 12))
LENS = [ring(6), line((17, 17), (20.5, 20.5))]

SHAPES = {
    "default": [dot()],
    "pointer": [dot(3.5)],
    "text": [UPRIGHT],
    "vertical-text": [FLAT],
    "grab": [ring(5)],
    "grabbing": [dot(5)],
    "ew-resize": tips(0),
    "ns-resize": tips(90),
    "nwse-resize": tips(45),
    "nesw-resize": tips(-45),
    "col-resize": tips(0, UPRIGHT),
    "row-resize": tips(90, FLAT),
    "all-scroll": tips(0) + tips(90),
    "crosshair": [dot(1.5)] + [line((12 + 5 * x, 12 + 5 * y), (12 + 9 * x, 12 + 9 * y))
                               for x, y in ((1, 0), (-1, 0), (0, 1), (0, -1))],
    "cell": plus(12, 12, 6),
    "X_cursor": [line((7, 7), (17, 17)), line((17, 7), (7, 17))],
    "not-allowed": [ring(6), line((8, 8), (16, 16))],
    "zoom-in": LENS + plus(12, 12, 2),
    "zoom-out": LENS + [line((10, 12), (14, 12))],
    "copy": [dot()] + plus(19, 19, 3),
    "alias": [dot(), line((16, 21), (21, 16)), line((17, 16), (21, 16), (21, 20))],
    "context-menu": [dot(), line((16, 18), (22, 18)), line((16, 22), (22, 22))],
    "help": [dot(), ("arc", 19, 7, 2.5, -PI, PI / 2), line((19, 9.5), (19, 11)), dot(1.1, 19, 15)],
}
WAITING = "wait", "progress"
COLORS = {"pointer": LINK, "not-allowed": RED}

# Other names apps ask for, old X11 hashes included.
ALIASES = {
    "default": "arrow center_ptr left_ptr right_ptr top_left_arrow up_arrow",
    "pointer": "hand2 pointing_hand e29285e634086352946a0e7090d73106 9d800788f1b08800ae810202380a0822",
    "text": "xterm ibeam",
    "grab": "hand1 openhand",
    "grabbing": "closedhand dnd-none",
    "ew-resize": "e-resize w-resize left_side right_side sb_h_double_arrow h_double_arrow size_hor "
                 "028006030e0e7ebffc7f7070c0600140",
    "ns-resize": "n-resize s-resize top_side bottom_side sb_v_double_arrow v_double_arrow double_arrow size_ver "
                 "00008160000006810000408080010102",
    "nwse-resize": "nw-resize se-resize top_left_corner bottom_right_corner bd_double_arrow size_fdiag "
                   "c7088f0f3e6c8088236ef8e1e3e70000",
    "nesw-resize": "ne-resize sw-resize top_right_corner bottom_left_corner fd_double_arrow size_bdiag "
                   "fcf1c3c7cd4491d801f1e1c78f100000",
    "col-resize": "split_h 14fef782d02440884392942c11205230",
    "row-resize": "split_v 2870a09082c103050810ffdffffe0204",
    "all-scroll": "all-resize fleur size_all move dnd-move 4498f0e0c1937ffe01fd06f973665830 "
                  "9081237383d90e509aa00f00170e968f",
    "crosshair": "cross cross_reverse tcross diamond_cross",
    "cell": "plus",
    "X_cursor": "pirate",
    "not-allowed": "no-drop forbidden crossed_circle circle 03b6e0fcb3499374a867c041f52298f0",
    "copy": "dnd-copy 1081e37283d90000800003c07f3ef6bf 6407b0e94181790501fd1e167b474872 "
            "b66166c04f8c3109214a4fbd64a50fc8",
    "alias": "link dnd-link 3085a0e285430894940527032f8b26df 640fb0e74195791501fd1ed57b41487f "
             "a2a266d0498c3104214a47bd64ab0fc8",
    "context-menu": "dnd-ask",
    "help": "question_arrow whats_this left_ptr_help d9ce0ab605698f320427677b458ad60b "
            "5c6cd98b3f3ebcb1f9c7f1c204630408",
    "wait": "watch",
    "progress": "left_ptr_watch half-busy 3ecb610c1bf2410f44200f48c40d3599 "
                "00000000000000020006000e7e9ffc3f 08e8e1c95fe2fc01f976f1e063a24ccd",
}


def paint(c, shape, color):
    """Draws a shape on a cairo context, 24 units wide. Outline first, color on top."""
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    color = rgb(color) if isinstance(color, str) else color
    for fill, extra in ((rgb(OUTLINE), 1), (color, 0)):
        for part in shape:
            c.set_source_rgb(*fill)
            c.new_path()
            if part[0] == "dot":                    # x, y, radius, own color
                if len(part) > 4 and not extra:
                    c.set_source_rgb(*rgb(part[4]))
                c.arc(part[1], part[2], part[3] + extra, 0, 2 * PI)
                c.fill()
                continue
            if part[0] == "mouth":                  # x, y, radius, direction, how far open
                _, x, y, r, way, gape = part
                if extra or gape < 0.05:
                    c.arc(x, y, r + extra, 0, 2 * PI)
                else:
                    c.move_to(x - 0.25 * r * math.cos(way), y - 0.25 * r * math.sin(way))
                    c.arc(x, y, r, way + gape, way - gape + 2 * PI)
                c.fill()
                continue
            if part[0] == "arc":                    # x, y, radius, from, to, width
                c.arc(*part[1:6])
                width = part[6] if len(part) > 6 else 2
            else:                                   # points, width
                for x, y in part[1]:
                    c.line_to(x, y)
                width = part[2] if len(part) > 2 else 2
            c.set_line_width(width + 2 * extra)
            c.stroke()


def mix(a, b, t):
    return a + (b - a) * t


def spring(t):
    """Fast start, goes a little past the end and settles."""
    return 1 + 2 * (t - 1) ** 3 + (t - 1) ** 2


def between(shape, color, e, thin, tint):
    """A frame between the plain dot (e = 0) and the shape (e = 1)."""
    centered = any(p[0] == "dot" and p[1:3] == (12, 12) for p in shape)
    width = 2 if centered else mix(6, 2, thin)      # with no dot in the middle, the line itself thins out of it
    frame = []
    for p in shape:
        if p[0] == "dot" and p[1:3] == (12, 12):
            frame.append(dot(mix(3, p[3], e)))
        elif p[0] == "dot":
            frame.append(dot(p[3] * min(1, e), mix(12, p[1], e), mix(12, p[2], e)))
        elif p[0] == "arc":
            r, w = max(p[3] * e, 0.1), 2
            if not centered:                        # the dot opens up into a ring
                outer, inner = mix(3, p[3] + 1, e), (p[3] - 1) * e
                r, w = (outer + inner) / 2, outer - inner
            frame.append(("arc", mix(12, p[1], e), mix(12, p[2], e), r, p[4], p[5], w))
        else:
            frame.append(("line", [(mix(12, x, e), mix(12, y, e)) for x, y in p[1]], width))
    return frame, [mix(x, y, tint) for x, y in zip(rgb(DOT), rgb(color))]


# Every animation is a list of (shape, color, milliseconds).
def opening(name):
    shape, color = SHAPES[name], COLORS.get(name, DOT)
    out = []
    for k in range(1, STEPS):
        t = k / STEPS
        if name == "default":
            out.append(([dot(mix(1.6, 3, 1 - (1 - t) ** 3))], rgb(color), STEP_MS))
        else:
            out.append((*between(shape, color, spring(t), min(1, 1.3 * t), min(1, 1.6 * t)), STEP_MS))
    return out + [(shape, rgb(color), HOLD)]


def closing(name):
    out = []
    for k in range(1, STEPS):
        t = k / STEPS
        e = (1 - t) ** 3
        out.append((*between(SHAPES[name], COLORS.get(name, DOT), e, e, 1 - t), STEP_MS))
    return out + [(SHAPES["default"], rgb(DOT), HOLD)]


def squished(name, s):
    """The shape pulled towards the center. Lines keep their width."""
    out = []
    for p in SHAPES[name]:
        if p[0] == "line":
            out.append(("line", [(mix(12, x, s), mix(12, y, s)) for x, y in p[1]]))
        else:
            out.append((p[0], mix(12, p[1], s), mix(12, p[2], s), p[3] * s, *p[4:]))
    return out, rgb(COLORS.get(name, DOT))


def pressing(name):
    out = [(*squished(name, 1 - (1 - SQUISH) * (1 - (1 - k / PRESS) ** 2)), STEP_MS) for k in range(1, PRESS + 1)]
    return out[:-1] + [(*out[-1][:2], HOLD)]


def releasing(name):
    out = [(*squished(name, SQUISH + (1 - SQUISH) * (1 - (1 - k / RELEASE) ** 3)), STEP_MS)
           for k in range(1, RELEASE + 1)]
    return out[:-1] + [(*out[-1][:2], HOLD)]


def eating(name, k, e=1.0):
    """Frame k of waiting. e = 0 is the plain dot, e = 1 the hungry one."""
    gape = 0.8 * math.sin(PI * (k % CHEW) / CHEW) * e
    s = []
    if name == "wait":                              # walks around the circle
        a = 2 * PI * k / LAP
        for i in range(CRUMBS):
            b = 2 * PI * i / CRUMBS
            ahead = (b - a) % (2 * PI) / (2 * PI)   # 0: being eaten now, 1: just eaten
            size = min(1.0, max(0.0, (0.88 - ahead) / 0.2)) * min(1, e)
            if ahead > 0.03 and size > 0.1:
                s.append(("dot", 12 + 7.2 * math.cos(b), 12 + 7.2 * math.sin(b), 1.1 * size, LINK))
        s.append(("mouth", 12 + 7.2 * e * math.cos(a), 12 + 7.2 * e * math.sin(a), mix(3, 3.4, e), a + PI / 2, gape))
    else:                                           # stays put, the crumbs come to it
        for i in range(3):
            x = (i + 1 - (k % CHEW) / CHEW) * 4.5
            size = min(1.0, (11 - x) / 2.5) * min(1, e)
            if x > 1 and size > 0.1:
                s.append(("dot", 12 + x, 12, 1.1 * size, LINK))
        s.append(("mouth", 12, 12, mix(3, 4, e), 0, gape))
    return s, rgb(DOT)


def waiting(name):
    return [(*eating(name, k), CHEW_MS) for k in range(LAP if name == "wait" else CHEW)]


def waiting_opens(name):
    return [(*eating(name, 0, spring(k / STEPS)), STEP_MS) for k in range(1, STEPS)] + [(*eating(name, 0), CHEW_MS)]


def waiting_closes(name, k):
    return [(*eating(name, k, (1 - t / STEPS) ** 3), STEP_MS) for t in range(1, STEPS)] + \
           [(SHAPES["default"], rgb(DOT), HOLD)]


def xcursor(animation):
    """Packs an animation into the Xcursor file format, in every size."""
    at, toc, body = 16 + 12 * len(SIZES) * len(animation), b"", []
    for size in SIZES:
        for shape, color, ms in animation:
            surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
            c = cairo.Context(surface)
            c.set_antialias(cairo.ANTIALIAS_BEST)
            c.scale(size / 24, size / 24)
            paint(c, shape, color)
            surface.flush()
            image = struct.pack("<9I", 36, 0xFFFD0002, size, 1, size, size, size // 2, size // 2, ms)
            image += bytes(surface.get_data())
            toc += struct.pack("<3I", 0xFFFD0002, size, at)
            at += len(image)
            body.append(image)
    return struct.pack("<4sIII", b"Xcur", 16, 0x10000, len(body)) + toc + b"".join(body)


def write(folder, files, links=()):
    """Builds the folder next to the old one and swaps them, so nobody loads half a theme."""
    new, old = folder + ".new", folder + ".old"
    shutil.rmtree(new, ignore_errors=True)
    os.makedirs(new)
    for name, animation in files.items():
        with open(os.path.join(new, name), "wb") as f:
            f.write(xcursor(animation))
    for name, target in links:
        os.symlink(target, os.path.join(new, name))
    shutil.rmtree(old, ignore_errors=True)
    if os.path.exists(folder):
        os.rename(folder, old)
    os.rename(new, folder)
    shutil.rmtree(old, ignore_errors=True)


def build():
    cursors = {n: opening(n) for n in SHAPES} | {n: waiting(n) for n in WAITING}
    write(os.path.join(THEME, "cursors"), cursors,
          [(name, target) for target, names in ALIASES.items() for name in names.split()])
    with open(os.path.join(THEME, "index.theme"), "w") as f:
        f.write("[Icon Theme]\nName=Rucsor\nComment=The pointer is a dot\nInherits=Adwaita\n")

    frames = {}
    for name in SHAPES:
        if name != "default":
            frames["close-" + name] = closing(name)
        frames["press-" + name] = pressing(name)
        frames["release-" + name] = releasing(name)
    for name in WAITING:
        frames["open-" + name] = waiting_opens(name)
    for i in range(CRUMBS):
        frames[f"close-wait-{i}"] = waiting_closes("wait", i * CHEW)
    frames["close-progress"] = waiting_closes("progress", 2)
    write(FRAMES, frames)


if __name__ == "__main__":
    build()
