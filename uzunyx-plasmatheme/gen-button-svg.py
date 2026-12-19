#!/usr/bin/python3
"""Generate widgets/button.svg for the Uzunyx Plasma theme: Breeze's, with
round frames for the flat buttons (PlasmaComponents ToolButton, the icon
buttons of notifications, the control center, the calendar...).

Breeze draws their hover, pressed and focus frames flush with the button and
with 5 px corners. Uzunyx's popups have 14 px corners, and the notification
popup pulls its header buttons up to the very corner, so Breeze's square
frame stuck out of the curve. Here the frame is a ring with the radius of
everything else (14 px for the button), drawn INSET px inside the button:
an icon button becomes a circle that fits in a 14 px corner, a text button a
pill. Same colours as Breeze (ColorScheme-Highlight; pressed filled at 33 %,
focus with a 33 % halo outside the ring).

Redrawn: toolbutton-{hover,pressed,focus}-{corners,edges,center}, and the
left and right margin hints of hover and pressed (the button's padding:
SIDE_MARGIN, so text clears the curve of the pill). Everything else is
Breeze's. Plasma sizes
each piece by its bounding box, so the empty inset is kept with a nearly
invisible rectangle (like Breeze's own "hint" paths).

Usage: gen-button-svg.py BREEZE_BUTTON.svg OUT.svg
"""
import sys
import xml.etree.ElementTree as ET

SVG_NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG_NS)

R = 14          # button corner radius (the radius of the theme)
INSET = 3       # the ring is drawn this far inside the button
W = 1           # ring width
HALO = 2        # focus halo outside the ring (Breeze's focus outline)
FOCUS_OUT = 2   # Breeze's toolbutton-focus-hint-*-margin: the focus frame is that much bigger
L = 18          # edge length / center size (Breeze's)
SIDE_MARGIN = 7  # left/right content margin (Breeze's 4 put text under the pill's curve)
HIGHLIGHT = "ColorScheme-Highlight"
GHOST = "opacity:0.001;fill:#000000;fill-opacity:0.0039"
PRESSED_FILL = "fill:currentColor;fill-opacity:0.33"
HALO_FILL = "fill:currentColor;fill-opacity:0.33"
RING_FILL = "fill:currentColor"

ORIGIN_X = 1000  # empty area of the drawing for the new pieces
CELL = 40

CORNERS = {"topleft": (-1, -1), "topright": (1, -1), "bottomleft": (-1, 1), "bottomright": (1, 1)}
EDGES = ("top", "bottom", "left", "right")
RING_R = R - INSET  # outer radius of the ring


def quarter(cx, cy, sx, sy, r_out, r_in):
    """Quarter annulus (or disc if r_in == 0) around (cx, cy), bulging
    towards (sx, sy)."""
    sweep = 1 if sx * sy > 0 else 0
    a = (cx + sx * r_out, cy)
    b = (cx, cy + sy * r_out)
    d = f"M {a[0]:g},{a[1]:g} A {r_out:g},{r_out:g} 0 0 {sweep} {b[0]:g},{b[1]:g} "
    if r_in <= 0:
        return d + f"L {cx:g},{cy:g} Z"
    ib = (cx, cy + sy * r_in)
    ia = (cx + sx * r_in, cy)
    return d + f"L {ib[0]:g},{ib[1]:g} A {r_in:g},{r_in:g} 0 0 {1 - sweep} {ia[0]:g},{ia[1]:g} Z"


def band(name, size, start, width):
    """Rectangle of an edge piece (size deep, L long), from `start` to
    `start + width` measured from the outer side."""
    if name == "top":
        return (0, start, L, width)
    if name == "bottom":
        return (0, size - start - width, L, width)
    if name == "left":
        return (start, 0, width, L)
    return (size - start - width, 0, width, L)


def sub(parent, tag, **attrs):
    return ET.SubElement(parent, f"{{{SVG_NS}}}{tag}", {k.replace("_", "-"): str(v) for k, v in attrs.items()})


class Writer:
    def __init__(self, root):
        self.root = root
        self.slot = 0

    def group(self, piece_id):
        x = ORIGIN_X + (self.slot % 8) * CELL
        y = (self.slot // 8) * CELL
        self.slot += 1
        return ET.SubElement(self.root, f"{{{SVG_NS}}}g",
                             {"id": piece_id, "transform": f"translate({x},{y})", "class": HIGHLIGHT})


def rect(g, x, y, w, h, style):
    sub(g, "rect", x=x, y=y, width=w, height=h, style=style)


def draw_state(w, state):
    """state: hover (ring), pressed (ring + fill), focus (ring + halo)."""
    out = FOCUS_OUT if state == "focus" else 0
    inset = INSET + out                 # outer side of the ring, from the piece's outer side
    size = R + out                      # corner piece / edge depth
    prefix = f"toolbutton-{state}"

    for name, (sx, sy) in CORNERS.items():
        g = w.group(f"{prefix}-{name}")
        rect(g, 0, 0, size, size, GHOST)
        cx = size if sx < 0 else 0      # the arc's center: the piece's inner corner
        cy = size if sy < 0 else 0
        if state == "pressed":
            sub(g, "path", d=quarter(cx, cy, sx, sy, RING_R - W, 0), style=PRESSED_FILL)
        if state == "focus":
            sub(g, "path", d=quarter(cx, cy, sx, sy, RING_R + HALO, RING_R), style=HALO_FILL)
        sub(g, "path", d=quarter(cx, cy, sx, sy, RING_R, RING_R - W), style=RING_FILL)

    for name in EDGES:
        g = w.group(f"{prefix}-{name}")
        gw, gh = (L, size) if name in ("top", "bottom") else (size, L)
        rect(g, 0, 0, gw, gh, GHOST)
        if state == "pressed":
            rect(g, *band(name, size, inset + W, size - inset - W), PRESSED_FILL)
        if state == "focus":
            rect(g, *band(name, size, inset - HALO, HALO), HALO_FILL)
        rect(g, *band(name, size, inset, W), RING_FILL)

    g = w.group(f"{prefix}-center")
    rect(g, 0, 0, L, L, PRESSED_FILL if state == "pressed" else GHOST)


def main(src, dst):
    tree = ET.parse(src)
    root = tree.getroot()
    pieces = list(CORNERS) + list(EDGES) + ["center"]
    old = {f"toolbutton-{s}-{p}" for s in ("hover", "pressed", "focus") for p in pieces}
    found = set()
    parents = {child: parent for parent in root.iter() for child in parent}
    for e in list(root.iter()):
        if e.get("id") in old:
            found.add(e.get("id"))
            parents[e].remove(e)
    if found != old:
        sys.exit(f"{src}: missing {sorted(old - found)}")
    for e in root.iter():
        if e.get("id") in {f"toolbutton-{s}-hint-{side}-margin" for s in ("hover", "pressed") for side in ("left", "right")}:
            e.tag = f"{{{SVG_NS}}}rect"
            for k in list(e.attrib):
                if k not in ("id", "style"):
                    del e.attrib[k]
            e.set("x", "1300")
            e.set("y", "0")
            e.set("width", str(SIDE_MARGIN))
            e.set("height", "2")
    w = Writer(root)
    for state in ("hover", "pressed", "focus"):
        draw_state(w, state)
    tree.write(dst, xml_declaration=True, encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
