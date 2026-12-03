"""Drawing for the pump thermal fuse part guide (Gaggia only). Same conventions as gen_part_svgs.py: every moving
piece carries data-k, pieces that belong to one version carry data-v (keep = keep the stock fuse, new = fit a new
one), and part-guides-data.js moves them step by step. A diagram, not to scale: the pump's spades are drawn on the
coil's end for clarity, not from a photo. Drawn for Plug-and-Play wiring on the Pro family (P2a, P2b, N1a, P1a).

python3 gen_part_pf.py
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def g(key, inner, v=None, cls=None):
    a = f' data-v="{v}"' if v else ""
    c = f' class="{cls}"' if cls else ""
    return f'<g data-k="{key}"{a}{c}>{inner}</g>'


def t(x, y, s, cls="cap", anchor=None):
    a = f' text-anchor="{anchor}"' if anchor else ""
    return f'<text class="{cls}" x="{x}" y="{y}"{a}>{s}</text>'


def fuse(x, y):
    """the capsule: a metal case in a pale sleeve, 36 x 12"""
    return (f'<rect class="steelc" x="{x}" y="{y}" width="36" height="12" rx="4"/>'
            f'<rect class="ptfe" x="{x + 5}" y="{y - 1}" width="26" height="14" rx="3"/>')


def main():
    s = ['<svg id="pg-pf" viewBox="0 0 480 330" role="img" aria-labelledby="pg-pf-t"><title id="pg-pf-t">The pump\'s thermal fuse: a small '
         'capsule glued to the pump\'s coil, with one lead to a pump spade and the other into the neutral connector N1a. A diagram, drawn '
         'for Plug-and-Play wiring on the Pro family.</title>']
    # the pump
    s.append('<rect class="brass" x="34" y="156" width="70" height="58" rx="6"/><rect class="brass" x="14" y="176" width="22" height="18" rx="3"/>')
    s.append('<rect class="pumpb" x="104" y="132" width="150" height="106" rx="8"/>' + t(179, 190, "pump coil", "lbl", "middle"))
    s.append(t(69, 232, "pump", "cap", "middle"))
    s.append('<rect class="spade" x="254" y="150" width="20" height="10" rx="1"/><rect class="spade" x="254" y="208" width="20" height="10" rx="1"/>')
    # P1a on the lower spade, to J12
    s.append('<path class="wire-m" d="M286,213 H350 C372,213 372,262 394,262 H466"/><rect class="flagw" x="256" y="205" width="30" height="16" rx="3"/>')
    s.append(t(330, 236, "P1a", "lbl") + t(466, 282, "to J12 on the PCB", "cap", "end"))
    # N1a and its two wires
    s.append('<path class="wire-w" d="M404,88 C430,88 436,66 466,66"/><path class="wire-w" d="M404,96 C430,96 436,118 466,118"/>'
             '<rect class="flagw" x="374" y="83" width="32" height="18" rx="3"/>')
    s.append(t(390, 74, "N1a", "lbl", "middle") + t(466, 54, "to the socket's N", "cap", "end") + t(466, 138, "to J10 on the PCB", "cap", "end"))
    # the stock fuse, glued on
    s.append(g("old", '<ellipse class="paste" cx="168" cy="131" rx="24" ry="5"/>' + fuse(150, 118)))
    s.append(g("oldT", t(98, 114, "stock fuse", "lbl", "end")))
    s.append(g("ring", '<circle class="magring" cx="168" cy="124" r="30"/>'))
    s.append(g("stay", '<rect class="tagb" x="20" y="44" width="118" height="40" rx="4"/>' + t(79, 61, "stays glued on:", "tagt", "middle")
               + t(79, 76, "don't pry it off", "tagt", "middle")))
    # keep: the stock fuse's own leads
    s.append(g("kA", '<path class="wire-g" d="M186,124 H300 C316,124 316,155 300,155 H296"/>', "keep"))
    s.append(g("kB", '<path class="wire-g" d="M150,124 C128,124 128,92 150,92 H326"/>', "keep"))
    s.append(g("len", '<path class="dimln acc" d="M196,112 H292 M196,107 V117 M292,107 V117"/>' + t(244, 106, "80 mm", "lbl", "middle"), "keep"))
    # new: the old leads, then their cut and covered stubs
    s.append(g("oA", '<path class="wire-g" d="M186,124 H222 C238,124 240,155 262,155 H274"/>', "new"))
    s.append(g("oB", '<path class="wire-g" d="M150,124 C120,124 124,60 150,44 H210"/>' + t(216, 48, "to the stock wiring", "cap"), "new"))
    s.append(g("stub", '<path class="wire-g" d="M186,124 H196 M150,124 H140"/>', "new"))
    s.append(g("cut", '<path class="cutln" d="M200,112 V136 M136,112 V136"/>', "new"))
    s.append(g("shr", '<rect class="slv" x="190" y="119" width="14" height="10" rx="2"/><rect class="slv" x="132" y="119" width="14" height="10" rx="2"/>'
               + t(98, 130, "ends covered", "cap", "end"), "new"))
    # new: the new fuse, its glue and its leads
    s.append(g("glue", '<ellipse class="paste" cx="230" cy="131" rx="22" ry="5"/>', "new"))
    s.append(g("gun", '<path class="gun" d="M262,58 L300,40 L308,54 L284,66 L288,92 L274,94 L270,70 Z"/><path class="paste" d="M258,60 L246,74 L252,78 L266,66 Z"/>'
               + t(250, 56, "hot glue", "lbl", "end"), "new"))
    s.append(g("nf", fuse(212, 118), "new"))
    s.append(g("nfT", t(246, 108, "new fuse", "lbl"), "new"))
    s.append(f'<path data-k="nA" data-v="new" class="wire-g draw" pathLength="1" d="M248,124 H300 C316,124 316,155 300,155 H296"/>')
    s.append(f'<path data-k="nB" data-v="new" class="wire-g draw" pathLength="1" d="M230,117 V92 H326"/>')
    # the two connectors on the fuse's leads
    s.append(g("ca", '<path class="wire-g" d="M286,155 H298"/><rect class="isl" x="256" y="147" width="30" height="16" rx="3"/>' + t(271, 180, "P2a", "lbl", "middle")))
    s.append(g("cb", '<path class="wire-g" d="M324,92 H342"/><rect class="isl" x="342" y="84" width="32" height="16" rx="3"/>' + t(352, 120, "P2b", "lbl", "middle")))
    s.append(g("tie", '<path class="tie" d="M300,84 V100"/>' + t(292, 82, "tied clear of the pump", "cap", "end")))
    s.append(g("ok", '<circle class="okc" cx="436" cy="200" r="16"/><path class="okt" d="M428,200 l6,6 l10,-12"/>'))
    s.append(t(20, 304, "A diagram, drawn for Plug-and-Play wiring on the Pro family.") + t(20, 319, "The spades' places on the coil are not from a photo."))
    s.append('</svg>')
    open(os.path.join(HERE, "part-pf.svg.html"), "w").write("".join(s) + "\n")


if __name__ == "__main__":
    main()
