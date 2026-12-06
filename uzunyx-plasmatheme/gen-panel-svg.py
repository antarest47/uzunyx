#!/usr/bin/python3
"""Generate panel-background.svg and dialogs/background.svg for the Uzunyx
Plasma theme (the same drawing in Breeze: the popups get the panel's outline).

Starts from one of Breeze's panel-background.svg variants (widgets/, and
opaque/, translucent/ and solid/, picked by the panel's opacity setting) and
redraws the frame with 14 px round corners, the radius of the windows
(decoration uzunyx and uzunyx-outline; Breeze's are 6 px), with a 1 px
outline along the outer edge: the text colour at 25 %, like the outline of
the windows (white with a dark scheme).

Redrawn: the frame pieces (topleft … bottomright, top, bottom, left, right),
their mask (mask-*, used for the blur behind the panel) and the shadow
pieces (shadow-*, which have to wrap the bigger corners). The fill keeps
Breeze's style for each variant (its opacity). Everything else (center,
margin hints, shadow hints, thick-* pieces) is Breeze's.

Plasma renders each piece by its id and sizes it by its bounding box, so the
new pieces go, untransformed, to an empty area of the drawing. They must
stay inside their box: anything sticking out (like the caps of a stroke)
stretches the piece and leaves seams.

Usage: gen-panel-svg.py BREEZE_PANEL_BACKGROUND.svg OUT.svg
"""
import sys
import xml.etree.ElementTree as ET

SVG_NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG_NS)

OUTLINE_OPACITY = 0.25
TEXT = "ColorScheme-Text"
BACKGROUND = "ColorScheme-Background"

R = 14       # corner radius = border depth of the pieces
L = 32       # edge length
W = 1        # outline width
S = 10       # shadow size (Breeze's; its shadow-hint-* stay as they are)
# Breeze's shadow, from the frame's edge outwards (its shadow-side gradient).
SHADOW_STOPS = [(0, 0.2), (1 / 3, 0.1), (0.5, 0.05), (7 / 12, 0.025), (1, 0)]
# Breeze keeps the area of a shadow piece under the frame almost invisible
# but not empty (an empty one would have no bounding box).
GHOST = "opacity:0.001;fill:#000000;fill-opacity:0.0039"

ORIGIN_X = 1000  # empty area of the drawing for the new pieces
CELL = 64

CORNERS = {  # name: (sx, sy), the direction the corner bulges towards
    "topleft": (-1, -1),
    "topright": (1, -1),
    "bottomleft": (-1, 1),
    "bottomright": (1, 1),
}
EDGES = ("top", "bottom", "left", "right")


def corner_center(sx, sy, size):
    """Where the arc's center falls in a size x size corner piece."""
    return (size if sx < 0 else 0, size if sy < 0 else 0)


def arc_path(cx, cy, sx, sy, r):
    """Quarter circle of radius r around (cx, cy), from its horizontal end to
    its vertical end, bulging towards (cx + sx*r, cy + sy*r)."""
    a = (cx + sx * r, cy)
    b = (cx, cy + sy * r)
    sweep = 1 if sx * sy > 0 else 0
    return a, f"A {r:g},{r:g} 0 0 {sweep} {b[0]:g},{b[1]:g}", b


def corner_fill(sx, sy):
    cx, cy = corner_center(sx, sy, R)
    a, arc, _ = arc_path(cx, cy, sx, sy, R)
    return f"M {cx:g},{cy:g} L {a[0]:g},{a[1]:g} {arc} Z"


def corner_ring(sx, sy):
    cx, cy = corner_center(sx, sy, R)
    a, outer, _ = arc_path(cx, cy, sx, sy, R)
    ia, _, ib = arc_path(cx, cy, sx, sy, R - W)
    # Inner arc walked backwards: from its vertical end to its horizontal one.
    sweep = 0 if sx * sy > 0 else 1
    inner = f"A {R - W:g},{R - W:g} 0 0 {sweep} {ia[0]:g},{ia[1]:g}"
    return f"M {a[0]:g},{a[1]:g} {outer} L {ib[0]:g},{ib[1]:g} {inner} Z"


def edge_size(name):
    return (L, R) if name in ("top", "bottom") else (R, L)


def edge_outline(name):
    return {
        "top": f"M 0,0 H {L} V {W} H 0 Z",
        "bottom": f"M 0,{R - W} H {L} V {R} H 0 Z",
        "left": f"M 0,0 H {W} V {L} H 0 Z",
        "right": f"M {R - W},0 H {R} V {L} H {R - W} Z",
    }[name]


class Writer:
    def __init__(self, root):
        self.root = root
        self.slot = 0
        self.defs = root.find(f"{{{SVG_NS}}}defs")
        if self.defs is None:
            self.defs = ET.SubElement(root, f"{{{SVG_NS}}}defs")

    def place(self):
        """Top-left corner of the next free cell."""
        x = ORIGIN_X + (self.slot % 8) * CELL
        y = (self.slot // 8) * CELL
        self.slot += 1
        return x, y

    def group(self, piece_id):
        x, y = self.place()
        return ET.SubElement(self.root, f"{{{SVG_NS}}}g", {"id": piece_id, "transform": f"translate({x},{y})"})


def sub(parent, tag, **attrs):
    return ET.SubElement(parent, f"{{{SVG_NS}}}{tag}", {k.replace("_", "-"): str(v) for k, v in attrs.items()})


def remove_ids(root, ids):
    """Drop the elements with these ids (and their gradients stay, unused)."""
    parents = {child: parent for parent in root.iter() for child in parent}
    styles = {}
    for e in list(root.iter()):
        if e.get("id") in ids:
            if e.get("id") in CORNERS or e.get("id") in EDGES:
                for child in e.iter():
                    if child.get("class") == BACKGROUND:
                        styles.setdefault(e.get("id"), child.get("style", "fill:currentColor"))
            parents[e].remove(e)
    return styles


def background_style(style):
    """Breeze's fill style for the frame, as currentColor with its opacity."""
    keep = [p for p in style.split(";") if p.strip().split(":")[0] in ("opacity", "fill-opacity")]
    return ";".join(["fill:currentColor"] + keep)


def shadow_gradient(w, gid, x1, y1, x2, y2):
    """In the piece's own coordinates (userSpaceOnUse is the group's space)."""
    g = sub(w.defs, "linearGradient", id=gid, gradientUnits="userSpaceOnUse", x1=x1, y1=y1, x2=x2, y2=y2)
    for offset, opacity in SHADOW_STOPS:
        sub(g, "stop", offset=f"{offset:g}", style=f"stop-color:#000;stop-opacity:{opacity:g}")
    return f"url(#{gid})"


def shadow_radial(w, gid, cx, cy):
    g = sub(w.defs, "radialGradient", id=gid, gradientUnits="userSpaceOnUse", cx=cx, cy=cy, r=R + S)
    inner = R / (R + S)
    sub(g, "stop", offset="0", style="stop-color:#000;stop-opacity:0")
    for offset, opacity in SHADOW_STOPS:
        sub(g, "stop", offset=f"{inner + offset * (1 - inner):g}", style=f"stop-color:#000;stop-opacity:{opacity:g}")
    return f"url(#{gid})"


def main(src, dst):
    tree = ET.parse(src)
    root = tree.getroot()
    ids = {e.get("id") for e in root.iter()}
    for piece in list(CORNERS) + list(EDGES):
        if piece not in ids:
            sys.exit(f"{src}: no {piece}")
    has_mask = "mask-topleft" in ids
    has_shadow = "shadow-topleft" in ids

    old = set(CORNERS) | set(EDGES)
    if has_mask:
        old |= {f"mask-{p}" for p in list(CORNERS) + list(EDGES)}
    if has_shadow:
        old |= {f"shadow-{p}" for p in list(CORNERS) + list(EDGES)}
    styles = remove_ids(root, old)
    style = background_style(styles.get("top", "fill:currentColor"))
    outline = f"fill:currentColor;stroke:none;opacity:{OUTLINE_OPACITY}"
    w = Writer(root)

    for name, (sx, sy) in CORNERS.items():
        g = w.group(name)
        sub(g, "path", d=corner_fill(sx, sy), style=style, **{"class": BACKGROUND})
        sub(g, "path", d=corner_ring(sx, sy), style=outline, **{"class": TEXT})
    for name in EDGES:
        g = w.group(name)
        width, height = edge_size(name)
        sub(g, "rect", x=0, y=0, width=width, height=height, style=style, **{"class": BACKGROUND})
        sub(g, "path", d=edge_outline(name), style=outline, **{"class": TEXT})

    if has_mask:
        for name, (sx, sy) in CORNERS.items():
            sub(w.group(f"mask-{name}"), "path", d=corner_fill(sx, sy))
        for name in EDGES:
            width, height = edge_size(name)
            sub(w.group(f"mask-{name}"), "rect", x=0, y=0, width=width, height=height)

    if has_shadow:
        n = R + S
        for name, (sx, sy) in CORNERS.items():
            x, y = w.place()
            g = ET.SubElement(root, f"{{{SVG_NS}}}g", {"id": f"shadow-{name}", "transform": f"translate({x},{y})"})
            # The frame's corner (R x R) sits on the inner side of the piece,
            # and its arc's center on the piece's inner edge.
            cx, cy = (n if sx < 0 else 0, n if sy < 0 else 0)
            ox, oy = (S if sx < 0 else 0, S if sy < 0 else 0)
            fill = shadow_radial(w, f"uzunyx-shadow-{name}", cx, cy)
            sub(g, "rect", x=ox, y=oy, width=R, height=R, style=GHOST)
            sub(g, "rect", x=0, y=0, width=n, height=n, style=f"fill:{fill}")
        for name in EDGES:
            x, y = w.place()
            g = ET.SubElement(root, f"{{{SVG_NS}}}g", {"id": f"shadow-{name}", "transform": f"translate({x},{y})"})
            if name == "top":
                sub(g, "rect", x=0, y=S, width=L, height=R, style=GHOST)
                fill = shadow_gradient(w, "uzunyx-shadow-top", 0, S, 0, 0)
                sub(g, "rect", x=0, y=0, width=L, height=S, style=f"fill:{fill}")
            elif name == "bottom":
                sub(g, "rect", x=0, y=0, width=L, height=R, style=GHOST)
                fill = shadow_gradient(w, "uzunyx-shadow-bottom", 0, R, 0, R + S)
                sub(g, "rect", x=0, y=R, width=L, height=S, style=f"fill:{fill}")
            elif name == "left":
                sub(g, "rect", x=S, y=0, width=R, height=L, style=GHOST)
                fill = shadow_gradient(w, "uzunyx-shadow-left", S, 0, 0, 0)
                sub(g, "rect", x=0, y=0, width=S, height=L, style=f"fill:{fill}")
            else:
                sub(g, "rect", x=0, y=0, width=R, height=L, style=GHOST)
                fill = shadow_gradient(w, "uzunyx-shadow-right", R, 0, R + S, 0)
                sub(g, "rect", x=R, y=0, width=S, height=L, style=f"fill:{fill}")

    tree.write(dst, xml_declaration=True, encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
