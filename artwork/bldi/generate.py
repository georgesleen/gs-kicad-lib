"""Generate the BLDI logo footprints: the name and a step response on a scope screen."""

import math
import sys
import tempfile
import uuid
from pathlib import Path

import pcbnew

UUID_NS = uuid.uuid5(uuid.NAMESPACE_DNS, "gs-kicad-lib.bldi")
FONT = "Track"

# All dimensions are in millimetres, with the origin at the center and y down.
HALF_WIDTH = 8.8
HALF_HEIGHT = 6.5
CORNER_RADIUS = 1.8
FRAME_WIDTH = 0.4
NAME_SIZE = 4.8
NAME_Y = -2.1
STEP_X = -5.7
LOW_Y = 4.75
HIGH_Y = 2.75
DECAY = 2.4
PERIOD = 2.6
GRID_PITCH = 1.3
GRID_COLUMNS = range(-6, 7)
GRID_ROWS = range(1, 5)
GRID_DOT_RADIUS = 0.15
KEEPOUT_MARGIN = 0.3

TEXT_BOARD = f"""(kicad_pcb (version 20241229) (generator "bldi_logo")
  (layers (0 "F.Cu" signal) (2 "B.Cu" signal) (5 "F.SilkS" user))
  (gr_text "BLDI" (at 0 0) (layer "F.SilkS")
    (effects (font (face "{FONT}") (size {NAME_SIZE} {NAME_SIZE}) (bold yes)))))
"""


def point(x, y):
    """Return a KiCad point."""
    return pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))


def polygon(points):
    """Return the area inside a list of points."""
    area = pcbnew.SHAPE_POLY_SET()
    area.NewOutline()
    for x, y in points:
        area.Append(point(x, y))
    return area


def circle(x, y, radius):
    """Return a disc."""
    angles = [math.radians(6 * k) for k in range(60)]
    return polygon([(x + radius * math.cos(a), y + radius * math.sin(a)) for a in angles])


def union(areas):
    """Return the sum of the areas."""
    total = pcbnew.SHAPE_POLY_SET()
    for area in areas:
        total.BooleanAdd(area)
    return total


def difference(area, *holes):
    """Return the area without the holes."""
    rest = pcbnew.SHAPE_POLY_SET(area)
    for hole in holes:
        rest.BooleanSubtract(hole)
    return rest


def screen(inset=0.0):
    """Return the rounded screen, made smaller by the inset on each side."""
    radius = CORNER_RADIUS - inset
    x, y = HALF_WIDTH - CORNER_RADIUS, HALF_HEIGHT - CORNER_RADIUS
    points = []
    for center_x, center_y, start in ((x, -y, -90), (x, y, 0), (-x, y, 90), (-x, -y, 180)):
        for k in range(16):
            angle = math.radians(start + 6 * k)
            points.append((center_x + radius * math.cos(angle), center_y + radius * math.sin(angle)))
    return polygon(points)


def response(x):
    """Return the y coordinate of the trace center at x."""
    t = x - STEP_X
    if t <= 0:
        return LOW_Y
    ringing = math.exp(-t / DECAY) * math.cos(2 * math.pi * t / PERIOD)
    return LOW_Y + (HIGH_Y - LOW_Y) * (1 - ringing)


def trace_points(end):
    """Return the center line of the trace from -end to end."""
    count = round(2 * end / 0.05)
    xs = [-end + 2 * end * k / count for k in range(count + 1)]
    return [(x, response(x)) for x in xs]


def stroke(points, width):
    """Return the area of a line with round ends."""
    segments = []
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        angle = math.atan2(y1 - y0, x1 - x0)
        capsule = [
            (x + width / 2 * math.cos(a), y + width / 2 * math.sin(a))
            for x, y, start in ((x1, y1, angle - math.pi / 2), (x0, y0, angle + math.pi / 2))
            for a in (start + math.pi * k / 12 for k in range(13))
        ]
        segments.append(polygon(capsule))
    return union(segments)


def name():
    """Return the letters, centered above the trace."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder, "text.kicad_pcb")
        path.write_text(TEXT_BOARD)
        board = pcbnew.LoadBoard(str(path))
    text = next(iter(board.GetDrawings()))
    if text.GetFontName() != FONT:
        raise SystemExit(f"install the font {FONT}")
    letters = pcbnew.SHAPE_POLY_SET()
    text.TransformTextToPolySet(letters, 0, pcbnew.FromMM(0.005), pcbnew.ERROR_INSIDE)
    letters.Simplify()
    letters.Move(point(0, NAME_Y) - letters.BBox().Centre())
    return letters


def grid(clearance):
    """Return the grid dots whose centers keep the clearance to the trace."""
    line = trace_points(HALF_WIDTH)
    centers = [(GRID_PITCH * i, GRID_PITCH * j) for i in GRID_COLUMNS for j in GRID_ROWS]
    return union(
        circle(x, y, GRID_DOT_RADIUS)
        for x, y in centers
        if min(math.dist((x, y), p) for p in line) > clearance
    )


def solid():
    """Return the ink, the mask opening and the keepout of the white screen."""
    line = trace_points(HALF_WIDTH + 0.5)
    ink = difference(screen(), name(), grid(0.85), stroke(line, 0.9))
    opening = stroke(line, 0.55)
    opening.BooleanIntersection(screen())
    keepout = stroke(trace_points(HALF_WIDTH), 0.55 + 2 * KEEPOUT_MARGIN)
    return ink, opening, keepout


def outline():
    """Return the ink, the mask opening and the keepout of the open screen."""
    line = trace_points(HALF_WIDTH - 1.2)
    ink = union([difference(screen(), screen(FRAME_WIDTH)), name(), grid(0.75)])
    return ink, stroke(line, 0.6), stroke(line, 0.6 + 2 * KEEPOUT_MARGIN)


VARIANTS = {
    "BLDI_Logo": ("BLDI logo, white screen, gold trace, 17.6mm", solid),
    "BLDI_Logo_Outline": ("BLDI logo, open screen, gold trace, 17.6mm", outline),
}


def outlines(area):
    """Return the points of each part of the area, with its holes joined to the edge."""
    area = pcbnew.SHAPE_POLY_SET(area)
    area.Fracture()
    for k in range(area.OutlineCount()):
        chain = area.Outline(k)
        corners = [chain.CPoint(n) for n in range(chain.PointCount())]
        yield " ".join(f"(xy {pcbnew.ToMM(p.x):.4f} {pcbnew.ToMM(p.y):.4f})" for p in corners)


def footprint(name_, description, areas):
    """Return the text of a footprint file."""
    ink, opening, keepout = areas
    count = iter(range(1, 10000))

    def identifier():
        return uuid.uuid5(UUID_NS, f"{name_}:{next(count)}")

    out = f"""(footprint "{name_}"
\t(version 20260206)
\t(generator "bldi_logo")
\t(generator_version "10.0")
\t(layer "F.Cu")
\t(descr "{description}")
"""
    margin = HALF_HEIGHT + 1
    for key, value, y, layer in (
        ("Reference", "REF**", -margin, "F.SilkS"),
        ("Value", name_, margin, "F.Fab"),
        ("Datasheet", "", 0, "F.Fab"),
        ("Description", description, 0, "F.Fab"),
    ):
        out += f"""\t(property "{key}" "{value}"
\t\t(at 0 {y:g} 0)
\t\t(unlocked yes)
\t\t(layer "{layer}")
\t\t(hide yes)
\t\t(uuid "{identifier()}")
\t\t(effects (font (size 1 1) (thickness 0.15)))
\t)
"""
    out += "\t(attr exclude_from_pos_files exclude_from_bom)\n"
    for layer, area in (("F.SilkS", ink), ("F.Mask", opening)):
        for points in outlines(area):
            out += f"""\t(fp_poly
\t\t(pts {points})
\t\t(stroke (width 0) (type solid))
\t\t(fill yes)
\t\t(layer "{layer}")
\t\t(uuid "{identifier()}")
\t)
"""
    for points in outlines(keepout):
        out += f"""\t(zone
\t\t(layer "F.Cu")
\t\t(uuid "{identifier()}")
\t\t(name "logo_keepout")
\t\t(hatch edge 0.5)
\t\t(connect_pads (clearance 0))
\t\t(min_thickness 0.25)
\t\t(keepout
\t\t\t(tracks not_allowed)
\t\t\t(vias not_allowed)
\t\t\t(pads allowed)
\t\t\t(copperpour allowed)
\t\t\t(footprints allowed)
\t\t)
\t\t(polygon (pts {points}))
\t)
"""
    return out + "\t(embedded_fonts no)\n)\n"


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: generate.py <footprint directory>")
    for variant, (text_, build) in VARIANTS.items():
        Path(sys.argv[1], f"{variant}.kicad_mod").write_text(footprint(variant, text_, build()))
