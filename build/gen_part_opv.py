"""Drawing for the OPV part guide (Gaggia only): the over-pressure valve on the pump's outlet, drawn cut open, with its
end fitting, spring and plunger. Same conventions as gen_part_svgs.py: every moving piece carries data-k, pieces that
belong to one version carry data-v (spring = a new 12 bar spring, wash = M3 washers behind the 9 bar spring), and
part-guides-data.js moves them step by step. A diagram, not to scale: the valve's inside follows the community guides'
description (a rubber-tipped plunger, the spring, an end fitting with the return tube on it), not a drawing of the part.

python3 gen_part_opv.py
"""
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))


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
    return f'<path class="{cls}" d="{"".join(pts)}"/>'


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


def main():
    s = ['<svg id="pg-opv" viewBox="0 0 480 330" role="img" aria-labelledby="pg-opv-t"><title id="pg-opv-t">The over-pressure valve on the '
         'pump\'s outlet, drawn cut open: a plunger with a rubber tip against its seat, the spring behind it, and an end fitting that '
         'holds the spring in, with the return tube to the water tank on it. The fitting unscrews to swap the spring, or to add washers '
         'behind it. A diagram, not to scale.</title>']
    # the pump and its outlet
    s.append('<rect class="pumpb" x="16" y="150" width="128" height="92" rx="8"/>' + t(80, 201, "pump", "lbl", "middle"))
    s.append('<rect class="brass" x="142" y="186" width="30" height="20" rx="2"/>')
    # the valve's body, cut open
    s.append('<rect class="brass" x="170" y="168" width="130" height="56" rx="4"/><rect class="hatch" x="170" y="168" width="130" height="56" rx="4"/>')
    s.append('<rect class="bore" x="184" y="184" width="104" height="24"/><rect class="bore" x="166" y="193" width="20" height="6"/>'
             '<rect class="water" x="184" y="184" width="104" height="24"/><rect class="water" x="142" y="193" width="44" height="6"/>')
    s.append(t(235, 160, "OPV, cut open", "lbl", "middle"))
    # the plunger with its rubber tip, against the seat
    s.append(g("plg", '<rect class="steel" x="189" y="187" width="22" height="18" rx="2"/><rect class="ins-k" x="184" y="189" width="7" height="14" rx="2"/>'))
    s.append(g("plgT", '<path class="dimln" d="M196,212 V244"/>' + t(196, 258, "plunger with a rubber tip:", "cap", "middle")
               + t(196, 272, "it stays in the valve", "cap", "middle")))
    # the 9 bar spring, the new 12 bar one and the washers
    s.append(g("s9", spring(211, 289, 188, 204)))
    s.append(g("s9T", t(250, 232, "9 bar spring", "lbl", "middle")))
    s.append(g("s12", spring(211, 289, 187, 205, 5.2, "sprg2"), "spring"))
    s.append(g("s12T", t(250, 232, "12 bar spring", "lbl acct", "middle"), "spring"))
    s.append(g("wsh", ''.join(f'<rect class="wshr" x="{283 + i * 2.2:g}" y="186" width="1.8" height="20" rx=".6"/>' for i in range(4))
               + '<path class="dimln acc" d="M287,182 V170"/>' + t(287, 165, "washers", "lbl acct", "middle"), "wash"))
    s.append(g("wshT", t(250, 232, "4 × 0.5 mm, or 3 × 0.8 mm", "cap", "middle"), "wash"))
    # the end fitting: its threaded stem in the valve, the hex outside, the barb for the return tube
    nut = ('<rect class="brass" x="288" y="186" width="14" height="20"/><path class="thr" d="M291,186 v20 M295,186 v20 M299,186 v20"/>'
           '<rect class="brass" x="302" y="174" width="24" height="44" rx="2"/><path class="facet" d="M302,186 H326 M302,206 H326"/>'
           '<path class="brass" d="M326,190 L350,192 L350,200 L326,202 Z"/><rect class="bore" x="300" y="194" width="50" height="4"/>')
    s.append(g("nut", nut))
    s.append(g("nutT", t(314, 236, "end fitting", "lbl", "middle")))
    # the return tube, back to the water tank
    s.append(g("tube", '<path class="ptfeL" d="M342,196 H372 C392,196 402,184 402,164 V70 C402,52 412,44 430,44 H462"/>'))
    s.append(g("tubeT", t(462, 32, "return tube, to the tank", "cap", "end")))
    # a towel under it, and what runs out when it opens
    s.append(g("towel", '<rect class="towel" x="280" y="282" width="110" height="12" rx="3"/><path class="towell" d="M290,288 H380"/>'
               + t(400, 292, "towel", "cap")))
    s.append('<g data-k="drip" data-loop="drip" class="drips"><path class="drop" d="M308,226 q4,7 0,10 q-4,-3 0,-10"/>'
             '<path class="drop d2" d="M318,226 q4,7 0,10 q-4,-3 0,-10"/></g>')
    # the spanner on the fitting's hex, and which way it turns
    s.append(g("spn", '<g transform="translate(314 236) rotate(-90) scale(1.5)"><path class="spn" d="M-22,6 L10,-6 A9,9 0 1,1 16,4 L10,0 L6,4 L10,9 '
               'A9,9 0 0,1 2,6 L-20,14 Z"/></g>' + t(346, 268, "10 mm", "lbl")))
    s.append(turn(314, 196, 26, 34, "undo", rev=True))
    s.append(turn(314, 196, 26, 34, "tight"))
    s.append(g("loose", t(352, 152, "anticlockwise", "cap", "middle")))
    s.append(g("snug", t(352, 152, "hand tight, then snug", "cap", "middle")))
    # where the OPV is
    s.append(g("ring", '<rect class="magring" x="160" y="158" width="200" height="76" rx="14"/>'))
    # the test: a gauge on a blank basket
    gx, gy, gr = 84, 74, 40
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
    s.append(g("gauge", ''.join(face) + t(gx + gr + 10, gy - 6, "blank basket in,", "cap") + t(gx + gr + 10, gy + 8, "passes at 10.5 to 13", "cap")
               + f'<text class="lbl" data-k="gv" x="{gx + gr + 10}" y="{gy + 28}">0 bar</text>'))
    s.append(g("ok", '<circle class="okc" cx="440" cy="250" r="16"/><path class="okt" d="M432,250 l6,6 l10,-12"/>'))
    s.append(t(20, 304, "A diagram, not to scale: the valve is drawn cut open,") + t(20, 319, "as the community guides describe it, not from a drawing of the part."))
    s.append('</svg>')
    open(os.path.join(HERE, "part-opv.svg.html"), "w").write("".join(s) + "\n")


if __name__ == "__main__":
    main()
