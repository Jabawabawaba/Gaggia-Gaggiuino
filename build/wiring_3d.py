"""The 3D model behind the wiring page's 3D view.

A simplified model of the inside of a Gaggia Classic, built here from plain shapes: the case, each part roughly where it
sits in the real machine, and every terminal the wiring maps name. Positions come from the official docs' photos of an
opened Classic and Classic Pro and of finished installs (stock wiring integration and Plug-and-Play/custom wiring), from
the official drawings' own views of each part, and for three things the official top views don't show plainly, from a
builder's photo of an opened Classic E24 taken at an angle. They are approximate and not to scale; the wiring itself is not
modelled here at all. Every wire is routed between the two terminals wiring_map.py resolves for it (the same data the
2D map draws), so the 3D view can only show the connections the 2D map shows. Run `python3 wiring_3d.py` to rebuild
wiring-3d.json; it fails if a terminal has no place in the model.

Axes, in mm: x to your right as you face the front of the machine, y up, z toward you. The origin is the middle of
the floor of the upper housing (the compartment under the top cover).

What is certain and what is this site's reading:
- Where the big parts sit (boiler, pump, inlet, switches, steam valve; SSR and PCB housing in a finished install) is
  from the official photos.
- The boiler's four element pins: the official drawings show the boiler from the top with its earth spade up and the
  steam thermostat's hole (the resettable fuse) on the right; in the photos the earth lug is on the boiler's left and
  the steam thermostat at the rear. So the drawing is the real boiler turned a quarter turn, which puts the
  drawing's top-left pin (TL) at the front left, TR rear left, BL front right, BR rear right. That is this site's
  reading of the two. The wire colors in the official photos agree on which pins are the front pair and which the
  rear: the Pro's stock drawing has brown on TR and BR and its photo brown on the rear pair; the Classic's has brown
  on TL and BL and its photo brown on the front pair; the Plug-and-Play 120 V drawing has white neutrals on TR and BR
  and the photo of a finished install has white on the rear pair. Left against right within a pair rests on the
  quarter turn alone (both pins of a pair carry the same color). The official photos of an opened Classic and
  Classic Pro carry stickers H1 to H4 on the four stock connectors: H1 front left, H2 front right, H3 rear left,
  H4 rear right. Each pin's label here gives both names (TL · H1).
- Switch spades: numbered as the official drawings do from the back (1 2 3 down the left, 4 5 6 down the right), so
  from the front 4 5 6 are on your left. The stickers in the official photos match (P4 left of P1 from above; on the
  Classic's housing 7, P(5-6), 3, 1 from the left).
- The SSR, from the official photos of finished installs. Pro family: on the rear wall at the left, lying on its
  side, load screws toward the left wall and control screws toward the middle, + above -. Original Classic: on the
  rear wall left of the socket, upright, control screws on top (+ left, - right) and load screws underneath. A
  builder's own SSR may be mounted another way, and the page says to go by the markings on the SSR.
- The stock 184 °C fuse: on the left part of the boiler's top, lying front to rear, as the photos show it.
- The power socket: G on the left and L on the right, as the photo's stickers show; the N tab's place is not from a
  photo.
- From the builder's E24 photo (December 2026), checked by a separate pass against the official photos:
  the 3-way valve sits right behind the boiler, centre to a little left, with a nut on top of its stem and a clear
  tube leaving from there to the left. The official photos show the same black block and nut there on the original
  Classic and on a finished Plug-and-Play machine; on the Classic Pro photo there is only a dark shape under the
  hoses, which is consistent. The power socket is on the upper part of the rear wall, a little below the vents, with
  the pump below and in front of it; how much wall is below it can't be told.
- From the same builder's photo taken from the back with the pump out, and his own account (December 2026): an
  E24's chassis earth is two male tabs pointing up from the right-hand edge of the pump's tray, the steel plate the
  pump sits on in the back left of the machine, at the tray's end nearest the boiler. The model takes that for the
  whole Pro family. The 3-way valve's connector side faces the machine's left: its plug housings sit there and their
  wires leave toward the left wall. The tray's size and height, the tabs' spacing and which way their flat sides
  face, and the spades' layout on that side (the official drawing's connector-side view: earth on top, the coil's
  two spades below), are this site's. The original Classic's valve keeps its spades on top for clarity:
  no photo shows its connector side.
- The pump. Pro family: lying left to right behind the boiler, outlet to the left. Original Classic: in the rear left
  corner, standing up, with its brass outlet elbow pointing right, as the official photo of an opened Classic shows.
  Where its two spades are is not from a photo on either machine.
- Everything smaller (splices, loose connectors, the sockets on the PCB's face, where the loom runs) is placed for
  clarity, not from a source.
"""
import contextlib
import io
import json
import math
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))


def r1(v):
    return round(float(v), 1)


def V(*a):
    return [r1(x) for x in a]


def add(a, b):
    return [a[0] + b[0], a[1] + b[1], a[2] + b[2]]


def sub(a, b):
    return [a[0] - b[0], a[1] - b[1], a[2] - b[2]]


def mul(a, k):
    return [a[0] * k, a[1] * k, a[2] * k]


def dist(a, b):
    return math.sqrt(sum((a[i] - b[i]) ** 2 for i in range(3)))


def lerp(a, b, t):
    return [a[i] + (b[i] - a[i]) * t for i in range(3)]


def norm(a):
    d = math.sqrt(sum(x * x for x in a)) or 1.0
    return [x / d for x in a]


# ---------- shapes ----------
# c: a material name the viewer knows (steel, alu, brass, boiler, black, dark, white, pcb, red, blue, orange,
# silicone, copper, glass, screen, green, cream). Every shape belongs to one part (or to the shell).
def box(c, s, col, **k):
    return dict(t="box", p=V(*c), s=V(*s), c=col, **k)


def cyl(c, r, h, col, a="y", **k):
    return dict(t="cyl", p=V(*c), r=r1(r), h=r1(h), a=a, c=col, **k)


def tube(pts, r, col, **k):
    return dict(t="tube", pts=[V(*p) for p in pts], r=r1(r), c=col, **k)


def sph(c, r, col, **k):
    return dict(t="sph", p=V(*c), r=r1(r), c=col, **k)


def slab(foot, y, h, col, **k):
    return dict(t="slab", foot=[[r1(x), r1(z)] for x, z in foot], y=r1(y), h=r1(h), c=col, **k)


def hexnut(c, r, h, col="steel", a="y", **k):
    """a hex: the spanner flats of a thermostat or a probe"""
    return cyl(c, r, h, col, a=a, seg=6, **k)


def screwhead(c, e, r=3.6, h=2.0, k=None):
    """a screw's head lying on a face whose outward normal is e (an axis), with a cross on top: the cross is what shows
    it turning"""
    ax = "x" if abs(e[0]) > .5 else "y" if abs(e[1]) > .5 else "z"
    top = add(c, mul(e, h / 2 + .35))
    w, t = r * 1.5, .9
    s1 = {"x": (.7, t, w), "y": (w, .7, t), "z": (w, t, .7)}[ax]
    s2 = {"x": (.7, w, t), "y": (t, .7, w), "z": (t, w, .7)}[ax]
    kk = {"k": k} if k else {}
    return [cyl(c, r, h, "steel", a=ax, **kk), box(top, s1, "dark", **kk), box(top, s2, "dark", **kk)]


def _along(ax, w, h, L):
    """a box size: w across, h across the other way, L along axis ax"""
    return {"x": (L, h, w), "y": (w, L, h), "z": (w, h, L)}[ax]


def qd_pair(c, ax, fem, fcol="nylonR", mcol="nylonR"):
    """two nylon quick disconnects plugged together along axis ax, centred on their joint c: a female 6.3 mm on the
    side fem (+1 or -1 along the axis) and a fully insulated (shielded) male on the other, as the official cut list
    names them (GC_P v1.0: "Quick Disconnect Female 6.3mm", "Quick Disconnect Male Shielded 6.3mm"). A sliver of the
    male's brass tab shows at the joint. Each body's far end is a round barrel where its wires go in, 13.5 mm out.
    Colors as the official parts list gives them for its flags and this site's crimp guide does (red for one 18 AWG
    wire, blue for two); the cut list gives none"""
    u = {"x": X, "y": Y, "z": Z}[ax]
    at = lambda t: add(c, mul(u, t))
    return [box(at(fem * 5.5), _along(ax, 8, 6.4, 9), fcol), cyl(at(fem * 11.5), 2.9, 4, fcol, a=ax),
            box(at(-fem * 5.0), _along(ax, 7.4, 5.8, 8), mcol), cyl(at(-fem * 11.0), 2.7, 4, mcol, a=ax),
            box(c, _along(ax, 6.3, .8, 2.4), "brass")]


def qd_female(c, ax, back, w=8.0, h=6.4, col="nylonR"):
    """one nylon female quick disconnect along axis ax, its open mouth at c and its body and barrel toward back (+1 or
    -1): a loose or parked connector, or a stock one with a spade to come"""
    u = {"x": X, "y": Y, "z": Z}[ax]
    at = lambda t: add(c, mul(u, t))
    return [box(at(back * 5.0), _along(ax, w, h, 9), col), cyl(at(back * 11.0), 2.8, 4, col, a=ax),
            box(at(back * .3), _along(ax, w - 2.2, 1.5, .8), "dark")]


# terminals in one zone that are close together join directly (a short lead over the boiler, a jumper between two
# switches); everything else runs through the loom
ZONE = {"boiler": "bt", "rf": "bt", "st": "bt", "sn": "bt", "J5": "bt", "J6": "bt", "J3": "bt", "bt": "bl", "tc": "bl", "J4": "bl",
        "swP": "sw", "swB": "sw", "swS": "sw", "housing": "sw", "lampP": "sw", "lampB": "sw", "lampS": "sw", "f": "",
        "pump": "pu", "n1a": "pu", "sock": "so", "shelly": "so", "x1a": "lw", "x1b": "lw", "s6": "lw", "l4b": "lw", "J1": "lw", "J2": "lw"}
X, Y, Z = [1, 0, 0], [0, 1, 0], [0, 0, 1]
NX, NY, NZ = [-1, 0, 0], [0, -1, 0], [0, 0, -1]


class Model:
    """one family's machine: parts (shapes), terminals (a point, the way a wire leaves it, the loom nodes it can
    join) and the loom (nodes and edges the router runs wires along)"""

    def __init__(self, fam, volts, shelly=False):
        self.fam, self.volts, self.shelly = fam, volts, shelly
        self.parts = {}   # id -> {n, prims, of?, q?}
        self.terms = {}   # name -> {p, e, part, l, nodes, lead}
        self.nodes = {}
        self.edges = []   # (a, b, side) side: L (mains side), R (low-voltage side), '' either
        self.shell = {}
        self.areas = {}

    CTX = ("sock", "pump", "boiler", "sol", "swP", "swB", "swS", "housing", "lampP", "lampB", "lampS", "chassis", "cup", "hose", "opvt", "drain")

    def part(self, pid, name, prims, of=None, q=None, lp=None, short=None, cop=None):
        d = {"n": name, "prims": prims}
        if cop:
            d["cop"] = cop   # a context part's own strength when the drawing doesn't show it (else .22)
        if pid in self.CTX:
            d["ctx"] = 1
        if of:
            d["of"] = of
        if q:
            d["q"] = q
        if lp:
            d["lp"] = V(*lp)
        if short:
            d["s"] = short
        self.parts[pid] = d

    def t(self, name, p, e, part, label="", nodes=(), lead=11.0, zone=None, own=None):
        if zone is None:
            zone = ZONE.get(part, ZONE.get(part.split(":")[0], ""))
        self.terms[name] = {"p": list(map(float, p)), "e": e, "part": part, "l": label, "nodes": list(nodes), "lead": lead, "zone": zone, "own": own}

    def node(self, name, p):
        self.nodes[name] = list(map(float, p))

    def edge(self, a, b, side=""):
        self.edges.append((a, b, side))


# ---------- the machine ----------
H = 150.0          # floor of the upper housing to its top rim
ZR, ZF = -115.0, 115.0
XR, XF, ZT = 110.0, 76.0, -10.0   # half width at the rear and at the front; where the sides start to taper


def wall_x(z):
    """half width of the housing at depth z"""
    if z <= ZT:
        return XR
    return XR - (z - ZT) / (ZF - ZT) * (XR - XF)


def tilt(prims, pivot, rx):
    """turn shapes about the x axis by rx (radians) around pivot: positions move, and each shape turns about its own
    centre (the viewer's rx)"""
    cs, sn = math.cos(rx), math.sin(rx)
    out = []
    for p in prims:
        q = dict(p)
        d = sub(p["p"], pivot)
        q["p"] = V(pivot[0] + d[0], pivot[1] + d[1] * cs - d[2] * sn, pivot[2] + d[1] * sn + d[2] * cs)
        q["rx"] = round(rx, 4)
        out.append(q)
    return out


def spade(c, e, col="steel", w=6.3, l=8.0):
    """a 6.3 mm tab pointing along e, centred half its length out from c"""
    ax = "x" if abs(e[0]) > .5 else "y" if abs(e[1]) > .5 else "z"
    s = {"x": (l, .9, w), "y": (w, l, .9), "z": (w, .9, l)}[ax]
    return box(add(c, mul(e, -l / 2)), s, col)


def piggyback(m, pb, SOLT, side):
    """the 3-way valve's neutral: N1f ends in a nylon piggyback female 6.3 mm on one spade, and on the Pro family the
    power lamp's X1c plugs onto the piggyback's own tab (official cut list GC_P v1.0: N1f "Quick Disconnect Female
    Piggyback 6.3mm" on the 3WV, X1c "3WV PB", only for GCP). Sizes are this site's, placed for clarity. Shown only
    while the 2D map draws the piggyback (q .pb), so only on the Plug-and-Play maps"""
    t, base, riders = pb["t"], pb["base"], pb["on"]
    T, e = SOLT[t]
    ax = "x" if abs(e[0]) > .5 else "y" if abs(e[1]) > .5 else "z"
    wa = "y" if ax == "x" else "x"          # the spade's 6.3 mm width runs this way
    ta = "z"                                # and it is thin this way
    U = {"x": X, "y": Y, "z": Z}
    at = lambda s, tt=0: add(add(T, mul(e, s)), mul(side, tt))
    def sz(along, wide, thin):
        d = {ax: along, wa: wide, ta: thin}
        return (d["x"], d["y"], d["z"])
    col = "nylonR"
    prims = [box(at(-2.5), sz(10, 8.5, 5), col), cyl(at(5), 2.9, 4, col, a=ax),
             # the piggyback's male tab, on its back
             box(at(-2, 3.0), sz(8, 6.3, .8), "brass")]
    ends = {base: (at(7), e)}
    if riders:
        prims += [box(at(-1.5, 5.9), sz(10, 8.5, 5), col), cyl(at(6, 5.9), 2.9, 4, col, a=ax)]
        ends[riders[0]] = (at(8, 5.9), e)
    lab = "Piggyback: " + base + (" + " + " + ".join(riders) if riders else ", tab empty")
    m.part("pbk", "Piggyback on the 3-way valve: " + base + (", with " + " and ".join(riders) + " on its tab" if riders else ", its tab empty"),
           prims, of="sol", q=".pb", lp=at(14, 3), short=lab)
    m.pb_ends = ends


def build(fam, volts, shelly=False, pb=None):
    m = Model(fam, volts, shelly)
    gc = fam == "GC"
    # ----- shell: the upper housing (walls drawn from the inside only, so the near ones never hide the parts),
    # and the rest of the machine as a ghost for bearings
    m.shell = {
        "foot": [[-XR, ZR], [XR, ZR], [XR, ZT], [XF, ZF], [-XF, ZF], [-XR, ZT]],
        "h": H,
        "skin": "steel" if gc else "dark",
        "ghost": [
            # lower body: back column with the tank, base and drip tray, group head, portafilter, steam wand
            box((0, -120, -70), (2 * XR, 240, 90), "ghost"),
            box((0, -222, 20), (2 * XR, 36, 190), "ghost"),
            box((0, -200, 62), (2 * XF + 30, 8, 104), "ghost2"),
            cyl((2, -14, 45), 34, 28, "ghost2"),
            cyl((2, -34, 45), 37, 14, "ghost2"),
            box((2, -36, 100), (16, 12, 70), "ghost2"),
            tube([(86, 60, 62), (104, 30, 74), (108, -40, 80), (104, -110, 86)], 4, "ghost2"),
            # the top cover, lifted off: only its rim is drawn (by the viewer)
        ],
        "vents": [[-20 + i * 14, 132, ZR + .6] for i in range(7)],
    }
    # ----- power socket: on the upper part of the rear wall, a little below the vents, with the pump below it (moved
    # out into the enclosure with the Shelly)
    sz = ZR + 9 if not shelly else ZR - 42
    sx, sy = -9.0, 102.0
    m.part("sock", "Power socket", [box((sx, sy, sz), (30, 24, 18), "black"),
                                    spade((sx - 6, sy + 8, sz + 17), Z), spade((sx + 6, sy + 8, sz + 17), Z), spade((sx, sy - 4, sz + 17), Z)],
           lp=(sx, sy + 18, sz + 6), short="Socket")
    sn = ("RH", "RC") if not shelly else ("EN",)
    m.t("sock:G", (sx - 6, sy + 8, sz + 17), Z, "sock", "G", sn, lead=8)
    m.t("sock:L", (sx + 6, sy + 8, sz + 17), Z, "sock", "L", sn, lead=8)
    m.t("sock:N", (sx, sy - 4, sz + 17), Z, "sock", "N", sn, lead=8)
    # ----- pump, with its 110 °C thermal fuse (the Classic's sits further left)
    px, py, pz = (-52, 46, -52) if gc else (-10, 55, -55)
    # Pro family: the spades leave the middle of the coil's back face and point almost straight down, 75 degrees below
    # level (the builder's word, Dec 4 and Dec 7; the angle, spacing and height are this site's). PSB their roots, PSP
    # their tips, PSD the way they point
    TL = math.radians(-75)
    PSD = (0.0, round(math.sin(TL), 4), round(-math.cos(TL), 4))
    PSB = ((px - 7, py + 4, pz - 22), (px + 7, py + 4, pz - 22))
    PSP = tuple(add(b, mul(PSD, 8)) for b in PSB)
    if gc:
        # standing up: outlet on top, its brass elbow pointing right (the official photo of an opened Classic)
        pump = [box((px, py, pz), (40, 40, 44), "black"),
                cyl((px - 6, py + 26, pz), 8, 12, "cream"),
                cyl((px + 4, py + 31, pz), 4, 22, "brass", a="x"),
                spade((px - 6, py - 26, pz - 8), NY), spade((px + 6, py - 26, pz - 8), NY),
                # what holds it: a steel bracket standing on the floor on its left (placed for clarity; the official photo
                # shows the pump standing in the rear left corner, not how it's held)
                box((px - 20.8, (py + 20) / 2, pz), (1.6, py + 20, 36), "steel")]
    else:
        # lying left to right; the OPV sits on top (the builder's word, Dec 2 and Dec 7, and the official Classic Pro
        # photo): a short brass riser up from the pump's outlet into the black valve body lying along the top, its brass
        # end fitting and barb to the right. Sizes and places are this site's
        pump = [box((px, py, pz), (40, 40, 44), "black"),
                cyl((px - 12, py + 24, pz + 6), 4.5, 10, "brass"),
                cyl((px - 6, py + 31, pz + 6), 8, 32, "black", a="x"),
                cyl((px + 14, py + 31, pz + 6), 5, 8, "brass", a="x"),
                cyl((px + 21, py + 31, pz + 6), 2.2, 6, "brass", a="x"),
                cyl((px + 24, py, pz - 4), 8, 12, "cream", a="x"),
                # its two spades stand out of the coil's back face, toward the back of the machine (the builder's word,
                # Dec 4); their spacing and height on that face are this site's
                *tilt([spade(add(PSB[0], (0, 0, -8)), NZ), spade(add(PSB[1], (0, 0, -8)), NZ)], PSB[0], TL)]
    m.part("pump", "Pump", pump, lp=(px, py + (44 if gc else 26), pz), short="Pump")
    if not gc:
        # the Pro family's black plastic housing in the rear left corner, beside the pump (the official Pro photos and
        # the builder's): drawn as a shadow only; what's in it isn't drawn, and its size is this site's
        m.shell["ghost"].append(box((-86, 44, -78), (44, 60, 70), "shroud"))
    pn = ("PU",)
    # (on the Pro family a lead to the valve can also leave by the pump's left side)
    if gc:
        m.t("pump:A", (px - 6, py - 26, pz - 8), NY, "pump", "A", pn, lead=8)
        m.t("pump:B", (px + 6, py - 26, pz - 8), NY, "pump", "B", pn, lead=8)
    else:
        m.t("pump:A", PSP[0], PSD, "pump", "A", ("PU", "PL"), lead=8)
        m.t("pump:B", PSP[1], PSD, "pump", "B", ("PU", "PL"), lead=8)
    # the fuse: taped to the coil; its two leads end in connectors beside the pump
    if gc:
        fx, fy, fz, fe, fb, fs = px + 14, py - 6, pz + 26, Z, (px + 8, py + 6, pz + 23), 1
        fuse = [sph(fb, 4.5, "blue"),
                tube([fb, (fb[0] + 4, fb[1] - 6, fb[2] + 4 * fs), (fx - 3, fy, fz)], 1.1, "white"),
                tube([fb, (fb[0] + 6, fb[1] - 4, fb[2] + 4 * fs), (fx + 5, fy, fz)], 1.1, "white")]
    else:
        # Pro family: as the builder's photo shows it (Dec 4), a small cylinder in a clear silicone sleeve lying in a slot
        # on the coil's back face beside the spades, with white leads; sizes are this site's
        fb = (px + 22, py + 4, pz - 24.5)
        fx, fy, fz, fe, fs = px + 22, py - 12, pz - 44, NZ, -1
        a, b = (fb[0] - 6, fb[1], fb[2]), (fb[0] + 6, fb[1], fb[2])
        fuse = [box((fb[0], fb[1], pz - 22.6), (16, 7, 1.2), "dark"),          # the slot it lies in
                cyl(fb, 2.4, 10, "blue", a="x"), cyl(fb, 3.1, 22, "glass", a="x"),
                tube([(a[0] - 5, a[1], a[2]), (a[0] - 8, a[1] - 6, a[2] - 3), (fx - 3, fy, fz)], .9, "white"),
                tube([(b[0] + 5, b[1], b[2]), (b[0] + 6, b[1] - 6, b[2] - 3), (fx + 5, fy, fz)], .9, "white")]
    m.part("pfuse", "Pump's 110 °C fuse", fuse, of="pump", q=".fuse", lp=(fb[0], fb[1] + 10, fb[2]), short="110 °C fuse")
    for nm, dx in (("pf:in", -3), ("pf:out", 5), ("pf:1", -3), ("pf:2", 5), ("pf:tab", 1)):
        m.t(nm, (fx + dx, fy, fz), fe, "pump", "", ("PU", "VN"), lead=7, own="pfuse")
    # ----- boiler: flange, body, four element pins, earth lug on its left, steam valve to the right-hand knob
    bx, bz = 2.0, 45.0
    boiler = [cyl((bx, 1, bz), 50, 2, "steel"),   # the frame plate it's bolted down to (placed for clarity)
              *[cyl((bx + 47 * math.cos(math.radians(a)), 3, bz + 47 * math.sin(math.radians(a))), 2.6, 2, "steel") for a in (45, 135, 225, 315)],
              cyl((bx, 9, bz), 45, 14, "boiler"), cyl((bx, 44, bz), 38, 58, "boiler"),
              cyl((bx, 76, bz), 30, 6, "boiler"),
              # steam valve body and the knob outside the right-hand wall
              cyl((bx + 46, 80, bz), 9, 76, "boiler", a="x"), cyl((wall_x(bz) + 14, 80, bz), 17, 26, "black", a="x"),
              # the steam pipe's loop behind the valve
              tube([(bx + 56, 84, bz - 4), (bx + 60, 96, bz - 30), (bx + 50, 70, bz - 46), (bx + 34, 30, bz - 40)], 3.2, "steel"),
              # earth lug
              box((bx - 40, 70, bz), (6, 10, 8), "steel")]
    PIN = {"b:TL": (bx - 28, bz + 17, "TL · H1"), "b:TR": (bx - 28, bz - 13, "TR · H3"), "b:BL": (bx + 28, bz + 17, "BL · H2"), "b:BR": (bx + 28, bz - 13, "BR · H4")}
    for nm, (x, z, lab) in PIN.items():
        boiler += [cyl((x, 80, z), 5, 10, "steel"), cyl((x, 87, z), 3.2, 5, "white")]
    # the stock fuse's clip on the boiler's top (the fuse under it is its own part, below)
    boiler.append(box((bx - 12, 84, bz + 2), (12, 2, 10), "steel"))
    m.part("boiler", "Boiler", boiler, lp=(bx, 100, bz + 4), short="Boiler")
    for nm, (x, z, lab) in PIN.items():
        m.t(nm, (x, 90, z), Y, "boiler", lab, ("BTL",) if x < bx else ("BTB", "FC"), lead=10)
    m.t("b:gnd", (bx - 44, 70, bz), NX, "boiler", "earth", ("BTL",), lead=9, zone="bl")
    # the stock 184 °C thermal fuse, under its clip on the boiler's top (drawn only where the map draws it)
    fzx = bx - 12
    # the fuse only: its clip is the boiler's (it stays when the fuse comes out)
    m.part("bfuse", "184 °C thermal fuse", [cyl((fzx, 81, bz + 2), 3, 22, "glass", a="z")],
           of="boiler", q=".fuse", lp=(fzx, 94, bz + 2), short="184 °C fuse")
    m.t("b:fuseL", (fzx, 82, bz + 14), Z, "boiler", "", ("BTL",), lead=8, own="bfuse")
    m.t("b:fuseR", (fzx, 82, bz - 10), NZ, "boiler", "", ("BTB", "BTL"), lead=8, own="bfuse")
    # thermostat holes: brew on the boiler's left side, under the earth lug; steam on its top at the rear
    btp = (bx - 40, 40, bz)
    stp = (bx + 6, 80, bz - 30)
    m.t("b:bt", (btp[0] - 8, btp[1], btp[2]), NX, "boiler", "", ("BTL",), lead=6, zone="bl")
    m.t("b:st", (stp[0], stp[1] + 8, stp[2]), Y, "boiler", "", ("BTB",), lead=6)
    m.part("bt", "Brew thermostat", [cyl((btp[0] + 1, btp[1], btp[2]), 3.5, 6, "steel", a="x"), hexnut((btp[0] - 2.5, btp[1], btp[2]), 9.5, 5, a="x"),
                                     cyl((btp[0] - 8, btp[1], btp[2]), 8.5, 6, "black", a="x"),
                                     spade((btp[0] - 14, btp[1] + 4, btp[2] - 4), NX), spade((btp[0] - 14, btp[1] + 4, btp[2] + 4), NX)],
           lp=(btp[0] - 12, btp[1] + 14, btp[2]), short="Brew thermostat")
    m.t("bt:a", (btp[0] - 14, btp[1] + 4, btp[2] - 4), NX, "bt", "", ("BTL",), lead=8)
    m.t("bt:b", (btp[0] - 14, btp[1] + 4, btp[2] + 4), NX, "bt", "", ("BTL",), lead=8)
    m.part("st", "Steam thermostat", [cyl((stp[0], stp[1] - 1, stp[2]), 3.5, 4, "steel"), hexnut((stp[0], stp[1] + 2.5, stp[2]), 9.5, 5),
                                      cyl((stp[0], stp[1] + 8, stp[2]), 8.5, 6, "black"),
                                      spade((stp[0] - 5, stp[1] + 13, stp[2]), Y), spade((stp[0] + 5, stp[1] + 13, stp[2]), Y)],
           lp=(stp[0], stp[1] + 22, stp[2]), short="Steam thermostat")
    m.t("st:a", (stp[0] - 5, stp[1] + 13, stp[2]), Y, "st", "", ("BTB",), lead=8)
    m.t("st:b", (stp[0] + 5, stp[1] + 13, stp[2]), Y, "st", "", ("BTB",), lead=8)
    # the install's parts in those holes: thermocouple, 185 °C resettable fuse
    m.part("tc", "Thermocouple", [cyl((btp[0] + 1, btp[1], btp[2]), 2.2, 6, "steel", a="x"), hexnut((btp[0] - 2, btp[1], btp[2]), 5, 4, a="x"),
                                  cyl((btp[0] - 5.5, btp[1], btp[2]), 3, 4, "steel", a="x"), cyl((btp[0] - 10, btp[1], btp[2]), 2, 7, "copper", a="x")],
           lp=(btp[0] - 12, btp[1] + 12, btp[2]), short="Thermocouple")
    m.t("tc", (btp[0] - 13, btp[1], btp[2]), NX, "tc", "", ("TF1",), lead=8)
    m.part("rf", "Resettable fuse, 185 °C", [cyl((stp[0], stp[1] - 2, stp[2]), 3.5, 4, "steel"), cyl((stp[0], stp[1] + 1, stp[2]), 8.5, 9, "white"), cyl((stp[0], stp[1] + 6, stp[2]), 2.5, 3, "red"),
                                             spade((stp[0], stp[1] + 9, stp[2] + 8), Y), spade((stp[0], stp[1] + 9, stp[2] - 8), Y)],
           lp=(stp[0], stp[1] + 22, stp[2]), short="Resettable fuse")
    m.t("rf:L", (stp[0], stp[1] + 9, stp[2] + 8), Y, "rf", "", ("BTB",), lead=8)
    m.t("rf:R", (stp[0], stp[1] + 9, stp[2] - 8), Y, "rf", "", ("BTB",), lead=8)
    # ----- 3-way valve: right behind the boiler, centre to a little left, low on the group; a nut on top of its
    # stem, and a clear tube leaving from there to the left (see the notes at the top for what each photo shows)
    vx, vz = -14.0, -15.0
    sol = [box((vx, 20, vz), (26, 28, 26), "black"), cyl((vx, 4, vz), 9, 8, "brass"), cyl((vx, 37.5, vz), 4.5, 7, "steel"),
           tube([(vx, 41, vz), (vx - 7, 47, vz + 2), (vx - 22, 45, vz + 5), (vx - 36, 36, vz + 9)], 2.4, "silicone")]
    if gc:
        # the original Classic: no photo shows its valve's connector side, so its spades are drawn on top for clarity
        SOLT = {"sol:L": ((vx - 6, 42, vz - 5), Y), "sol:R": ((vx + 6, 42, vz - 5), Y), "sol:gnd": ((vx, 42, vz + 7), Y)}
        sol += [spade(p, e) for p, e in SOLT.values()]
    else:
        # the Pro family: the coil's connector side faces the machine's left, as the builder's E24 photo taken from the
        # back with the pump out shows it (the plug housings sit on that side and their wires leave toward the left
        # wall). Laid out as the official drawing's "View: Connector Side" draws it: earth on top, the coil's two
        # spades below it, L to the rear and R to the front as seen from that side
        sfx = vx - 13
        SOLT = {"sol:gnd": ((sfx - 8, 28, vz), NX), "sol:L": ((sfx - 8, 13, vz - 7), NX), "sol:R": ((sfx - 8, 13, vz + 7), NX)}
        sol += [spade(SOLT["sol:gnd"][0], NX), box((sfx - 4, 13, vz - 7), (8, 6.3, .9), "steel"), box((sfx - 4, 13, vz + 7), (8, 6.3, .9), "steel")]
    m.part("sol", "3-way solenoid valve", sol, lp=(vx, 52, vz), short="3-way valve")
    # (zones: short leads to the neutral splice and the chassis tabs join it directly; on the original Classic, whose
    # pump sits right beside it, so do the pump's and the pump fuse's)
    m.t("sol:L", SOLT["sol:L"][0], SOLT["sol:L"][1], "sol", "L", ("VN", "BTB"), lead=8, zone="bt")
    m.t("sol:R", SOLT["sol:R"][0], SOLT["sol:R"][1], "sol", "R", ("VN", "BTB"), lead=8, zone="pu" if gc else "bt")
    m.t("sol:gnd", SOLT["sol:gnd"][0], SOLT["sol:gnd"][1], "sol", "earth", ("VN", "BTB"), lead=8, zone="bt")
    if pb:
        piggyback(m, pb, SOLT, NZ)
    # ----- earth points. Pro family: two tabs pointing up from the right-hand edge of the pump's tray (the steel
    # plate the pump sits on, in the back left of the machine), at its end nearest the boiler, where the factory earth
    # wires plug on (the builder's E24 photos, Dec 2026, one taken from the back with the pump out, and his word that
    # they point up). Taken here for the whole Pro family; the tray's size and how high it stands, the tabs' spacing
    # and which way their flat sides face (drawn as tongues bent up from the edge) are this site's. The original Classic's drawings have no separate chassis point, so it gets
    # none. And the cup warmer plate's tabs (the top cover, lifted off).
    if not gc:
        tx0, tx1, tz0, tz1, ty = -100.0, 16.0, -110.0, -30.0, 14.0
        tray = [box(((tx0 + tx1) / 2, ty - .8, (tz0 + tz1) / 2), (tx1 - tx0, 1.6, tz1 - tz0), "steel")]
        # what holds it all (placed for clarity): the tray on four feet to the floor, the pump on two rubber mounts
        for fx_, fz_ in ((tx0 + 6, tz0 + 6), (tx1 - 6, tz0 + 6), (tx0 + 6, tz1 - 6), (tx1 - 10, tz1 - 6)):
            tray.append(box((fx_, (ty - 1.6) / 2, fz_), (6, ty - 1.6, 6), "steel"))
        pb_ = 55 - 20   # the pump's underside (py - 20)
        for mx in (-10 - 12, -10 + 12):
            tray.append(cyl((mx, (ty + pb_) / 2, -55), 6, pb_ - ty, "dark"))
        TABS = {"chassis": tz1 - 6, "chassis:b": tz1 - 16}
        for z in TABS.values():
            tray.append(box((tx1 + .45, ty + 3.2, z), (.9, 9.6, 6.3), "steel"))
        m.part("chassis", "Chassis earth, on the pump's tray", tray, lp=(tx1 + 8, ty + 20, tz1 - 11), short="Chassis earth")
        for nm, z in TABS.items():
            m.t(nm, (tx1 + .45, ty + 8, z), Y, "chassis", "", ("BTB", "VN"), lead=6, zone="bt")
    ux, uz = -84.0, 4.0
    m.part("cup", "Cup warmer ground", [box((ux, H + 1, uz), (22, 1.6, 16), "steel"), spade((ux - 6, H - 3, uz), NY), spade((ux + 6, H - 3, uz), NY)],
           lp=(ux, H + 10, uz), short="Cup warmer earth")
    m.t("cup", (ux - 6, H - 3, uz), NY, "cup", "", ("LW2",), lead=10)
    m.t("cup:a", (ux + 6, H - 3, uz), NY, "cup", "", ("LW2",), lead=10)
    # ----- the front panel: three switches with a lamp under each (Pro family), or one switch housing (Classic)
    SW_Z = ZF - 12
    TIP = ZF - 29
    if not gc:
        for pid, pre, nm, x0, dp in (("swP", "pwr", "Power switch", -36, "DPST"), ("swB", "brew", "Brew switch", 0, "DPST"), ("swS", "steam", "Steam switch", 36, "DPDT")):
            pr = [box((x0, 105, SW_Z), (28, 36, 24), "black"), box((x0, 105, ZF + 2), (24, 30, 5), "dark")]
            for n in range(1, 7):
                x = x0 + (7 if n <= 3 else -7)
                y = 105 + 12 - ((n - 1) % 3) * 12
                pr.append(spade((x, y, TIP), NZ))
                m.t(f"{pre}{n}", (x, y, TIP), NZ, pid, str(n), ("FL", "FC", "FR"), lead=10)
            m.part(pid, nm, pr, lp=(x0, 130, SW_Z - 4), short=nm)
        for pid, nm, x0 in (("lampP", "Power lamp", -36), ("lampB", "Brew lamp", 0), ("lampS", "Steam lamp", 36)):
            m.part(pid, nm, [box((x0, 76, ZF - 9), (13, 9, 18), "red"), box((x0, 76, ZF + 1.5), (11, 7, 3), "red")], lp=(x0, 66, ZF - 10), short=nm)
            m.t(f"{pid}:A", (x0 - 3, 76, ZF - 19), NZ, pid, "", ("FL", "FC", "FR"), lead=7)
            m.t(f"{pid}:B", (x0 + 3, 76, ZF - 19), NZ, pid, "", ("FL", "FC", "FR"), lead=7)
    else:
        pr = [box((0, 100, SW_Z), (112, 48, 24), "black"), box((-36, 100, ZF + 2), (26, 34, 5), "dark"), box((0, 100, ZF + 2), (40, 34, 5), "dark"), box((36, 100, ZF + 2), (26, 34, 5), "dark")]
        # from the front, left to right: on/off, the wide steam rocker (the steam and spare sections), brew
        for sec, x in (("On/Off", -36), ("Spare", -12), ("Steam", 12), ("Brew", 36)):
            nums = {"On/Off": (7, 8), "Spare": (5, 6), "Steam": (3, 4), "Brew": (1, 2)}[sec]
            for lab, y in ((str(nums[0]), 114), ("P", 100), (str(nums[1]), 86)):
                pr.append(spade((x, y, TIP), NZ))
                m.t(f"hs:{sec} {lab}", (x, y, TIP), NZ, "housing", lab, ("FL", "FC", "FR"), lead=10)
        m.part("housing", "Switch housing", pr, lp=(0, 132, SW_Z - 4), short="Switch housing")
        m.part("lampP", "Internal power lamp", [box((-36, 100, ZF + 5), (8, 8, 2), "red")], lp=(-36, 76, ZF), short="Power lamp")
        m.part("lampB", "Internal brew lamp", [box((36, 100, ZF + 5), (8, 8, 2), "red")], lp=(36, 76, ZF), short="Brew lamp")
        m.part("l4b", "L4b, left loose", qd_female((-64, 84, 66), "z", -1), lp=(-64, 94, 60), short="L4b, loose")
        m.t("l4b", (-64, 84, 53), NZ, "l4b", "", ("LW1",), lead=6)
    # ----- the install: SSR on the rear wall at the left, PCB in its housing on the rear wall at the right
    rz = ZR + 12
    if gc:
        # original Classic: upright, left of the socket, control screws on top (+ left, - right) and load screws
        # underneath, as the official photos of a Classic install show it (and as the official drawing draws the SSR)
        rx, ry = -54.0, 98.0
        body, face, top = (45, 58, 24), (34, 30, 1), 32
        SCR = {"ssr:+": (rx - 12, ry + 22), "ssr:-": (rx + 12, ry + 22), "ssr:L": (rx - 12, ry - 22), "ssr:R": (rx + 12, ry - 22)}
    else:
        # Pro family: on its side, load screws toward the left wall, control screws toward the middle, + above -, as
        # the official photos of both installs show it (the drawing's SSR turned a quarter turn)
        rx, ry = -62.0, 100.0
        body, face, top = (58, 45, 24), (30, 34, 1), 30
        SCR = {"ssr:L": (rx - 22, ry + 10), "ssr:R": (rx - 22, ry - 10), "ssr:+": (rx + 22, ry + 10), "ssr:-": (rx + 22, ry - 10)}
    m.part("ssr", "Solid-state relay (SSR)", [box((rx, ry, rz), body, "white"), box((rx, ry, rz + 12.4), face, "blue")] +
           [q for nm, (x, y) in SCR.items() for q in screwhead((x, y, rz + 13), Z, 4, 3, nm)],
           lp=(rx, ry + top, rz + 4), short="SSR")
    for nm, (x, y) in SCR.items():
        m.t(nm, (x, y, rz + 14), Z, "ssr", {"ssr:L": "load", "ssr:R": "load", "ssr:+": "+", "ssr:-": "−"}[nm], ("RL",) if nm in ("ssr:L", "ssr:R") else ("RL", "RH"), lead=10)
    qx, qy = 60.0, 86.0
    qz = ZR + 11
    fz2 = qz + 11.5     # the board's face
    pcb = [box((qx, qy, qz), (84, 64, 22), "black"), box((qx, qy, fz2 - .4), (76, 56, 1.2), "pcb")]
    SOCK = {  # socket: (x, y, pins left to right or top to bottom, dx, dy)
        "J13": (qx - 34, qy + 20, ["3"], 0, 0), "J12": (qx - 34, qy + 9, ["P"], 0, 0), "J11": (qx - 34, qy - 2, ["L"], 0, 0), "J10": (qx - 34, qy - 13, ["N"], 0, 0),
        "J6": (qx - 14, qy + 22, ["5V", "GND", "P"], 4, 0), "J4": (qx + 12, qy + 22, ["−", "+"], 5, 0),
        "J7": (qx + 31, qy + 14, ["GND", "S", "B"], 0, -4), "J5": (qx + 31, qy - 4, ["GND", "B15", "A12"], 0, -4),
        "J1": (qx - 14, qy - 22, ["GND", "TX", "RX", "5V"], 4, 0), "J9": (qx + 12, qy - 22, ["GND", "R1", "R2"], 4, 0),
        # J2, the Qwiic socket for the optional ToFnLED: on the board's back, drawn at its lower right corner
        "J2": (qx + 31, qy - 22, ["Q"], 0, 0),
    }
    m.jsock = {}
    for J, (x, y, pins, dx, dy) in SOCK.items():
        n = len(pins)
        mains = J in ("J10", "J11", "J12", "J13")
        if mains:
            pcb.append(dict(spade((x, y, fz2 + 8), Z), j=J))
            w, h = 9, 8
        else:
            w, h = (abs(dx) * (n - 1) + 6, 6) if dx else (6, abs(dy) * (n - 1) + 6)
            pcb.append(box((x + dx * (n - 1) / 2, y + dy * (n - 1) / 2, fz2 + 2.5), (w, h, 5), "cream", j=J))
        m.jsock[J] = V(x + dx * (n - 1) / 2, y + dy * (n - 1) / 2, fz2 + (9 if mains else 6))
        for i, pn in enumerate(pins):
            m.t(f"{J}:{pn}", (x + dx * i, y + dy * i, fz2 + (8 if mains else 5)), Z, "pcb", "J2, on the back" if J == "J2" else f"{J} {pn}", ("RR",), lead=10 if mains else 8)
    m.part("pcb", "Gaggiuino PCB", pcb, lp=(qx, qy + 40, qz + 6), short="PCB")
    # ----- pressure sensor, behind the boiler by the pump hose; its cable end
    sx2, sy2, sz2 = 36.0, 11.0, -12.0   # lying at the base of the machine
    # the official T-fitting method (one of two; the other is a pressure tap block): a tee in the pump-to-boiler hose,
    # upright, about 65 mm above the boiler connection on the Pro (high enough to stand upright on the original
    # Classic), a 200 to 250 mm branch, and the sensor at the base of the machine, lower than the tee. Drawn with a short
    # piece of that hose through the tee (the rest of the hose isn't drawn); the tee's look and place, the hose piece
    # and the branch's run are this site's
    tee = (24.0, 72.0, -22.0)
    hose = "steel" if not gc else "glass"
    m.part("psens", "Pressure sensor", [cyl((sx2, sy2, sz2), 10, 30, "steel", a="x"), cyl((sx2 - 20, sy2, sz2), 6, 12, "brass", a="x"), cyl((sx2 + 19, sy2, sz2), 6, 8, "black", a="x"),
                                        cyl(tee, 4.5, 16, "brass"), cyl((tee[0] + 6, tee[1], tee[2]), 3, 8, "brass", a="x"),
                                        tube([(tee[0] - 2, tee[1] - 30, tee[2] - 6), (tee[0], tee[1] - 8, tee[2]), (tee[0], tee[1] + 8, tee[2]), (tee[0] + 2, tee[1] + 28, tee[2] + 4)], 4.0, hose),
                                        tube([(tee[0] + 10, tee[1], tee[2]), (tee[0] + 22, tee[1] - 4, tee[2] - 2), (tee[0] + 26, tee[1] - 30, tee[2] - 2), (tee[0] + 18, sy2 + 14, sz2 - 6),
                                              (sx2 - 30, sy2 + 3, sz2 - 2), (sx2 - 34, sy2, sz2), (sx2 - 26, sy2, sz2)], 2.4, "glass")],
           lp=(sx2 + 14, sy2 + 18, sz2), short="Pressure sensor")
    for nm in ("ps:OUT", "ps:GND", "ps:5V"):
        m.t(nm, (sx2 + 23, sy2, sz2), X, "psens", "", ("PSN",), lead=8)
    # ----- the hoses, drawn faint as context (every official photo and the builder's show them; wires are kept clear
    # of them). The pump-to-boiler hose runs through the place the sensor's tee takes, so with the tee drawn the
    # hose passes through it. Routes, the boiler fitting's place and the tank hole's size are this site's
    tin, tout = (tee[0] + 2, tee[1] + 28, tee[2] + 4), (tee[0] - 2, tee[1] - 30, tee[2] - 6)   # the tee piece's ends
    bfit = (12.0, 24.0, 7.0)   # the hose's fitting on the boiler's rear face
    if gc:
        # the original Classic: a PTFE tube from the brass elbow on the pump's top
        hp = [(px + 15, py + 31, pz), (px + 30, py + 36, pz + 6), (px + 56, py + 56, pz + 22), tin, tee, tout,
              (tout[0] - 4, tout[1] - 12, tout[2] + 18), bfit]
        m.part("hose", "Pump hose", [tube(hp, 3.2, "white"), cyl(bfit, 4.5, 6, "brass", a="z")], short="", cop=.6)
    else:
        # the Pro family: the OPV is the black valve on top of the pump (the pump's own shapes); the orange braided hose
        # leaves the valve body's front, over to the tee and down to the boiler, and its clear return tube leaves the
        # brass barb on its right-hand end, down beside the pump to the hole into the tank (official photos, the builder's)
        hp = [(px - 6, py + 31, pz + 13), (px - 6, py + 34, pz + 22), (px + 4, py + 42, pz + 30), (tin[0] - 8, tin[1] + 6, tin[2] - 2),
              tin, tee, tout, (tout[0] - 4, tout[1] - 12, tout[2] + 18), bfit]
        m.part("hose", "Pump hose (braided)", [tube(hp, 4.6, "orange"), cyl(bfit, 5, 6, "brass", a="z")],
               lp=(px - 6, py + 56, pz + 24), short="Pump hose", cop=.6)
        hole = (37.0, .3, -43.0)
        m.part("opvt", "OPV return tube", [tube([(px + 24, py + 31, pz + 6), (px + 30, py + 30, pz + 6), (px + 36, py + 22, pz + 8),
                                                 (hole[0] - 2, 40, hole[2] - 6), (hole[0], 22, hole[2]), (hole[0], 2, hole[2])], 2.6, "glass"),
                                           cyl(hole, 12, .6, "black")], short="", cop=.6)
    # the 3-way valve's drain: its clear tube on down to the drip tray (the first bit is the valve's own)
    m.part("drain", "Valve drain tube", [tube([(vx - 36, 36, vz + 9), (vx - 44, 30, vz + 13), (vx - 50, 14, vz + 21), (vx - 52, 1, vz + 27)], 2.4, "glass")], short="", cop=.6)
    # ----- screen, on the front under the lamps; its cable comes in round the right-hand side
    m.part("screen", "Screen", [box((0, 34, ZF + 7), (112, 72, 14), "black"), box((0, 34, ZF + 14.2), (96, 58, .8), "screen")],
           lp=(0, -8, ZF + 10), short="Screen")
    for nm in ("scr:GND", "scr:RX", "scr:TX", "scr:5V"):
        m.t(nm, (57, 40, ZF + 6), [1, 0, -.3], "screen", "", ("RW3",), lead=14)   # its cable leaves the screen's right-hand edge
    # ----- the optional ToFnLED: its cable runs down the gap on the right side to the board above the water tank
    tp = (wall_x(-60) - 16, -4.0, -60.0)   # against the underside of the frame above the tank, where its magnets hold it
    # and the gap between the frame and the right-hand side its cable goes down (drawn as a dark slot; its size is this site's)
    m.part("tof", "ToFnLED (optional)", [box(tp, (22, 6, 30), "black"), box((XR - 5, .15, -60), (9, .3, 34), "dark")], lp=(tp[0] - 8, tp[1] - 12, tp[2]), short="ToFnLED")
    m.t("tof", (tp[0], tp[1] + 3, tp[2]), Y, "tof", "", ("RW0",), lead=8)
    # ----- small pieces of the harness
    sn_p = (bx + 4, 104, bz - 52)
    m.part("sn", "BN2 neutral splice", [cyl(sn_p, 3, 16, "blue", a="x")], lp=(sn_p[0], sn_p[1] + 10, sn_p[2]), short="BN2 splice")
    m.t("sn:in", (sn_p[0] + 8, sn_p[1], sn_p[2]), X, "sn", "", ("BTB",), lead=6)
    m.t("sn:out", (sn_p[0] - 8, sn_p[1], sn_p[2]), NX, "sn", "", ("BTB", "RH"), lead=6)
    if not gc:
        for pid, nm, y, z, lab in (("x1b", "X1b in L4b: the lamps' switched line", 74, 56, "X1b"), ("x1a", "X1a in L2b: the boiler lamp's heater side", 62, 46, "X1a")):
            x = -wall_x(z) + 16
            # the lamps' leads come in from the front on the male, the harness's L2b or L4b from behind on the female
            # (X1b's male holds both lamps' leads: blue, the official parts list's color for two wires)
            m.part(pid, nm, qd_pair((x, y, z), "z", -1, mcol="nylonB" if pid == "x1b" else "nylonR"), lp=(x, y + 10, z), short=lab)
            m.t(f"{pid}:lamp", (x, y, z + 14), Z, pid, "", ("LW1",), lead=6)
            m.t(f"{pid}:hx", (x, y, z - 14), NZ, pid, "", ("LW1",), lead=6)
        # N1a's female (two wires) above, the pump fuse lead's P2b male from below
        m.part("n1a", "N1a and P2b at the pump fuse", qd_pair((fx + 5, fy + 16, fz + 2), "y", 1, fcol="nylonB"), lp=(fx + 5, fy + 34, fz + 2), short="N1a")
        m.t("n1a:hx", (fx + 5, fy + 30, fz + 2), Y, "n1a", "", ("RH", "PU"), lead=6)
        m.t("n1a:fuse", (fx + 5, fy + 2, fz + 2), NY, "n1a", "", ("PU",), lead=5)
        s6 = (-wall_x(64) + 20, 96, 64)
        m.part("s6", "BN2 S6 Shelly output splice", [cyl(s6, 3, 16, "blue", a="z")], lp=(s6[0], s6[1] + 10, s6[2]), short="S6 splice")
        m.t("s6:in", (s6[0], s6[1], s6[2] + 8), Z, "s6", "", ("FL", "LW1"), lead=6)
        m.t("s6:out", (s6[0], s6[1], s6[2] - 8), NZ, "s6", "", ("LW1",), lead=6)
    # ----- the Shelly, outside the rear wall in its enclosure, with the socket
    ez = ZR - 26
    m.part("encl", "Shelly enclosure", [box((sx, sy + 8, ez), (76, 64, 50), "glassbox")], lp=(sx, sy + 48, ez), short="Shelly enclosure")
    m.part("shelly", "Shelly smart relay", [box((sx, sy + 22, ez + 4), (42, 18, 36), "blue")], lp=(sx, sy + 38, ez + 4), short="Shelly")
    for i, nm in enumerate(("O", "SW", "L", "N")):
        m.t(f"sh:{nm}", (sx - 15 + i * 10, sy + 22, ez + 23), Z, "shelly", nm, ("EN",), lead=5)
    # ----- factory crimp splices (Pro family), in the loom, all on the left beside the boiler, off its top: the leads
    # from them to the boiler's pins cross its top, as the official photos show the stock leads doing
    for jid, p, ax in (("J0", (-wall_x(-30) + 14, 66, -34), "z"), ("J1", (-wall_x(60) + 12, 84, 62), "z"), ("J2", (-wall_x(44) + 12, 72, 40), "z"),
                       ("J3", (bx - 46, 96, bz - 14), "z"), ("J4", (bx - 52, 84, bz + 14), "z"), ("J5", (bx - 48, 106, bz - 34), "z"), ("J6", (bx - 56, 104, bz + 24), "z")):
        e = X if ax == "x" else Z
        m.part(jid, "Factory splice", [cyl(p, 3, 14, "cream", a=ax)], lp=(p[0], p[1] + 9, p[2]), short=jid)
        near = {"J0": ("LW3", "LW2"), "J1": ("LW1", "FL"), "J2": ("LW1",), "J3": ("BTL",), "J4": ("BTL",), "J5": ("BTB",), "J6": ("FC", "BTL")}[jid]
        m.t(f"{jid}:a", add(p, mul(e, 7)), e, jid, "", near, lead=6)
        m.t(f"{jid}:b", add(p, mul(e, -7)), mul(e, -1), jid, "", near, lead=6)
    # ----- stock connectors that the stock-wiring install moves, parks or leaves: each drawn where it ends up
    SP = {  # Pro family
        "Ba": ((btp[0] - 22, btp[1] + 14, btp[2] - 8), ("BTL",)), "Bb": ((btp[0] - 22, btp[1] + 14, btp[2] + 8), ("BTL",)),
        "Sa": ((rx - 40, ry - 14, rz + 26), ("RL",)), "Sb": ((rx - 40, ry + 12, rz + 26), ("RL",)),
        "Pb": ((px - 22, py - 34, pz - 42), ("PU",)), "Pa": ((px + 6, py - 36, pz - 10), ("PU",)),  # Pb parked behind the pump
        "B4": ((-14, 124, TIP - 8), ("FC", "FL")), "S4": ((43, 117, TIP - 8), ("FR",)), "S5": ((58, 84, TIP - 16), ("FR",)),
        # Classic
        "P1-2": ((36, 100, TIP - 10), ("FR", "FC")), "1": ((48, 122, TIP - 14), ("FR",)), "2": ((48, 78, TIP - 14), ("FR",)),
        "3": ((14, 126, TIP - 12), ("FC",)), "P3-4": ((12, 100, TIP - 8), ("FC",)), "F": ((px + 6, py - 36, pz - 10), ("PU",)),
    }
    for lab, (p, near) in SP.items():
        pid = "f:" + lab
        if lab == "Pa" and not gc:
            # it stays on the pump's spade B, which points back: mouth toward the pump, its lead behind
            # on spade B, tipped with it; its own lead and a run piggybacked on it leave from its back, away from the pump
            m.part(pid, "Stock connector " + lab, tilt(qd_female(add(PSB[1], (0, 0, -1)), "z", -1, w=7.0, h=6.0, col="nylon"), PSB[1], TL),
                   lp=(PSP[1][0], PSP[1][1] + 9, PSP[1][2]), short=lab)
            c = add(PSB[1], mul(PSD, 14))
            m.t(pid, add(c, (-1.5, 0, 0)), PSD, pid, lab, near, lead=6)
            m.t(pid + "~", add(c, (1.5, 0, 0)), PSD, pid, lab, near, lead=6)
            continue
        # a female on its stock lead (which comes in behind, +z), its mouth toward the spade that goes in (-z)
        m.part(pid, "Stock connector " + lab, qd_female(add(p, (0, 0, -6)), "z", 1, w=7.0, h=6.0, col="nylon"), lp=(p[0], p[1] + 9, p[2]), short=lab)
        m.t(pid, add(p, (0, 0, -6)), NZ, pid, lab, near, lead=6)
        m.t(pid + "~", add(p, (0, 0, 6)), Z, pid, lab, near, lead=6)
    # ----- the loom: where wires run, as the official guides and install photos route them. Mains keeps to the left
    # wall and the rear, low voltage to the right wall ("Run AC wires on the left side of the enclosure, staying above
    # the thermocouple wire. Run DC wires on the right side", stock wiring guide). Only wires that land on the boiler
    # cross it (edges marked B): its element pins, fuse, thermostat holes and earth lug, reached from the side, as the
    # photos show the leads to the far pins crossing its top. "Check that nothing (other than silicone-jacketed wires
    # rated to 200C) can touch the boiler or steam wand", so low voltage never takes a B edge, and the right-wall run
    # climbs over the steam valve with room to spare. The front run sits ahead of the boiler's top plate, behind the
    # switches. The thermocouple has its own way (edges marked T): "to the front of the Gaggia, around the boiler, and
    # back to the control enclosure on the right side", low, under the mains on the left.
    n = m.node
    n("FL", (-58, 100, 80)); n("FC", (0, 106, 80)); n("FR", (58, 100, 80))
    n("LW1", (-wall_x(52) + 14, 72, 52)); n("LW2", (-96, 62, 0)); n("LW3", (-97, 62, -56))
    n("RL", (-72, 74, -80)); n("RH", (0, 104, -78)); n("RC", (4, 48, -84)); n("RR", (58, 62, -78))
    n("RW0", (wall_x(-60) - 8, 14, -60)); n("RW1", (96, 60, -50)); n("RW2", (96, 62, 4)); n("RW3", (wall_x(54) - 12, 102, 54))
    n("RWH", (wall_x(20) - 12, 102, 20))
    n("BTL", (bx - 50, 98, bz)); n("BTB", (bx + 4, 106, bz - 57))
    # the thermocouple's way: an arc 60 mm from the boiler's axis, at its mid height, from its left side round the front
    for i, a in enumerate((-60, -30, 0, 30, 60)):
        n(f"TF{i + 1}", (bx + 60 * math.sin(math.radians(a)), 44, bz + 60 * math.cos(math.radians(a))))
    n("PU", (px - 14, 22, pz - 30) if not gc else (px + 4, 14, pz - 32))
    n("PSN", (66, 42, -14))
    # by the valve, behind the boiler; and low beside the pump, on the side nearer the valve
    n("VN", (vx - 24, 52, vz - 8))
    n("EN", (sx, sy + 8, ZR - 2))
    # ----- zip ties on stick-on mounts along both side walls, at the loom's wall nodes: the official Plug-and-Play
    # photo shows two or three a side, and Finishing Touches says to zip-tie the bundle. Their places and sizes are this
    # site's. Each is shown with the wires it holds (wiring_3d's relax pulls a wire passing close into it).
    m.ties = []
    for nd, rt in (("LW1", 10.0), ("LW2", 10.0), ("LW3", 10.0), ("RW1", 7.5), ("RW2", 7.5), ("RW3", 7.5)):
        x, y, z = m.nodes[nd]
        left = x < 0
        if z <= ZT:
            ax_ = (0.0, 0.0, 1.0)
            wx = -XR if left else XR
            nin = (1.0 if left else -1.0, 0.0, 0.0)
        else:
            dx, dz = (XR - XF), (ZF - ZT)
            L = math.hypot(dx, dz)
            ax_ = ((dx / L) if left else (-dx / L), 0.0, dz / L)
            wx = -wall_x(z) if left else wall_x(z)
            nin = ((dz / L) if left else (-dz / L), 0.0, (-dx / L) if left else (-dx / L))
        wallp = (wx, y, z)
        c = add(wallp, mul(nin, rt + 2.2))
        up = (0.0, 1.0, 0.0)
        side = nin
        ring = [add(c, add(mul(side, (rt + .7) * math.cos(a)), mul(up, (rt + .7) * math.sin(a)))) for a in [i * math.pi / 8 for i in range(17)]]
        pid = "tie:" + nd
        m.part(pid, "Zip tie on a stick-on mount", [box(add(wallp, mul(nin, .8)), (1.6 if abs(nin[0]) > .5 else 14, 14, 14 if abs(nin[0]) > .5 else 1.6), "dark"),
                                                     box(add(wallp, mul(nin, 2.0)), (3 if abs(nin[0]) > .5 else 6, 6, 6 if abs(nin[0]) > .5 else 3), "dark"),
                                                     tube(ring, .7, "dark")])
        m.parts[pid]["tie"] = 1
        m.parts[pid]["tring"] = [c, nin, wallp]
        m.ties.append((pid, c, ax_, rt, 22.0))
    e = m.edge
    e("FL", "FC"); e("FC", "FR")
    e("FL", "LW1", "L"); e("LW1", "LW2", "L"); e("LW2", "LW3", "L"); e("LW3", "RL", "L")
    e("RL", "RC"); e("RC", "RR"); e("RL", "RH"); e("RH", "RR"); e("RH", "RC")
    e("RR", "RW1", "R"); e("RW1", "RW0", "R"); e("RW1", "RW2", "R"); e("RW2", "RWH", "R"); e("RWH", "RW3", "R"); e("RW3", "FR", "R")
    e("LW1", "BTL", "L"); e("LW2", "BTL", "L"); e("BTL", "BTB", "B"); e("BTL", "FC", "B"); e("BTB", "RH"); e("BTB", "FC", "B")
    e("TF1", "TF2", "T"); e("TF2", "TF3", "T"); e("TF3", "TF4", "T"); e("TF4", "TF5", "T"); e("TF5", "RW2", "T")
    e("PU", "RC"); e("PU", "LW3", "L"); e("PU", "RL")
    e("VN", "LW2", "L"); e("VN", "BTB")
    if not gc:
        n("PL", (px - 34, 24, pz + 10)); e("PL", "VN")
    e("PSN", "RW1", "R"); e("PSN", "RW2", "R"); e("BTB", "PSN")
    e("EN", "RH")
    # ----- for the 3D Show the change only (hidden otherwise): what comes off and goes back on around the work. The top
    # cover (the cup warmer plate) and its two screws on the rear flange, where the official photos of an opened Classic
    # and Classic Pro show the two screw holes; the tank and drip tray in the lower body; the power cord. Sizes, the
    # tank's shape and the cord's run are this site's, for bearings only. The cup warmer's earth tabs (part "cup") sit
    # under the cover and lift off with it. The water funnel isn't drawn: no photo here shows where it sits or how it's
    # held, so the film only names its steps.
    foot = m.shell["foot"]
    m.part("x:cover", "Top cover (cup warmer plate)", [slab(foot, H, 1.6, "steel")], lp=(0, H + 12, 10), short="Top cover")
    scr = {"x:scr1": (-59.0, H + 1.6 + 1.0, -107.0), "x:scr2": (59.0, H + 1.6 + 1.0, -107.0)}
    for sid, c in scr.items():
        m.part(sid, "Top cover screw", screwhead(c, Y) + [cyl((c[0], c[1] - 7, c[2]), 1.6, 12, "steel")], lp=(c[0], c[1] + 10, c[2]))
        m.parts[sid]["s"] = ""
    m.part("x:tank", "Water tank", [box((0, -112, -70), (176, 196, 66), "water")], lp=(0, -40, -40), short="Water tank")
    m.part("x:tray", "Drip tray", [box((0, -214, 62), (180, 22, 100), "dark"), box((0, -202, 62), (176, 2, 96), "steel")], lp=(0, -186, 92), short="Drip tray")
    # the cord: its plug in the inlet's outside face, the cable down the back to the worktop, then to a wall outlet
    z0 = sz - 9
    cord = [box((sx, sy, z0 - 17), (28, 20, 34), "cord"),
            tube([(sx, sy, z0 - 34), (sx, sy - 6, z0 - 52), (sx + 4, sy - 70, z0 - 64), (sx + 8, -150, z0 - 70), (sx + 14, -232, z0 - 86),
                  (sx + 26, -236, z0 - 140), (sx + 36, -228, z0 - 180), (sx + 42, -176, z0 - 198), (sx + 44, -154, z0 - 205), (sx + 44, -150, z0 - 213)], 3.2, "cord")]
    m.part("x:cord", "Power cord", cord, lp=(sx + 20, -60, z0 - 80), short="Power cord")
    # the plug at the wall end, on its own: it comes out of the outlet first
    m.part("x:plug", "Plug", [box((sx + 44, -150, z0 - 218), (22, 30, 14), "cord"), box((sx + 39, -144, z0 - 226.5), (1, 9, 3), "steel"), box((sx + 49, -144, z0 - 226.5), (1, 9, 3), "steel")],
           lp=(sx + 44, -128, z0 - 218))
    m.parts["x:plug"]["s"] = ""
    m.part("x:wall", "Wall outlet", [box((sx + 44, -150, z0 - 230), (72, 116, 4), "white"), box((sx + 44, -150, z0 - 227.6), (40, 64, 1.2), "cream")], lp=(sx + 44, -80, z0 - 230))
    m.parts["x:wall"]["s"] = ""
    m.film = {
        # each screwed-in part: the middle of its hole and the way it comes out
        "ax": {"bt": {"p": V(*btp), "e": NX}, "tc": {"p": V(*btp), "e": NX}, "st": {"p": V(*stp), "e": Y}, "rf": {"p": V(*stp), "e": Y},
               "x:scr1": {"p": V(*scr["x:scr1"]), "e": Y}, "x:scr2": {"p": V(*scr["x:scr2"]), "e": Y}},
        # the plug's way out of the inlet, and of the wall outlet
        "cord": {"plug": V(sx + 44, -150, z0 - 218), "out": Z},
        # where to look for the lower body (tank and tray) and for the cord
        "shots": {"low": {"c": V(0, -45, -20), "r": 262, "dir": V(-.62, .38, .68)},
                  "cord": {"c": V(sx + 18, -70, z0 - 110), "r": 180, "dir": V(-.85, .3, -.45)},
                  "top": {"c": V(0, H, -30), "r": 120, "dir": V(-.2, .9, .4)}},
        "with_cover": ["cup", "x:scr1", "x:scr2"],
        # with the Shelly the socket is drawn in its enclosure, where it ends up; as it comes, it's on the rear wall,
        # this far further in (the factory wires and the cord meet it there)
        "sockdz": r1((ZR + 9) - sz),
    }
    # ----- camera spots
    m.areas = {
        "whole": {"n": "Whole machine", "c": V(0, 58, 4), "r": 152, "dir": V(-.55, .62, .78)},
        "front": {"n": "Switches", "c": V(0, 98, 78), "r": 105, "dir": V(-.25, .75, -.62)},
        "boiler": {"n": "Boiler", "c": V(bx, 78, bz - 6), "r": 100, "dir": V(-.3, .9, .35)},
        "rear": {"n": "SSR and PCB", "c": V(0, 90, -94), "r": 110, "dir": V(-.1, .45, .9)},
        "pump": {"n": "Pump and socket", "c": V((px + 6) / 2, 62, -66), "r": 104, "dir": V(-.5, .45, .75)},
    }
    return m


# ---------- routing ----------
def offsets(i):
    """a small sideways shift for wire i in a bundle: any two wires differ in at least two axes, so they never lie
    on top of each other along a wall or a drop"""
    col, row = i % 7, (i // 7) % 7
    dep = (col + 2 * row) % 7
    s = 2.7
    return [(col - 3) * s, (row - 1.5) * s, (dep - 3) * s]


# parts a wire lands on when it lands on the boiler (its pins, fuse, thermostat holes, earth lug and what goes in them)
ON_BOILER = {"boiler", "bt", "st", "tc", "rf", "bfuse"}


def edge_cost(side, lv, boil, tcw):
    """how much a loom edge costs a wire, by side: L the mains side, R the low-voltage side, B across the boiler (only
    for a wire that lands on it, never for low voltage), T the thermocouple's own way round the front of the boiler"""
    if side == "B":
        return 40.0 if lv else 1.0 if boil else 12.0
    if side == "T":
        return 1.0 if tcw else 40.0
    return 2.6 if (side == "L" and lv) or (side == "R" and not lv) else 1.0


def shortest(m, a, b, lv, boil=False, tcw=False):
    import heapq
    adj = {}
    for x, y, side in m.edges:
        w = dist(m.nodes[x], m.nodes[y]) * edge_cost(side, lv, boil, tcw)
        adj.setdefault(x, []).append((y, w))
        adj.setdefault(y, []).append((x, w))
    best = {a: 0.0}
    prev = {}
    pq = [(0.0, a)]
    while pq:
        d, u = heapq.heappop(pq)
        if u == b:
            break
        if d > best.get(u, 1e18):
            continue
        for v, w in adj.get(u, []):
            nd = d + w
            if nd < best.get(v, 1e18):
                best[v] = nd
                prev[v] = u
                heapq.heappush(pq, (nd, v))
    if b not in best:
        return None, 1e18
    path = [b]
    while path[-1] != a:
        path.append(prev[path[-1]])
    return path[::-1], best[b]


def route(m, ta, tb, lv, idx):
    A, B = m.terms[ta], m.terms[tb]
    pa, pb = A["p"], B["p"]
    ea, eb = add(pa, mul(norm(A["e"]), A["lead"])), add(pb, mul(norm(B["e"]), B["lead"]))
    d = dist(pa, pb)
    shared = (A["zone"] and A["zone"] == B["zone"]) or (set(A["nodes"]) & set(B["nodes"]) and d < 60)
    if d < 26:
        # neighbours (a jumper between two spades of one part): a small loop out and back
        mid = add(lerp(ea, eb, .5), mul(norm(add(norm(A["e"]), norm(B["e"]))), 5))
        return [pa, ea, mid, eb, pb]
    if d < 112 and shared:
        up = norm(add(add(norm(A["e"]), norm(B["e"])), [0, .6, 0]))
        if A["zone"] == "sw" and B["zone"] == "sw":
            # a jumper between two switches arcs up behind them, not back over the boiler
            up = norm([0, 1, -.15])
        o = offsets(idx)
        mid = add(add(lerp(ea, eb, .5), mul(up, min(16.0, 4 + d * .14))), mul(o, .5))
        return [pa, ea, mid, eb, pb]
    best = None
    boil = A["part"] in ON_BOILER or B["part"] in ON_BOILER or A.get("own") in ON_BOILER or B.get("own") in ON_BOILER
    tcw = "tc" in (ta, tb)
    for na in A["nodes"]:
        for nb in B["nodes"]:
            path, cost = shortest(m, na, nb, lv, boil, tcw)
            if path is None:
                continue
            cost += dist(ea, m.nodes[na]) + dist(eb, m.nodes[nb])
            if best is None or cost < best[0]:
                best = (cost, path)
    if best is None:
        raise SystemExit(f"no route {ta} -> {tb}")
    o = offsets(idx)
    pts = [pa, ea]
    for nd in best[1]:
        q = add(m.nodes[nd], o)
        if dist(q, pts[-1]) > 9:
            pts.append(q)
    if dist(eb, pts[-1]) < 6:
        pts.pop()
    pts += [eb, pb]
    return pts


def wires_for(m, jobs):
    """jobs: (id, terminal a, terminal b, low voltage?, extra) -> {id: {p: [...]}} with each wire given its own
    place in the bundles, mains first"""
    out = {}
    order = sorted(range(len(jobs)), key=lambda i: (jobs[i][3], i))
    for k, i in enumerate(order):
        wid, a, b, lv, extra = jobs[i]
        for t in (a, b):
            if t not in m.terms:
                raise SystemExit(f"3D model: no place for terminal {t!r} (wire {wid}, {m.fam})")
        o = {"p": [V(*p) for p in route(m, a, b, lv, k)], "a": a, "b": b}
        o.update(extra)
        out[wid] = o
    return out


def lib_of(m):
    terms = {k: dict({"p": V(*t["p"]), "e": [round(x, 2) for x in norm(t["e"])], "part": t["part"], "l": t["l"]}, **({"o": t["own"]} if t.get("own") else {}))
             for k, t in m.terms.items()}
    out = {"shell": m.shell, "parts": m.parts, "terms": terms, "areas": m.areas, "jsock": m.jsock, "jdir": [0, 0, 1]}
    if getattr(m, "film", None):
        out["film"] = m.film
    return out


INLINE = re.compile(r"^(x1a|x1b|n1a|l4b|sn|s6|tc|psens|screen|tof|shelly|encl|J\d+|pbk)$")


def end_conn(m, t, text, factory=False):
    """what a wire end is drawn wearing, from its run's own end text (the official cut list's words on Plug-and-Play):
    [kind, material] or 0. Kinds: f a 6.3 mm nylon female over the spade (red or blue only where the cut list calls it
    a flag, as the official parts list colors the flags; plain nylon otherwise), b a bare (uninsulated) or thin-sleeved
    female, k a fork under the SSR's screw, j a plug at a low-voltage PCB socket, c the boiler's circular connector with
    its cover. 0 where the end goes into a part the model already draws (a splice, an in-line connector, a piggyback,
    a stock connector), where it is a part's own lead or a cable's far end, and on factory wires (stock connectors vary
    and no list names them)"""
    if factory:
        return 0
    T = m.terms[t]
    part = T["part"]
    text = (text or "").lower()
    if part == "pcb" and not re.match(r"J1[0-3]:", t):
        return ["j", "dark"]
    if INLINE.match(part) or part.startswith("f:") or re.match(r"J\d:", t):
        return 0
    if any(w in text for w in ("piggyback", "butt splice", "own lead", "loose")) or ("female" not in text and re.search(r"\bmale\b", text)):
        return 0
    if "fork" in text or part == "ssr":
        return ["k", "steel"]
    if "circular" in text:
        return ["c", "nylon"]
    if "uninsulated" in text or "thin sleeve" in text:
        return ["b", "steel"]
    if "flag" in text:
        return ["f", "nylonB" if ("blue" in text or "two wire" in text) else "nylonR"]
    return ["f", "nylon"]


def put_conns(m, wires, text_of, factory=False):
    """one connector per terminal in a drawing: on the first wire (by id) that ends there, the others share it"""
    seen = set()
    for wid in sorted(wires):
        w = wires[wid]
        cn = []
        for i, t in enumerate((w["a"], w["b"])):
            c = 0 if t in seen else end_conn(m, t, text_of(wid, i), factory)
            if c:
                seen.add(t)
            cn.append(c)
        if any(cn):
            w["cn"] = cn


SYS_R = {"L": 1.45, "H": 1.45, "N": 1.45, "E": 1.35, "LV": 1.0, "LVG": 1.0, "S": 1.2, "LMP": 1.1, "STK": 1.0, "OPT": 1.0}
SETTLED = set()


def settle(m, wires, shown, stock=()):
    """relax3d.relax over one drawing's wires: the solids are the parts that drawing shows (or, for a factory drawing,
    every part its wires land on) plus the machine's own context parts; a wire may touch the parts it lands on near
    its ends"""
    import relax3d
    parts = m.parts
    used = set(shown or ())
    for w in wires.values():
        for t in (w["a"], w["b"]):
            T = m.terms[t]
            used.add(T["part"])
            if T.get("own"):
                used.add(T["own"])
    for pid, d in parts.items():
        if d.get("ctx"):
            used.add(pid)
    for pid, d in list(parts.items()):
        if d.get("of") in used and (shown is None or not d.get("q") or pid == "pfuse"):
            used.add(pid)
    solids = {pid: relax3d.shape_fns(parts[pid]["prims"]) for pid in used if pid in parts and not pid.startswith("x:")}

    def own(wid, end):
        T = m.terms[wires[wid]["a" if end == 0 else "b"]]
        s = {T["part"]}
        if T.get("own"):
            s.add(T["own"])
        for pid in list(s):
            if parts.get(pid, {}).get("of"):
                s.add(parts[pid]["of"])
        s |= {pid for pid, d in parts.items() if d.get("of") in s}
        return s

    def radius(wid):
        return 1.0 if wid in stock else SYS_R.get(wires[wid].get("sys"), 1.3)

    # the housing's walls keep wires in, except a wire with an end outside the housing (the Shelly's enclosure, the
    # screen on the front), which has to cross one
    f = m.shell["foot"]
    walls = []
    for i in range(len(f)):
        (x0, z0), (x1, z1) = f[i], f[(i + 1) % len(f)]
        nx, nz = z1 - z0, -(x1 - x0)
        L = math.hypot(nx, nz)
        nx, nz = nx / L, nz / L
        if nx * (0 - x0) + nz * (0 - z0) < 0:
            nx, nz = -nx, -nz
        walls.append(((x0, z0), (x1, z1), (nx, nz)))

    def inside(p):
        return all((p[0] - a[0]) * n[0] + (p[2] - a[1]) * n[1] > -0.5 for a, b, n in walls) and p[1] < m.shell["h"] + 30

    keep_in = {wid for wid, w in wires.items() if inside(m.terms[w["a"]]["p"]) and inside(m.terms[w["b"]]["p"])}
    relax3d.relax(wires, radius, solids, own, walls=walls, keep_in=keep_in, ties=getattr(m, "ties", None) if shown is not None else None)


def piggyback_of(v):
    """from the runs' own ends: the valve terminal with a piggyback, the label of the run that ends in it, and the labels
    of the runs that plug onto its tab"""
    import wiring_map as W
    base, on = None, []
    for r in v["runs"]:
        for i, end in ((0, r["frm"]), (1, r["to"])):
            t = W.resolve(end, "frm" if i == 0 else "to", r, v["fam"])
            if not t or not t.startswith("sol:"):
                continue
            kind = (r.get("ends") or ["", ""])[i]
            lab = (r.get("lab") or ["", ""])[i] or r["id"]
            if re.search(r"piggyback female", kind, re.I):
                base = (t, lab)
            elif re.search(r"piggyback tab", kind, re.I):
                on.append((t, lab))
    if not base:
        return None
    return {"t": base[0], "base": base[1], "on": [l for t, l in on if t == base[0]]}


def main():
    import addons
    import wiring_map as W
    data = addons.expand(json.load(open(os.path.join(HERE, "wiring-data.json"))))
    fd = json.load(open(os.path.join(HERE, "factory-data.json")))
    out = {"v": 1, "lib": {}, "variants": {}, "fac": {}}
    PB = {}
    for key, v in data["variants"].items():
        p = piggyback_of(v)
        if p:
            PB[v["fam"] + ("-sh" if v.get("shelly") else "")] = p
    for key, v in data["variants"].items():
        with contextlib.redirect_stdout(io.StringIO()):
            svg, parts, ends, paths, tm = W.svg_variant(key, v)
        sh = bool(v.get("shelly"))
        lk = v["fam"] + ("-sh" if sh else "")
        m = build(v["fam"], v["volts"], sh, PB.get(lk))
        if lk not in out["lib"]:
            out["lib"][lk] = lib_of(m)
        runs = {r["id"]: r for r in v["runs"]}
        jobs = []
        for rid, a, b in tm.run_terms:
            # the 2D path has to start on the same terminal, or the change player would draw the wire backwards in 3D
            # and its end labels would swap
            assert rid not in paths or dist(list(paths[rid][0]) + [0], list(tm.term[a][:2]) + [0]) < 1, f"{key} {rid}: the map's path doesn't start at {a}"
            r = runs[rid]
            lab = [(r.get("lab") or ["", ""])[0] or rid, (r.get("lab") or ["", ""])[1] or rid]
            jobs.append((rid, a, b, r["sys"] in ("LV", "LVG"), {"lab": lab, "sys": r["sys"]}))
        cab = {}
        if v.get("cables"):
            for cid, (nm, legs) in W.CABLES.items():
                a, b = legs[0]
                jobs.append((cid, a, b, True, {"lab": [cid, cid], "sys": "S", "cab": 1}))
        T = wires_for(m, jobs)
        # the piggyback's own wire, and a wire that plugs onto its tab, end at their connectors' barrels, a little
        # out from the spade
        pv = piggyback_of(v)
        for rid, (q, e) in (getattr(m, "pb_ends", {}) or {}).items():
            for wid, w in T.items():
                lab = (runs.get(wid, {}).get("lab") or ["", ""])
                if not pv or w["b"] != pv["t"] and w["a"] != pv["t"]:
                    continue
                i = 1 if w["b"] == pv["t"] else 0
                if lab[i] != rid:
                    continue
                pts = w["p"] if i == 1 else w["p"][::-1]
                pts[-1] = V(*q)
                pts[-2] = V(*add(q, mul(e, 8)))
                w["p"] = pts if i == 1 else pts[::-1]
                w["pbt"] = 1
        # stock leads on a stock-wiring map: from each stock connector to the terminal it came off or stays on
        sj = []
        for fa, fb, moved in tm.links:
            src = fa + "~" if fa + "~" in tm.term else fa
            sj.append((fa, src, fb, False, {"moved": 1 if moved else 0, "to": tm.term[fb][3]}))
        S = wires_for(m, sj)
        # every part the 2D map draws has to exist in the model
        for p in tm.parts:
            if p[0] not in m.parts:
                raise SystemExit(f"3D model: no part {p[0]!r} ({key})")
        fv = fd["variants"].get(v.get("base", key))
        fk = None
        if fv:
            hz = dict(fd["harness"][fv["harness"]], id=fv["harness"])
            fk = fv["harness"] + ("-sh" if sh else "")
            if fk not in out["fac"]:
                si = v["path"] == "SI"
                troutes = [(rid, pts) for rid, pts in paths.items()] + [("stock:" + fa, pts) for fa, fb, mv, pts in tm.routed_links] if si else []
                with contextlib.redirect_stdout(io.StringIO()):
                    fm, fruns, got = W.factory_map(key, v, hz, tm if si else None, troutes)
                fj = []
                for r, a, b in fruns:
                    lab = [(r.get("lab") or ["", ""])[0] or r["id"], (r.get("lab") or ["", ""])[1] or r["id"]]
                    fj.append((r["id"], a, b, False, {"lab": lab, "sys": r["sys"]}))
                for p in fm.parts:
                    if p[0] not in m.parts:
                        raise SystemExit(f"3D model: no part {p[0]!r} (factory {fk})")
                out["fac"][fk] = {"lib": lk, "wires": wires_for(m, fj)}
        # settle the wires beside each other and clear of the parts (relax3d.py), the drawing's own wires and stock
        # leads together; the factory wires on their own
        def tx(wid, i):
            r = runs.get(wid)
            return ((r or {}).get("ends") or ["", ""])[i] if r else ""
        put_conns(m, T, tx)
        shown = {p[0] for p in tm.parts}
        settle(m, dict(T, **S), shown, stock=set(S))
        if fk and fk not in SETTLED:
            settle(m, out["fac"][fk]["wires"], None)
            put_conns(m, out["fac"][fk]["wires"], lambda w, i: "", factory=True)
            SETTLED.add(fk)
        out["variants"][key] = {"lib": lk, "fac": fk, "wires": T, "stk": S}
        print(key, len(T), "wires,", len(S), "stock leads", ("+ factory " + fk) if fk else "")
    # draw each zip tie cinched round the wires it holds: its loop's radius is the furthest those wires reach from its
    # middle, over every drawing that uses it, plus the tie's own thickness
    import relax3d
    for L in out["lib"].values():
        for pid, d in L["parts"].items():
            tr = d.pop("tring", None)
            if not tr:
                continue
            c, nin = tr[0], tr[1]
            R = max(3.0, relax3d.EXT.get(pid, 6.0)) + .8
            ring = [add(c, add(mul(nin, R * math.cos(a)), mul((0.0, 1.0, 0.0), R * math.sin(a)))) for a in [i * math.pi / 8 for i in range(17)]]
            d["prims"][2] = tube(ring, .7, "dark")
            # the strap's two ends running back to the mount on the wall, where the bundle sits off it
            wp = tr[2]
            gap = dist(wp, c) - R
            if gap > 3:
                for sgn in (-1, 1):
                    a = add(c, add(mul(nin, -R * .7), mul((0.0, 1.0, 0.0), sgn * R * .7)))
                    d["prims"].append(tube([a, add(wp, add(mul(nin, 2.2), (0.0, sgn * 2.2, 0.0)))], .7, "dark"))
    s = json.dumps(out, ensure_ascii=False, separators=(",", ":"))
    open(os.path.join(HERE, "wiring-3d.json"), "w").write(s)
    print("wiring-3d.json", len(s) // 1024, "KB")


if __name__ == "__main__":
    main()
