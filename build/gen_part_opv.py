"""Drawing for the OPV part guide (Gaggia only): the over-pressure valve on top of the pump, drawn cut open, with its
brass end fitting, spring and rubber seal. Same conventions as gen_part_svgs.py: every moving piece carries data-k,
pieces that belong to one version carry data-v (spring = a new 12 bar spring, wash = M3 washers with the 9 bar spring),
and part-guides-data.js moves them step by step.

A diagram, not to scale. What it rests on: the community guides for the Classic Pro (Tom's Coffee Corner, Coffee Kev:
a brass fitting on the valve's end with the return tube on it, a 10 mm spanner, the spring coming out with the fitting,
a rubber seal that stays seated) and the rest of this site (a black valve screwed onto the top of the pump). The inside
(where the seat, the spring and the way to the boiler sit) is drawn to show how it works, not from a drawing of the part.

python3 gen_part_opv.py
"""
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))

# the valve's axis, and the end fitting's hex centre
AY = 146
HX = 294


def g(key, inner, v=None, cls=None, extra=""):
    a = f' data-v="{v}"' if v else ""
    c = f' class="{cls}"' if cls else ""
    return f'<g data-k="{key}"{a}{c}{extra}>{inner}</g>'


def t(x, y, s, cls="cap", anchor=None):
    a = f' text-anchor="{anchor}"' if anchor else ""
    return f'<text class="{cls}" x="{x}" y="{y}"{a}>{s}</text>'


def spring(x0, x1, y0, y1, step=6.0, cls="sprg"):
    """a coil spring seen from the side: a zigzag between two heights"""
    pts, x, up = [f"M{x0},{(y0 + y1) / 2:g}"], x0, True
    while x + step / 2 <= x1 + .01:
        x += step / 2
        pts.append(f"L{x:g},{y0 if up else y1}")
        up = not up
    pts.append(f"L{x1},{(y0 + y1) / 2:g}")
    return f'<path class="{cls}" vector-effect="non-scaling-stroke" d="{"".join(pts)}"/>'


def turn(cx, cy, rx, ry, key, rev=False):
    """a flowing arc with an arrowhead round the fitting being turned (rev: the other way)"""
    if not rev:
        d = f"M{cx - rx},{cy} A{rx},{ry} 0 1,1 {cx},{cy + ry}"
        head = f"M{cx},{cy + ry} l7,-4 M{cx},{cy + ry} l7,5"
    else:
        d = f"M{cx + rx},{cy} A{rx},{ry} 0 1,0 {cx},{cy + ry}"
        head = f"M{cx},{cy + ry} l-7,-4 M{cx},{cy + ry} l-7,5"
    return f'<g data-loop="{key}" class="turn"><path class="turnarc" d="{d}"/><path class="turnhd" d="{head}"/></g>'


def polar(cx, cy, r, deg):
    a = math.radians(deg)
    return cx + r * math.cos(a), cy + r * math.sin(a)


def drips(key, xs, y):
    return (f'<g data-k="{key}" data-loop="{key}" class="drips">'
            + ''.join(f'<path class="drop{" d2" if i else ""}" d="M{x},{y} q4,7 0,10 q-4,-3 0,-10"/>' for i, x in enumerate(xs)) + '</g>')


def main():
    s = ['<svg id="pg-opv" viewBox="0 0 480 330" role="img" aria-labelledby="pg-opv-t"><title id="pg-opv-t">The over-pressure valve '
         'on top of the pump, drawn cut open: water comes up from the pump and goes on to the boiler; a spring holds a rubber seal '
         'against the valve\'s seat, and a brass end fitting holds the spring in, with the return tube to the water tank on it. The '
         'fitting unscrews to swap the spring, or to add washers behind it. A diagram, not to scale.</title>']
    # the line on to the boiler, and the pump with its outlet up into the valve
    s.append(f'<path class="ptfeL" d="M152,{AY} H40"/>' + t(40, AY - 12, "to the boiler", "cap"))
    s.append('<rect class="pumpb" x="96" y="212" width="136" height="78" rx="8"/>' + t(164, 255, "pump", "lbl", "middle"))
    s.append('<rect class="brass" x="157" y="172" width="14" height="42" rx="2"/><rect class="water" x="162" y="172" width="4" height="42"/>')
    # the valve's body, cut open: inlet from below, the way to the boiler on the left, the seat, the spring's bore
    s.append(f'<rect class="opvb" x="150" y="{AY - 28}" width="130" height="56" rx="4"/><rect class="hatch" x="150" y="{AY - 28}" width="130" height="56" rx="4"/>')
    for x, y, w, h in ((170, AY - 12, 98, 24), (158, AY - 6, 14, 12), (160, AY + 4, 8, 24), (150, AY - 4, 10, 8)):
        s.append(f'<rect class="bore" x="{x}" y="{y}" width="{w}" height="{h}"/><rect class="water" x="{x}" y="{y}" width="{w}" height="{h}"/>')
    s.append(t(240, AY - 42, "OPV, cut open", "lbl", "middle"))
    # the rubber seal on its seat (it stays in the valve)
    s.append(f'<rect class="ins-k" x="172" y="{AY - 9}" width="16" height="18" rx="4"/>')
    s.append(g("plgT", f'<path class="dimln" d="M180,{AY - 12} V{AY - 50}"/>' + t(180, AY - 72, "rubber seal:", "cap", "middle")
               + t(180, AY - 58, "it usually stays in the valve", "cap", "middle")))
    # the 9 bar spring, the new 12 bar one and the washers
    s.append(g("s9", spring(188, 268, AY - 8, AY + 8)))
    s.append(g("s9T", t(228, AY + 46, "9 bar spring", "lbl", "middle")))
    s.append(g("s12", spring(188, 268, AY - 9, AY + 9, 5.2, "sprg2"), "spring"))
    s.append(g("s12T", t(228, AY + 46, "12 bar spring", "lbl acct", "middle"), "spring"))
    # 4 washers, drawn where they end up once the fitting is home: between the spring and the fitting (this drawing's reading)
    s.append(g("wsh", ''.join(f'<rect class="wshr" x="{259.6 + i * 2.2:.1f}" y="{AY - 10}" width="1.8" height="20" rx=".6"/>' for i in range(4)), "wash"))
    s.append(g("wshT", f'<path class="dimln acc" d="M263.8,{AY - 14} V{AY - 48}"/>' + t(263.8, AY - 54, "washers", "lbl acct", "middle")
               + t(263.8, AY - 70, "4 × 0.5 mm, or 3 × 0.8 mm", "cap", "middle"), "wash"))
    # the end fitting: its threaded stem in the valve, the hex outside, the barb with a stub of the return tube on it
    nut = (f'<rect class="brass" x="268" y="{AY - 10}" width="14" height="20"/><path class="thr" d="M271,{AY - 10} v20 M275,{AY - 10} v20 M279,{AY - 10} v20"/>'
           f'<rect class="brass" x="282" y="{AY - 22}" width="24" height="44" rx="2"/><path class="facet" d="M282,{AY - 10} H306 M282,{AY + 10} H306"/>'
           f'<path class="brass" d="M306,{AY - 6} L330,{AY - 4} L330,{AY + 4} L306,{AY + 6} Z"/><rect class="bore" x="280" y="{AY - 2}" width="50" height="4"/>'
           f'<path class="ptfeL" d="M322,{AY} H350"/>')
    s.append(g("nut", nut))
    s.append(g("nutT", f'<path class="dimln" d="M{HX},{AY + 24} V{AY + 54}"/>' + t(HX, AY + 66, "end fitting", "lbl", "middle")))
    # the return tube, down into the water tank; its end comes out over a cup while the valve is open
    s.append(g("tube", f'<path class="ptfeL" d="M322,{AY} H352 C372,{AY} 382,{AY - 12} 382,{AY - 32} V66 C382,50 390,42 406,42 H436 C450,42 456,50 456,62 V80"/>'))
    s.append(g("tubeT", t(474, 26, "return tube, down into the tank", "cap", "end")))
    s.append(g("cup", '<path class="water" d="M443.4,112 L445.8,130 H466.2 L468.6,112 Z"/><path class="cupl" d="M440,92 L444,130 H468 L472,92"/>'))
    s.append(g("cupT", t(474, 26, "its end out of the tank, over a cup", "cap", "end")))
    s.append(drips("drain", (456, 452), 82))
    # a towel under the valve, and what runs out of it when it opens
    s.append(g("towel", '<rect class="towel" x="250" y="236" width="120" height="12" rx="3"/><path class="towell" d="M260,242 H360"/>'
               + t(378, 246, "towel", "cap")))
    s.append(drips("drip", (288, 298), AY + 30))
    # the spanner on the fitting's hex, and which way it turns
    s.append(g("spn", f'<g transform="translate({HX} {AY + 40}) rotate(-90) scale(1.5)"><path class="spn" d="M-22,6 L10,-6 A9,9 0 1,1 16,4 L10,0 L6,4 L10,9 '
               f'A9,9 0 0,1 2,6 L-20,14 Z"/></g>' + t(328, AY + 74, "10 mm", "lbl")))
    s.append(turn(HX, AY, 26, 34, "undo", rev=True))
    s.append(turn(HX, AY, 26, 34, "tight"))
    s.append(g("loose", t(372, 96, "anticlockwise", "cap", "middle")))
    s.append(g("snug", t(372, 96, "hand tight, then snug", "cap", "middle")))
    # where the OPV is
    s.append(g("ring", f'<rect class="magring" x="140" y="{AY - 34}" width="200" height="68" rx="14"/>'))
    # the test: a gauge on a blank basket
    gx, gy, gr = 84, 56, 40
    face = [f'<circle class="gface" cx="{gx}" cy="{gy}" r="{gr}"/>']
    a10, a12 = 135 + 270 * 10.5 / 16, 135 + 270 * 13 / 16
    (bx0, by0), (bx1, by1) = polar(gx, gy, gr - 7, a10), polar(gx, gy, gr - 7, a12)
    face.append(f'<path class="gband" d="M{bx0:.1f},{by0:.1f} A{gr - 7},{gr - 7} 0 0,1 {bx1:.1f},{by1:.1f}"/>')
    for b in range(0, 17, 2):
        (x0, y0), (x1, y1) = polar(gx, gy, gr - 3, 135 + 270 * b / 16), polar(gx, gy, gr - (9 if b % 4 == 0 else 6), 135 + 270 * b / 16)
        face.append(f'<path class="gtick" d="M{x0:.1f},{y0:.1f} L{x1:.1f},{y1:.1f}"/>')
    for b in (0, 8, 16):
        x, y = polar(gx, gy, gr - 17, 135 + 270 * b / 16)
        face.append(t(f"{x:.1f}", f"{y + 4:.1f}", str(b), "gnum", "middle"))
    nx, ny = polar(gx, gy, gr - 12, 135)
    face.append(f'<g data-k="ndl" data-box="view" data-origin="{gx}px {gy}px"><path class="needle" d="M{gx},{gy} L{nx:.1f},{ny:.1f}"/></g>')
    face.append(f'<circle class="screw" cx="{gx}" cy="{gy}" r="3.5"/>')
    face.append(t(gx, gy + 24, "bar", "gnum", "middle"))
    s.append(g("gauge", ''.join(face) + t(gx + gr + 10, gy - 10, "blank basket in,", "cap") + t(gx + gr + 10, gy + 4, "passes at 10.5 to 13", "cap")
               + f'<text class="lbl" data-k="gv" x="{gx + gr + 10}" y="{gy + 24}">0 bar</text>'))
    s.append(g("ok", '<circle class="okc" cx="440" cy="250" r="16"/><path class="okt" d="M432,250 l6,6 l10,-12"/>'))
    s.append(t(20, 304, "A diagram, not to scale, cut open to show how it works.")
             + t(20, 319, "The inside is this site's sketch, not a drawing of the part."))
    s.append('</svg>')
    open(os.path.join(HERE, "part-opv.svg.html"), "w").write("".join(s) + "\n")


if __name__ == "__main__":
    main()
