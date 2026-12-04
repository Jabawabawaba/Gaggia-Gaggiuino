"""Wiring maps for the Gaggia wiring page.

One SVG per official schematic in wiring-data.json. Parts sit where the official drawing puts them (scaled), so the map
can be read side by side with the reference. Every run is routed automatically between the two terminals its ends name,
so a map can only show what the data says. Run `python3 wiring_map.py` to rebuild wiring-maps.json; it also prints any
end it could not place, and fails if one is missing. The add-on schematics (the Shelly) come from addons.expand(), and
their maps add the add-on's parts to the official layout.
"""
import heapq
import json
import re
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
W, H = 1400, 900
G = 8  # router grid, px


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def text(x, y, s, cls="t", anchor="middle", extra=""):
    return f'<text x="{x}" y="{y}" class="{cls}" text-anchor="{anchor}"{extra}>{esc(s)}</text>'


class Map:
    def __init__(self, key, title):
        self.key = key
        self.title = title
        self.parts = []          # (id, name, note, svg, bbox)
        self.term = {}           # name -> (x, y, dir, part)
        self.obs = []            # (x0, y0, x1, y1, part)
        self.links = []          # stock leads on the stock-wiring maps: (from terminal, to terminal, moved?)
        self.soft = []           # (x0, y0, x1, y1, cost): areas a wire may cross but should not wander through

    # a part: its drawing, a click box and an obstacle box for the router
    def part(self, pid, name, svg, bbox, note="", block=True, faded=False, obs=None):
        cls = "part" + (" idle" if faded else "")
        x0, y0, x1, y1 = bbox
        hit = f'<rect x="{x0}" y="{y0}" width="{x1 - x0}" height="{y1 - y0}" class="phit"/>'
        self.parts.append((pid, name, note, f'<g class="{cls}" data-part="{pid}">{svg}{hit}</g>', bbox))
        if block:
            for (a, b, c, d) in (obs or [bbox]):
                self.obs.append((a, b, c, d, pid))

    def t(self, name, x, y, d, part):
        self.term[name] = (x, y, d, part)


# ---------- drawing pieces ----------
def box(x, y, w, h, cls="box", rx=6):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" class="{cls}"/>'


def spade(x, y, w=22, h=9, cls="sp"):
    return f'<rect x="{x - w / 2}" y="{y - h / 2}" width="{w}" height="{h}" rx="1.5" class="{cls}"/>'


def pin(x, y):
    return f'<circle cx="{x}" cy="{y}" r="3.5" class="pin"/>'


def lamp(m, pid, name, sub, cx, leads, used=True):
    """a neon lamp with two leads hanging down (leads: [(term name, label)] or [])"""
    s = box(cx - 12, 64, 24, 36, "box", 4) + box(cx - 8, 100, 16, 10, "box", 2)
    s += text(cx, 40, name, "nm") + (text(cx, 53, sub, "tiny") if sub else "")
    for i, (tn, lab) in enumerate(leads):
        x = cx - 8 + 16 * i
        s += f'<path d="M{x},110 V{128}" class="lead"/>' + text(x + (-5 if i == 0 else 5), 124, lab, "pinl", "end" if i == 0 else "start")
        m.t(tn, x, 128, "d", pid)
    hw = max(len(name) * 3.6, len(sub) * 2.9) + 4
    m.part(pid, name, s, (cx - 28, 24, cx + 28, 114), faded=not used,
           obs=[(cx - hw, 24, cx + hw, 58), (cx - 14, 58, cx + 14, 114)])


def rocker(m, pid, name, sub, x0, prefix, used):
    """a Pro-family rocker viewed from the back: spades 1-3 down the left, 4-6 down the right"""
    s = box(x0, 56, 80, 96) + text(x0 + 40, 30, name, "nm") + text(x0 + 40, 44, sub, "tiny")
    for i, n in enumerate((1, 2, 3)):
        y = 72 + 32 * i
        for col, num, d in ((x0 + 16, n, "l"), (x0 + 64, n + 3, "r")):
            on = num in used
            s += spade(col, y, 22, 9, "sp" if on else "sp sp-idle")
            s += text(col + (14 if d == "l" else -14), y + 3.5, str(num), "pinl", "start" if d == "l" else "end")
            m.t(f"{prefix}{num}", col, y, d, pid)
    m.part(pid, name, s, (x0, 20, x0 + 80, 152))


def housing(m, x0, used, y0=72, exits=None):
    """the original Classic's switch housing viewed from the back: Brew, Steam, spare, On/Off, each top, P, bottom"""
    secs = (("Brew", "1", "2"), ("Steam", "3", "4"), ("", "5", "6"), ("On/Off", "7", "8"))
    s = box(x0, y0, 256, 120) + text(x0 + 128, 30, "Switch housing", "nm") + text(x0 + 128, 44, "view: back", "tiny")
    exits = exits or {"Brew": ("l", "r", "l"), "Steam": ("r", "l", "r"), "": ("r", "r", "r"), "On/Off": ("r", "r", "r")}
    for i, (nm, a, b) in enumerate(secs):
        cx = x0 + 32 + 64 * i
        if i:
            s += f'<line x1="{x0 + 64 * i}" y1="{y0 + 6}" x2="{x0 + 64 * i}" y2="{y0 + 114}" class="div"/>'
        for j, (lab, y) in enumerate(((a, y0 + 24), ("P", y0 + 56), (b, y0 + 88))):
            key = f"{nm or 'Spare'} {lab}"
            on = key in used
            s += spade(cx, y, 24, 9, "sp" if on else "sp sp-idle")
            ex = exits[nm][j]
            s += text(cx + 16, y + 3.5, lab, "pinl", "start") if ex == "l" else text(cx - 16, y + 3.5, lab, "pinl", "end")
            m.t(f"hs:{key}", cx, y, ex, "housing")
        if nm:
            s += text(cx, y0 + 112, nm, "tiny")
    m.part("housing", "Switch housing", s, (x0, 20, x0 + 256, y0 + 120), obs=[(x0 + 72, 20, x0 + 184, 50)])
    m.soft.append((x0, y0, x0 + 256, y0 + 120, 4))


def cup_warmer(m, faded=False, at=(48, 304)):
    x, y = at
    s = (f'<path d="M{x},{y + 24} L{x + 128},{y} V{y + 112} L{x},{y + 88} Z" class="box"/>'
         + spade(x + 120, y + 52, 18, 9, "sp sp-idle") + spade(x + 120, y + 80, 18, 9)
         + text(x + 56, y + 52, "Cup warmer", "nm") + text(x + 56, y + 66, "ground spade", "tiny"))
    m.t("cup", x + 128, y + 80, "r", "cup")
    m.part("cup", "Cup warmer ground", s, (x, y, x + 128, y + 112), faded=faded)


def boiler(m, si=False):
    x0, y0 = 120, 552
    s = box(x0, y0, 280, 280, "box", 26) + f'<circle cx="{x0 + 140}" cy="{y0 + 140}" r="120" class="inner"/>'
    for (cx, cy) in ((x0 + 24, y0 + 24), (x0 + 256, y0 + 24), (x0 + 24, y0 + 256), (x0 + 256, y0 + 256)):
        s += f'<circle cx="{cx}" cy="{cy}" r="9" class="inner"/>'
    s += f'<path d="M{x0 + 88},{y0 + 128} l10,-14 l12,28 l12,-28 l12,28 l12,-28 l12,28 l12,-28 l10,14" class="elem"/>'
    s += f'<path d="M{x0 + 88},{y0 + 212} l10,-14 l12,28 l12,-28 l12,28 l12,-28 l12,28 l12,-28 l10,14" class="elem"/>'
    # thermal fuse across the top, ground spade above it
    s += box(x0 + 80, y0 + 64, 128, 24, "fuse", 3) + text(x0 + 144, y0 + 80, "184 °C fuse", "tiny")
    s += spade(x0 + 144, y0 + 32, 18, 9) + text(x0 + 168, y0 + 36, "gnd", "tiny", "start")
    m.t("b:gnd", x0 + 144, y0 + 24, "u", "boiler")
    m.t("b:fuseL", x0 + 80, y0 + 80, "l", "boiler")
    m.t("b:fuseR", x0 + 208, y0 + 80, "r", "boiler")
    for tn, (dx, dy, d) in {"b:TL": (64, 48, "l"), "b:TR": (216, 48, "r"), "b:BL": (64, 248, "l"), "b:BR": (216, 248, "r")}.items():
        cx, cy = x0 + dx, y0 + dy
        s += f'<circle cx="{cx}" cy="{cy}" r="7" class="term"/>'
        m.t(tn, cx, cy, d, "boiler")
    s += text(x0 + 64, y0 + 66, "TL", "pinl") + text(x0 + 216, y0 + 66, "TR", "pinl")
    s += text(x0 + 64, y0 + 236, "BL", "pinl") + text(x0 + 216, y0 + 236, "BR", "pinl")
    s += text(x0 + 140, y0 + 160, "Boiler", "nm") + text(x0 + 140, y0 + 174, "view: top · two elements", "tiny")
    if si:
        s += text(x0 + 140, y0 + 188, "elements and fuse stay as they are", "tiny")
        s += f'<polygon points="{x0 + 104},{y0 - 6} {x0 + 120},{y0 - 6} {x0 + 126},{y0 + 6} {x0 + 120},{y0 + 18} {x0 + 104},{y0 + 18} {x0 + 98},{y0 + 6}" class="term"/>'
        s += text(x0 + 92, y0 - 12, "brew thermostat, out", "tiny", "end")
        s += f'<polygon points="{x0 + 276},{y0 + 128} {x0 + 292},{y0 + 128} {x0 + 298},{y0 + 140} {x0 + 292},{y0 + 152} {x0 + 276},{y0 + 152} {x0 + 270},{y0 + 140}" class="term"/>'
        s += text(x0 + 304, y0 + 172, "steam thermostat", "tiny", "start")
        m.t("b:bt", x0 + 112, y0 - 8, "u", "boiler")
        m.t("b:st", x0 + 296, y0 + 140, "r", "boiler")
    m.part("boiler", "Boiler", s, (x0, y0, x0 + 280, y0 + 280), block=False)
    m.soft.append((x0 + 8, y0 + 8, x0 + 272, y0 + 272, 2))
    for ring in ((x0, y0, x0 + 280, y0), (x0, y0 + 280, x0 + 280, y0 + 280), (x0, y0, x0, y0 + 280), (x0 + 280, y0, x0 + 280, y0 + 280)):
        m.soft.append(ring + (5,))
    m.obs.append((x0 + 76, y0 + 60, x0 + 212, y0 + 92, "boiler"))  # the fuse body


def splice(m, pid, name, x, y, horiz=True, label=""):
    if horiz:
        s = f'<rect x="{x - 10}" y="{y - 6}" width="20" height="12" rx="2" class="splice"/>'
        m.t(pid + ":in", x - 16, y, "l", pid)
        m.t(pid + ":out", x + 16, y, "r", pid)
        bb = (x - 12, y - 8, x + 12, y + 8)
    else:
        s = f'<rect x="{x - 6}" y="{y - 10}" width="12" height="20" rx="2" class="splice"/>'
        m.t(pid + ":in", x, y - 16, "u", pid)
        m.t(pid + ":out", x, y + 16, "d", pid)
        bb = (x - 8, y - 12, x + 8, y + 12)
    s += text(x + (0 if horiz else 12), y + (-12 if horiz else 4), label or name, "tiny", "middle" if horiz else "start")
    if not horiz:
        bb = (x - 8, y - 12, x + 12 + 7 * len(label or name), y + 12)
    else:
        bb = (x - 12, y - 22, x + 12, y + 8)
    m.part(pid, name, s, bb)


def ssr(m, x0, y0):
    s = box(x0, y0, 120, 136)
    s += f'<line x1="{x0}" y1="{y0 + 36}" x2="{x0 + 120}" y2="{y0 + 36}" class="div"/><line x1="{x0}" y1="{y0 + 100}" x2="{x0 + 120}" y2="{y0 + 100}" class="div"/>'
    for (dx, dy) in ((24, 16), (96, 16), (24, 120), (96, 120)):
        s += f'<circle cx="{x0 + dx}" cy="{y0 + dy}" r="8" class="term"/>'
    s += text(x0 + 24, y0 + 52, "+ control", "tiny") + text(x0 + 96, y0 + 52, "− control", "tiny")
    s += text(x0 + 60, y0 + 72, "SSR-40DA", "nm") + text(x0 + 60, y0 + 86, "view: top", "tiny")
    s += text(x0 + 24, y0 + 96, "load", "tiny") + text(x0 + 96, y0 + 96, "load", "tiny")
    m.t("ssr:+", x0 + 24, y0 + 16 - 8, "u", "ssr")
    m.t("ssr:-", x0 + 96, y0 + 16 - 8, "u", "ssr")
    m.t("ssr:L", x0 + 24, y0 + 120 + 8, "d", "ssr")
    m.t("ssr:R", x0 + 96, y0 + 120 + 8, "d", "ssr")
    m.part("ssr", "Solid-state relay (SSR)", s, (x0, y0, x0 + 120, y0 + 136))


def solenoid(m, x0, y0, faded=False, gnd_down=False):
    """the 3-way valve from its connector side; the Classic drawings show it with the ground spade at the bottom"""
    if gnd_down:
        s = box(x0, y0, 80, 80) + spade(x0 + 40, y0 + 70, 18, 8)
        s += spade(x0 + 16, y0 + 8, 8, 16) + spade(x0 + 64, y0 + 8, 8, 16)
        s += text(x0 + 40, y0 + 46, "3-way valve", "nm") + text(x0 + 40, y0 + 58, "connector side", "tiny")
        s += text(x0 + 54, y0 + 74, "gnd", "tiny", "start") + text(x0 + 16, y0 + 30, "L", "pinl") + text(x0 + 64, y0 + 30, "R", "pinl")
        m.t("sol:gnd", x0 + 40, y0 + 80, "d", "sol")
        m.t("sol:L", x0 + 16, y0, "u", "sol")
        m.t("sol:R", x0 + 64, y0, "u", "sol")
        m.part("sol", "3-way solenoid valve", s, (x0, y0, x0 + 80, y0 + 80), faded=faded)
        return
    s = box(x0, y0, 80, 80) + spade(x0 + 40, y0 + 10, 18, 8)
    s += spade(x0 + 16, y0 + 72, 8, 16) + spade(x0 + 64, y0 + 72, 8, 16)
    s += text(x0 + 40, y0 + 40, "3-way valve", "nm") + text(x0 + 40, y0 + 53, "connector side", "tiny")
    s += text(x0 + 40, y0 + 25, "gnd", "tiny") + text(x0 + 16, y0 + 66, "L", "pinl") + text(x0 + 64, y0 + 66, "R", "pinl")
    m.t("sol:gnd", x0 + 40, y0, "u", "sol")
    m.t("sol:L", x0 + 16, y0 + 80, "d", "sol")
    m.t("sol:R", x0 + 64, y0 + 80, "d", "sol")
    m.part("sol", "3-way solenoid valve", s, (x0, y0, x0 + 80, y0 + 80), faded=faded)


def piggyback_note(m, runs):
    """at the 3-way valve: a run whose end is a piggyback spade, and any run that plugs onto its tab, are named
    beside the valve, from the runs' own ends and labels (official cut list GC_P v1.0: N1f is a "Quick Disconnect
    Female Piggyback 6.3mm" on the 3WV; X1c, the power lamp's lead, goes on "3WV PB", Pro family only)"""
    base, riders = None, []
    for run, a, b in runs:
        for i, t in ((0, a), (1, b)):
            if not t or not t.startswith("sol:"):
                continue
            end = (run.get("ends") or ["", ""])[i]
            lab = (run.get("lab") or ["", ""])[i] or run["id"]
            if re.search(r"piggyback female", end, re.I):
                base = (t, lab)
            elif re.search(r"piggyback tab", end, re.I):
                riders.append((t, lab))
    if not base:
        return
    t, lab = base
    on = [r for tt, r in riders if tt == t]
    x, y, d, _ = m.term[t]
    i = next(i for i, p in enumerate(m.parts) if p[0] == "sol")
    pid, name, note, svg, bbox = m.parts[i]
    x0, y0, x1, y1 = bbox
    side = t.split(":")[1]
    l1 = f"{side} spade: {lab} piggyback, 6.3 mm"
    l2 = (" and ".join(on) + " on its tab") if on else "its tab stays empty"
    w = 5.7 * max(len(l1), len(l2))
    tx, ty = x0 + 48, y0 - 20
    # the piggyback's second tab, drawn beside the spade it sits on
    py = y + 3 if d == "d" else y - 15
    g = (f'<g class="pb"><rect x="{x - 11}" y="{py}" width="6" height="12" rx="1.5" class="sp"/>'
         + f'<path d="M{x - 5},{py + 6} h3" class="lead"/>'
         + text(tx, ty, l1, "tiny ring", "start") + text(tx, ty + 12, l2, "tiny ring", "start") + "</g>")
    # on top of the valve's own drawing, under its click box (the part's last rect)
    k = svg.rfind('<rect x="')
    svg = svg[:k] + g + svg[k:]
    m.parts[i] = (pid, name, note, svg, bbox)
    m.obs.append((tx - 4, ty - 11, tx + w, ty + 16, "sol"))


def chassis(m, x, y, faded=False):
    s = (f'<path d="M{x - 24},{y - 16} l8,8 h12 v-8 h8 v8 h12 l8,-8" class="lead"/>' + spade(x, y, 9, 16)
         + text(x, y - 24, "Chassis ground", "tiny"))
    m.t("chassis", x, y + 8, "d", "chassis")
    m.part("chassis", "Chassis ground", s, (x - 42, y - 34, x + 42, y + 8), faded=faded)


def socket(m, x0, y0, faded=False):
    s = box(x0, y0, 96, 64)
    for (dx, lab, tn) in ((16, "L", "sock:L"), (48, "GND", "sock:G"), (80, "N", "sock:N")):
        s += spade(x0 + dx, y0 + 8, 9, 16) + text(x0 + dx, y0 + 34, lab, "pinl")
        m.t(tn, x0 + dx, y0, "u", "sock")
    s += text(x0 + 48, y0 + 52, "Power socket", "nm") + text(x0 + 48, y0 + 80, "IEC inlet · view: ground up", "tiny")
    m.part("sock", "Power socket", s, (x0 - 24, y0, x0 + 120, y0 + 88), faded=faded)


def pump(m, x0, y0, fam, si=False, faded=False, fuse=True):
    s = box(x0, y0, 96, 176) + box(x0 + 32, y0 + 176, 32, 40, "box", 3)
    s += spade(x0 + 24, y0 + 16, 9, 16) + spade(x0 + 48, y0 + 16, 9, 16)
    s += text(x0 + 24, y0 + 40, "A", "pinl") + text(x0 + 48, y0 + 40, "B", "pinl")
    if fuse:
        s += box(x0 + 60, y0 + 24, 24, 28, "fuse", 2) + text(x0 + 72, y0 + 64, "110 °C", "tiny")
    s += text(x0 + 48, y0 + 104, "Ulka pump", "nm") + text(x0 + 48, y0 + 118, "connector side", "tiny")
    m.t("pump:A", x0 + 24, y0, "u", "pump")
    m.t("pump:B", x0 + 48, y0, "u", "pump")
    if fuse:
        m.t("pf:in", x0 + 64, y0 + 24, "u", "pump")
        m.t("pf:out", x0 + 80, y0 + 24, "u", "pump")
    m.part("pump", "Pump and its 110 °C fuse" if fuse else "Pump (no fuse on this drawing)", s,
           (x0, y0, x0 + 96, y0 + 216), faded=faded)


def shelly(m, x0, y0, encl):
    """the Shelly smart relay (an add-on, not on the official drawing): its screw terminals along the top, and a dashed
    outline for the enclosure it shares with the socket outside the case (encl: its box)"""
    w, h = 112, 72
    s = box(x0, y0, w, h, "box", 8)
    for i, lab in enumerate(("O", "SW", "L", "N")):
        x = x0 + 20 + 24 * i
        s += f'<circle cx="{x}" cy="{y0 + 14}" r="6" class="term"/>' + text(x, y0 + 33, lab, "pinl")
        m.t("sh:" + lab, x, y0 + 6, "u", "shelly")
    s += text(x0 + w / 2, y0 + 52, "Shelly 1PM", "nm") + text(x0 + w / 2, y0 + 65, "smart relay", "tiny")
    m.part("shelly", "Shelly smart relay", s, (x0, y0, x0 + w, y0 + h))
    ex0, ey0, ex1, ey1 = encl
    e = (f'<rect x="{ex0}" y="{ey0}" width="{ex1 - ex0}" height="{ey1 - ey0}" rx="10" class="opt"/>'
         + text(ex0 + 8, ey1 + 14, "Enclosure outside the case: Shelly and socket", "tiny", "start"))
    m.part("encl", "Shelly enclosure", e, (ex0, ey1, ex0 + 230, ey1 + 18), block=False)


def inline_spade(m, x, y):
    s = f'<rect x="{x - 8}" y="{y - 5}" width="16" height="10" rx="2" class="splice"/>' + text(x, y + 18, "inline spade", "tiny")
    m.t("inl", x, y, "u", "inl")
    m.part("inl", "Inline spade at the pump", s, (x - 30, y - 6, x + 30, y + 22))


def sensor(m, x0, y0):
    s = box(x0, y0, 56, 64) + box(x0 + 12, y0 + 64, 32, 32, "box", 3)
    s += text(x0 + 28, y0 + 30, "Pressure", "tiny") + text(x0 + 28, y0 + 42, "sensor", "tiny")
    for i, lab in enumerate(("OUT", "GND", "5V")):
        x = x0 + 8 + 16 * i
        s += f'<path d="M{x},{y0} V{y0 - 8}" class="lead"/>'
        m.t("ps:" + lab, x, y0 - 8, "u", "psens")
    m.part("psens", "Pressure sensor", s, (x0, y0 - 8, x0 + 56, y0 + 96))


def thermocouple(m, x, y):
    s = (f'<path d="M{x},{y} V{y + 40}" class="lead"/><rect x="{x - 6}" y="{y + 40}" width="12" height="28" rx="2" class="box"/>'
         f'<path d="M{x},{y + 68} V{y + 84}" class="lead"/>' + text(x + 12, y + 44, "Thermocouple", "tiny", "start")
         + text(x + 12, y + 56, "in the brew", "tiny", "start") + text(x + 12, y + 68, "thermostat's hole", "tiny", "start"))
    m.t("tc", x, y, "u", "tc")
    m.part("tc", "Thermocouple", s, (x - 8, y, x + 104, y + 84))


def screen(m, x0, y0):
    s = box(x0, y0, 184, 120, "box", 10) + text(x0 + 92, y0 + 48, "Screen", "nm") + text(x0 + 92, y0 + 64, "Gen 3.5, Gen 3 or headless", "tiny")
    for i, lab in enumerate(("GND", "RX", "TX", "5V")):
        x = x0 + 24 + 32 * i
        s += pin(x, y0 + 120) + text(x, y0 + 110, lab, "pinl")
        m.t("scr:" + lab, x, y0 + 120, "d", "screen")
    m.part("screen", "Screen", s, (x0, y0, x0 + 184, y0 + 120),
           note="Its cable plugs into J1. The screen's own pin names: GND, IO27, IO28, 5V on the Gen 3.5 (ESP32-P4); GND, IO18, IO17, 5V on the Gen 3 (ESP32-S3); GND, RX, TX, 5V on the headless board. J1's TX goes to the first of the middle two, its RX to the second.")


def tofnled(m, x0, y0):
    """the optional ToFnLED (tank level and light): its Qwiic cable plugs into J2, on the PCB's back"""
    s = box(x0, y0, 152, 76, "opt", 8) + text(x0 + 76, y0 + 24, "ToFnLED, optional", "nm") + text(x0 + 76, y0 + 40, "above the water tank", "tiny")
    s += text(x0 + 76, y0 + 56, "cable to J2, on the PCB's back", "tiny")
    s += pin(x0 + 76, y0 + 76)
    m.t("tof", x0 + 76, y0 + 76, "d", "tof")
    m.part("tof", "ToFnLED (optional)", s, (x0, y0, x0 + 152, y0 + 76),
           note="Optional: tank level and tank light. A ready-made Qwiic cable (JST-SH, 4-pin, 250 mm or more) from J2, the Qwiic I2C socket on the PCB, down the gap on the right side of the machine to the board in its housing above the water tank. Nothing to cut or crimp.")


def pcb(m, x0=1176, y0=296):
    s = box(x0, y0, 200, 536, "pcb", 8)
    s += text(x0 + 188, y0 + 508, "Gaggiuino PCB", "nm", "end") + text(x0 + 188, y0 + 522, "v3.1 / v4 · view: top", "tiny", "end")
    heads = [
        ("J6", "Pressure", [("5V", 336), ("GND", 352), ("P", 368)], True),
        ("J7", "Switches", [("GND", 408), ("S", 424), ("B", 440)], True),
        ("J5", "Extra IO, unused", [("GND", 480), ("B15", 496), ("A12", 512)], False),
        ("J9", "SSR", [("GND", 552), ("R1", 568), ("R2", 584)], True),
        ("J4", "Thermocouple", [("−", 624), ("+", 640)], True),
    ]
    for j, name, plist, on in heads:
        ys = [p[1] for p in plist]
        s += f'<rect x="{x0 + 4}" y="{min(ys) - 9}" width="44" height="{max(ys) - min(ys) + 18}" rx="3" class="hdr{"" if on else " hdr-opt"}"/>'
        for lab, y in plist:
            s += pin(x0, y) + text(x0 + 12, y + 3.5, lab, "pinl", "start")
            m.t(f"{j}:{lab}", x0, y, "l", "pcb")
        mid = (min(ys) + max(ys)) / 2
        s += text(x0 + 60, mid + 4, j, "jn", "start") + text(x0 + 92, mid + 4, name, "t" if on else "tiny", "start")
    for lab, y, j, name in (("3", 704, "J13", "Solenoid"), ("P", 728, "J12", "Pump"), ("L", 752, "J11", "AC line"), ("N", 776, "J10", "AC neutral")):
        s += spade(x0 + 14, y, 26, 9) + text(x0 + 34, y + 4, lab, "pinl", "start")
        s += text(x0 + 60, y + 4, j, "jn", "start") + text(x0 + 100, y + 4, name, "t", "start")
        m.t(f"{j}:{lab}", x0, y, "l", "pcb")
    for i, lab in enumerate(("GND", "TX", "RX", "5V")):
        x = x0 + 32 + 32 * i
        s += pin(x, y0) + text(x, y0 + 18, lab, "pinl")
        m.t(f"J1:{lab}", x, y0, "u", "pcb")
    s += text(x0 + 168, y0 + 22, "J1", "jn", "start")
    # J2, the Qwiic I2C socket for the optional ToFnLED, sits on the board's back: drawn at the top-left corner
    s += ('<g class="j2bits">' + f'<circle cx="{x0 + 12}" cy="{y0}" r="7" class="j2back"/>' + pin(x0 + 12, y0)
          + text(x0 + 12, y0 + 18, "J2", "pinl") + '<title>J2, the Qwiic I2C socket, is on the back of the PCB</title></g>')
    m.t("J2:Q", x0 + 12, y0, "u", "pcb")
    s += f'<rect x="{x0 + 4}" y="{y0 + 362}" width="44" height="22" rx="3" class="hdr hdr-opt"/>' + text(x0 + 60, y0 + 377, "J8", "jn", "start") + text(x0 + 92, y0 + 377, "Scales, optional", "tiny", "start")
    # tap targets: a socket and its label light every run on it (wiring-map.js pickJ)
    hits = [("J1", x0 + 26, y0 - 10, 166, 36), ("J2", x0 + 2, y0 - 10, 22, 34)]
    for j, name, plist, on in heads:
        if on:
            ys = [p[1] for p in plist]
            hits.append((j, x0 + 2, min(ys) - 12, 196, max(ys) - min(ys) + 24))
    for lab, y, j in (("3", 704, "J13"), ("P", 728, "J12"), ("L", 752, "J11"), ("N", 776, "J10")):
        hits.append((j, x0 + 2, y - 11, 196, 22))
    s += "".join(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" class="jhit" data-j="{j}"><title>{j}: tap to light every wire on it</title></rect>' for j, x, y, w, h in hits)
    m.part("pcb", "Gaggiuino PCB", s, (x0, y0, x0 + 200, y0 + 536))


def flag(m, fid, x, y, d, note, faded=False, ld=None):
    """a stock connector end: drawn as a small tab with its name; d is the side its new wire leaves from, ld the side its
    stock lead leaves from when that differs"""
    w = 16 * -(-(14 + 8 * len(fid)) // 16)
    s = f'<rect x="{x - w / 2}" y="{y - 8}" width="{w}" height="16" rx="3" class="flag"/>' + text(x, y + 4, fid, "flagt")
    offs = {"l": (-w / 2, 0), "r": (w / 2, 0), "u": (0, -8), "d": (0, 8)}
    off = offs[d]
    m.t("f:" + fid, x + off[0], y + off[1], d, "f:" + fid)
    if ld:
        m.t("f:" + fid + "~", x + offs[ld][0], y + offs[ld][1], ld, "f:" + fid)
    m.part("f:" + fid, "Stock connector " + fid, s, (x - w / 2, y - 8, x + w / 2, y + 8), note=note, faded=faded)


# ---------- layouts ----------
def layout_gcp(key, title, si, data, sh=False):
    m = Map(key, title)
    used_sw = {"steam": (1, 2) if not si else (4, 5, 1), "brew": (1, 2), "pwr": (4, 5) if not si else ()}
    lamp(m, "lampS", "Steam lamp", "now the boiler lamp", 360, [("lampS:A", "A"), ("lampS:B", "B")], used=not si)
    rocker(m, "swS", "Steam switch", "DPDT · view: back", 424, "steam", used_sw["steam"])
    lamp(m, "lampB", "Brew lamp", "unused", 568, [], used=False)
    rocker(m, "swB", "Brew switch", "DPST · view: back", 616, "brew", used_sw["brew"])
    lamp(m, "lampP", "Power lamp", "", 760, [("lampP:A", "A"), ("lampP:B", "B")], used=not si)
    rocker(m, "swP", "Power switch", "DPST · view: back", 808, "pwr", used_sw["pwr"])
    screen(m, 1184, 48)
    pcb(m)
    tofnled(m, 984, 48)
    sensor(m, 1040, 384)
    if si:
        cup_warmer(m, faded=True, at=(680, 760))
        boiler(m, si=True)
        thermocouple(m, 248, 432)
        ssr(m, 480, 336)
        solenoid(m, 656, 392, faded=True)
        chassis(m, 680, 560, faded=True)
        socket(m, 544, 760, faded=True)
        pump(m, 824, 600, "GCP", si=True)
        flag(m, "Ba", 336, 416, "r", data["Ba"])
        flag(m, "Bb", 408, 416, "l", data["Bb"])
        flag(m, "Sb", 472, 560, "u", data["Sb"], ld="d")
        flag(m, "Sa", 536, 576, "u", data["Sa"], ld="d")
        flag(m, "Pb", 776, 544, "r", data["Pb"], ld="l")
        flag(m, "B4", 968, 584, "r", data["B4"], ld="u")
        flag(m, "Pa", 912, 528, "r", data["Pa"], ld="l")
        flag(m, "S4", 384, 176, "u", data["S4"], faded=True)
        flag(m, "S5", 440, 192, "u", data["S5"], faded=True)
        m.links += [("f:Ba", "b:bt", True), ("f:Bb", "b:bt", True), ("f:Sa", "b:st", True), ("f:Sb", "b:st", True),
                    ("f:Pb", "pump:A", True), ("f:Pa", "pump:B", False), ("f:B4", "brew4", True), ("f:S4", "steam1", False),
                    ("f:S5", "steam5", True)]
    else:
        cup_warmer(m)
        boiler(m)
        thermocouple(m, 456, 424)
        ssr(m, 552, 296)
        solenoid(m, 760, 352)
        chassis(m, 896, 408)
        socket(m, 744, 712)
        pump(m, 920, 632, "GCP")
        inline_spade(m, 1056, 600)
        if sh:
            shelly(m, 616, 724, (608, 700, 860, 812))
            splice(m, "s6", "BN2 S6 Shelly output splice", 960, 232, horiz=False, label="BN2 S6")
        splice(m, "s3", "BN2 S3 lamp junction", 800, 200, label="BN2 S3")
        splice(m, "s1", "BN1.25 S1", 296, 232, horiz=False, label="BN1.25 S1")
        splice(m, "s2", "BN1.25 S2", 728, 232, horiz=False, label="BN1.25 S2")
        splice(m, "s4", "BN2 S4 boiler line-side splice", 96, 704, label="BN2 S4")
        splice(m, "s5", "BN2 S5 boiler neutral-side splice", 456, 704, label="BN2 S5")
        rf = (box(472, 744, 136, 88, "opt", 8) + f'<circle cx="540" cy="784" r="14" class="term"/>'
              + spade(504, 800, 18, 9) + spade(576, 800, 18, 9) + text(540, 762, "Resettable fuse, optional", "tiny"))
        m.t("rf:L", 496, 800, "l", "rf")
        m.t("rf:R", 584, 800, "r", "rf")
        m.part("rf", "Resettable fuse (optional)", rf, (472, 744, 608, 832))
    return m


def layout_gc(key, title, si, data, volts):
    m = Map(key, title)
    if si:
        used = {"Brew 1", "Brew P", "Steam 3", "Steam P"}
    else:
        used = {"Brew 1", "Brew P", "Steam 3", "Steam P", "On/Off 7", "On/Off P", "On/Off 8"}
    lname = "Boiler lamp" if si else "Brew lamp"
    lx = 472 if si else 536
    il = box(lx, 64, 56, 96, "opt", 6) + text(lx + 28, 40, lname, "nm") + text(lx + 28, 53, "inside, unused", "tiny")
    m.part("lampB", f"Internal {lname.lower()} (unused)", il, (lx - 8, 24, lx + 64, 160), faded=True, obs=[(lx, 24, lx + 56, 56)])
    housing(m, 616, used)
    ip = box(896, 64, 56, 96, "opt", 6) + text(924, 40, "Power lamp", "nm") + text(924, 53, "inside" if si else "now the boiler lamp", "tiny")
    m.part("lampP", "Internal power lamp", ip, (888, 24, 960, 160), obs=[(896, 24, 952, 56)])
    screen(m, 1184, 48)
    pcb(m)
    tofnled(m, 984, 48)
    sensor(m, 1040, 384)
    boiler(m, si=si)
    if si:
        thermocouple(m, 248, 432)
        ssr(m, 480, 336)
        cup_warmer(m, faded=True, at=(680, 760))
        solenoid(m, 656, 392, faded=True, gnd_down=True)
        socket(m, 544, 760, faded=True)
        pump(m, 824, 600, "GC", si=True, fuse=volts != 230)
        flag(m, "Ba", 336, 416, "r", data["Ba"])
        flag(m, "Bb", 408, 416, "l", data["Bb"])
        flag(m, "Sb", 472, 560, "u", data["Sb"], ld="d")
        flag(m, "Sa", 536, 592, "u", data["Sa"], ld="d")
        flag(m, "P1-2", 768, 504, "r", data["P1-2"], ld="l")
        flag(m, "Pb", 776, 544, "r", data["Pb"], ld="l")
        if "Pa" in data:
            flag(m, "Pa", 912, 528, "r", data["Pa"], ld="l")
            flag(m, "F", 952, 640, "l", data["F"], faded=True)
        else:
            flag(m, "F", 912, 528, "r", data["F"], ld="l")
        for fid, x, y, d in (("1", 584, 96, "r"), ("2", 584, 160, "r"), ("P3-4", 712, 248, "u"), ("3", 768, 248, "u")):
            flag(m, fid, x, y, d, data[fid], faded=True)
        m.links += [("f:Ba", "b:bt", True), ("f:Bb", "b:bt", True), ("f:Sa", "b:st", True), ("f:Sb", "b:st", True),
                    ("f:Pb", "pump:A", True), ("f:P1-2", "hs:Brew P", True)]
        m.links += [("f:Pa", "pump:B", False)] if "Pa" in data else [("f:F", "pump:B", False)]
        m.links += [("f:1", "hs:Brew 1", True), ("f:2", "hs:Brew 2", True), ("f:3", "hs:Steam 3", True), ("f:P3-4", "hs:Steam P", True)]
    else:
        thermocouple(m, 456, 424)
        ssr(m, 568, 296)
        cup_warmer(m)
        pump(m, 664, 600, "GC")
        solenoid(m, 816, 600, gnd_down=True)
        socket(m, 936, 712)
        inline_spade(m, 776, 576)
        splice(m, "s5", "BN2 splice", 496, 736, label="BN2")
        rf = (box(472, 760, 136, 80, "opt", 8) + f'<circle cx="540" cy="796" r="13" class="term"/>'
              + text(540, 778, "Resettable fuse, optional", "tiny"))
        if volts == 230:
            rnote = ("Optional, in the steam thermostat's place. If you fit it, AC6 and AC7 move from the thermal fuse's "
                     "right end to its right spade, and the element lead AC8 from the fuse's left end to its left spade (TL).")
        else:
            rnote = ("Optional, in the steam thermostat's place. If you fit it, AC6 and AC7 move from the thermal fuse's "
                     "right end to its right spade, and the element leads AC8 and AC9 from the fuse's left end to its left "
                     "spade (TL and BL).")
        m.part("rf", "Resettable fuse (optional, not drawn wired)", rf, (472, 760, 608, 840), note=rnote, faded=True)
    return m


# ---------- Plug-and-Play wiring (the official PnP/custom drawings, November 2026) ----------
def boiler_pnp(m, volts):
    """the boiler from the top, as the PnP drawings show it: four element pins (2 mm circular connectors under covers),
    the earth spade, and the 185 °C resettable fuse in the steam thermostat's hole on the right; no stock thermal fuse"""
    x0, y0 = 120, 552
    s = box(x0, y0, 280, 280, "box", 26) + f'<circle cx="{x0 + 140}" cy="{y0 + 140}" r="120" class="inner"/>'
    for (cx, cy) in ((x0 + 24, y0 + 24), (x0 + 256, y0 + 24), (x0 + 24, y0 + 256), (x0 + 256, y0 + 256)):
        s += f'<circle cx="{cx}" cy="{cy}" r="9" class="inner"/>'
    s += f'<path d="M{x0 + 72},{y0 + 104} l10,-14 l12,28 l12,-28 l12,28 l12,-28 l12,28 l12,-28 l10,14" class="elem"/>'
    s += f'<path d="M{x0 + 72},{y0 + 196} l10,-14 l12,28 l12,-28 l12,28 l12,-28 l12,28 l12,-28 l10,14" class="elem"/>'
    s += spade(x0 + 140, y0 + 32, 18, 9) + text(x0 + 164, y0 + 36, "gnd", "tiny", "start")
    m.t("b:gnd", x0 + 140, y0 + 24, "u", "boiler")
    names = {120: {"TL": "L3b", "BL": "L3c", "TR": "N1d", "BR": "N1e"}, 230: {"TL": "B1a", "BL": "L3b", "TR": "N1d", "BR": "B1b"}}[volts]
    for tn, (dx, dy, d) in {"TL": (64, 56, "l"), "TR": (196, 56, "u"), "BL": (64, 240, "l"), "BR": (196, 240, "d")}.items():
        cx, cy = x0 + dx, y0 + dy
        s += f'<circle cx="{cx}" cy="{cy}" r="7" class="term"/>'
        s += text(cx + (16 if d in "ud" else 0), cy + (4 if d in "ud" else -12), names[tn], "pinl", "start" if d in "ud" else "middle")
        m.t("b:" + tn, cx, cy, d, "boiler")
    # the resettable fuse: round body, a spade each side
    fx, fy = x0 + 236, y0 + 140
    s += f'<circle cx="{fx}" cy="{fy}" r="15" class="term"/>' + spade(fx - 26, fy, 18, 9) + spade(fx + 26, fy, 18, 9)
    s += text(fx, fy - 22, "185 °C fuse", "tiny") + text(fx - 30, fy + 22, "L3a", "pinl") + text(fx + 30, fy + 22, "L2c", "pinl")
    m.t("rf:L", fx - 36, fy, "l", "rf")
    m.t("rf:R", fx + 36, fy, "r", "rf")
    s += text(x0 + 8, y0 + 304, "Boiler", "nm", "start") + text(x0 + 60, y0 + 304, "view: top · elements in " + ("parallel" if volts == 120 else "series"), "tiny", "start")
    m.part("boiler", "Boiler", s, (x0, y0, x0 + 280, y0 + 280), block=False)
    m.part("rf", "Resettable fuse, 185 °C", "", (fx - 36, fy - 16, fx + 36, fy + 16), block=False)
    m.soft.append((x0 + 8, y0 + 8, x0 + 272, y0 + 272, 2))
    for ring in ((x0, y0, x0 + 280, y0), (x0, y0 + 280, x0 + 280, y0 + 280), (x0, y0, x0, y0 + 280), (x0 + 280, y0, x0 + 280, y0 + 280)):
        m.soft.append(ring + (5,))
    m.obs.append((fx - 18, fy - 18, fx + 18, fy + 18, "rf"))


def mated(m, pid, name, x, y, left, right, note=""):
    """a plug-in pair on the PnP harness: the lamp lead's male connector (left) in the harness's female (right)"""
    s = (f'<rect x="{x - 22}" y="{y - 8}" width="22" height="16" rx="3" class="flag"/>'
         f'<rect x="{x}" y="{y - 8}" width="22" height="16" rx="3" class="splice"/>'
         + text(x - 11, y - 12, left, "pinl") + text(x + 11, y - 12, right, "pinl"))
    m.t(pid + ":lamp", x - 22, y, "l", pid)
    m.t(pid + ":hx", x + 22, y, "r", pid)
    m.part(pid, name, s, (x - 24, y - 22, x + 24, y + 8), note=note)


def loose_end(m, x, y):
    s = (f'<rect x="{x - 10}" y="{y - 8}" width="20" height="16" rx="3" class="splice"/>'
         + text(x, y - 12, "L4b", "pinl") + text(x, y + 22, "loose, insulated", "tiny"))
    m.t("l4b", x + 10, y, "r", "l4b")
    m.part("l4b", "L4b, left loose", s, (x - 44, y - 22, x + 44, y + 26),
           note="Live whenever the machine is on. Its insulated spade stays on and it's tied back clear of everything.")


def n1a_conn(m, x, y):
    """GCP: the pump fuse's P2b (male) plugged into the harness's N1a (female), above the pump"""
    s = (f'<rect x="{x - 8}" y="{y - 22}" width="16" height="22" rx="3" class="splice"/>'
         f'<rect x="{x - 8}" y="{y}" width="16" height="20" rx="3" class="flag"/>'
         + text(x + 14, y - 8, "N1a", "pinl", "start") + text(x + 14, y + 14, "P2b", "pinl", "start"))
    m.t("n1a:hx", x, y - 22, "u", "n1a")
    m.t("n1a:fuse", x, y + 20, "d", "n1a")
    m.part("n1a", "N1a and P2b at the pump fuse", s, (x - 10, y - 24, x + 44, y + 22))


def pump_pnp(m, x0, y0, fam):
    s = box(x0, y0, 96, 176) + box(x0 + 32, y0 + 176, 32, 40, "box", 3)
    s += spade(x0 + 24, y0 + 16, 9, 16) + spade(x0 + 48, y0 + 16, 9, 16)
    s += text(x0 + 24, y0 + 40, "P1a", "pinl") + text(x0 + 48, y0 + 40, "P2a" if fam == "GCP" else "", "pinl")
    s += text(x0 + 48, y0 + 104, "Ulka pump", "nm") + text(x0 + 48, y0 + 118, "connector side", "tiny")
    m.t("pump:A", x0 + 24, y0, "u", "pump")
    m.t("pump:B", x0 + 48, y0, "u", "pump")
    if fam == "GCP":
        s += box(x0 + 64, y0 + 52, 24, 28, "fuse", 2) + text(x0 + 76, y0 + 92, "110 °C", "tiny")
        m.t("pf:1", x0 + 70, y0 + 52, "u", "pump")
        m.t("pf:2", x0 + 84, y0 + 52, "u", "pump")
        m.part("pump", "Pump and its 110 °C fuse", s, (x0, y0, x0 + 96, y0 + 216))
    else:
        # the Classic's pump: its 110 °C fuse sits on a lead from the second spade, with a tab for N1a
        s += (f'<path d="M{x0 + 48},{y0 + 8} V{y0 - 4} H{x0 + 80} V{y0 + 24}" class="lead"/>'
              + box(x0 + 68, y0 + 24, 24, 28, "fuse", 2) + text(x0 + 80, y0 + 64, "110 °C", "tiny")
              + spade(x0 + 80, y0 - 18, 9, 16) + text(x0 + 92, y0 - 16, "N1a", "pinl", "start"))
        m.t("pf:tab", x0 + 80, y0 - 26, "u", "pump")
        m.part("pump", "Pump and its 110 °C fuse", s, (x0, y0 - 30, x0 + 96, y0 + 216))


def layout_pnp(key, title, fam, volts, sh=False):
    m = Map(key, title)
    if fam == "GCP":
        lamp(m, "lampS", "Steam lamp", "now the boiler lamp", 360, [("lampS:A", "A"), ("lampS:B", "B")])
        rocker(m, "swS", "Steam switch", "DPDT · view: back", 424, "steam", (1, 2))
        lamp(m, "lampB", "Brew lamp", "unused", 568, [], used=False)
        rocker(m, "swB", "Brew switch", "DPST · view: back", 616, "brew", (1, 2))
        lamp(m, "lampP", "Power lamp", "", 760, [("lampP:A", "A"), ("lampP:B", "B")])
        rocker(m, "swP", "Power switch", "DPST · view: back", 808, "pwr", (4, 5))
        mated(m, "x1b", "X1b in L4b: the lamps' switched line", 856, 208, "X1b", "L4b")
        mated(m, "x1a", "X1a in L2b: the boiler lamp's heater side", 856, 256, "X1a", "L2b")
        chassis(m, 896, 408)
        n1a_conn(m, 1048, 592)
    else:
        used = {"Brew 1", "Brew P", "Steam 3", "Steam P", "On/Off 7", "On/Off P", "On/Off 8"}
        il = box(536, 64, 56, 96, "opt", 6) + text(564, 40, "Brew lamp", "nm") + text(564, 53, "inside, unused", "tiny")
        m.part("lampB", "Internal brew lamp (unused)", il, (528, 24, 600, 160), faded=True, obs=[(536, 24, 592, 56)])
        housing(m, 616, used)
        ip = box(896, 64, 56, 96, "opt", 6) + text(924, 40, "Power lamp", "nm") + text(924, 53, "now the boiler lamp", "tiny")
        m.part("lampP", "Internal power lamp", ip, (888, 24, 960, 160), obs=[(896, 24, 952, 56)])
        loose_end(m, 904, 248)
    screen(m, 1184, 48)
    pcb(m)
    tofnled(m, 984, 48)
    sensor(m, 1040, 384)
    cup_warmer(m)
    boiler_pnp(m, volts)
    thermocouple(m, 456, 424)
    ssr(m, 552, 296)
    solenoid(m, 760, 352)
    socket(m, 744, 712)
    pump_pnp(m, 920, 632, fam)
    splice(m, "sn", "BN2 neutral splice", 456, 632, label="BN2")
    if sh:
        shelly(m, 616, 724, (608, 700, 860, 812))
        splice(m, "s6", "BN2 S6 Shelly output splice", 968, 200, horiz=False, label="BN2 S6")
    return m


# ---------- which terminal each end names ----------
END = {
    # stock wiring, both families
    "Ba": "f:Ba", "Bb": "f:Bb", "Sa": "f:Sa", "Sb": "f:Sb", "Pb": "f:Pb", "Pa": "f:Pa", "B4": "f:B4", "P1-2": "f:P1-2",
    "Pump": "pump:A", "Pump, with F": "f:F",
    "J13 3": "J13:3", "J12 P": "J12:P", "J11 L": "J11:L", "J10 N": "J10:N",
    "J7 B": "J7:B", "J7 S": "J7:S", "J7 GND": "J7:GND", "J9 R1": "J9:R1", "J9 GND": "J9:GND",
    "SSR +": "ssr:+", "SSR −": "ssr:-",
    "Brew sw 1": "brew1", "Brew sw 2": "brew2", "Steam sw 4": "steam4", "Steam sw 5": "steam5",
    # Classic stock wiring: the switch housing
    "Steam sw 3": "hs:Steam 3", "Steam sw P(3-4)": "hs:Steam P", "Brew sw P(1-2)": "hs:Brew P",
    # custom wiring, Pro family
    "Power Socket L": "sock:L", "Power Socket N": "sock:N", "Power Socket GND": "sock:G",
    "Power Switch terminal 5": "pwr5", "Power Switch terminal 4": "pwr4",
    "SSR load right terminal": "ssr:R", "SSR load left terminal": "ssr:L",
    "BN2 S3 lamp junction (right side)": "s3:out", "BN2 S3 lamp junction (left side)": "s3:in",
    "PCB J11 AC Line L": "J11:L", "PCB J12 Pump P": "J12:P", "PCB J13 Solenoid 3": "J13:3", "PCB J10 AC Neutral N": "J10:N",
    "Power Lamp lead A": "lampP:A", "Power Lamp lead B": "lampP:B", "Steam Lamp lead A": "lampS:A", "Steam Lamp lead B": "lampS:B",
    "Pump left spade": "pump:A", "Pump right spade": "pump:B",
    "Solenoid right spade": "sol:R", "Solenoid left spade (neutral)": "sol:L", "Solenoid Gnd spade": "sol:gnd",
    "BN2 S4 boiler line-side splice (left side)": "s4:in", "BN2 S4 boiler line-side splice (right side)": "s4:out",
    "BN2 S5 boiler neutral-side splice (left side)": "s5:in", "BN2 S5 boiler neutral-side splice (right side)": "s5:out",
    "Stock Boiler Thermal Fuse, right end": "b:fuseR", "Stock Boiler Thermal Fuse, left end": "b:fuseL",
    "Boiler element terminal TL (top-left)": "b:TL", "Boiler element terminal TR (top-right)": "b:TR",
    "Boiler element terminal BL (bottom-left)": "b:BL", "Boiler element terminal BR (bottom-right)": "b:BR",
    "Re-settable Fuse right spade": "rf:R", "Re-settable Fuse left spade": "rf:L",
    "Spade 6.3mm inline connector at pump": "inl",
    "Chassis Ground spade": "chassis", "Boiler GND spade": "b:gnd", "Cup Heater Ground (lower spade)": "cup",
    "PCB J9 R1": "J9:R1", "PCB J9 GND": "J9:GND", "SSR + (control)": "ssr:+", "SSR - (control)": "ssr:-",
    "PCB J7 S": "J7:S", "PCB J7 B": "J7:B", "PCB J7 GND": "J7:GND",
    "Steam Switch terminal 1": "steam1", "Steam Switch terminal 2": "steam2",
    "Brew Switch terminal 1": "brew1", "Brew Switch terminal 2": "brew2",
    # custom wiring, Classic
    "Switch Housing On/Off 7": "hs:On/Off 7", "Switch Housing On/Off P": "hs:On/Off P", "Switch Housing On/Off 8": "hs:On/Off 8",
    "Switch Housing Brew 1": "hs:Brew 1", "Switch Housing Brew P": "hs:Brew P",
    "Switch Housing Steam 3": "hs:Steam 3", "Switch Housing Steam P (left pole)": "hs:Steam P",
    "SSR load, right screw": "ssr:R", "SSR load, left screw": "ssr:L",
    "PCB J11 AC Line (L)": "J11:L", "PCB J12 Pump (P)": "J12:P", "PCB J13 Solenoid (3)": "J13:3", "PCB J10 AC Neutral (N)": "J10:N",
    "Pump terminal A (left spade)": "pump:A", "Pump terminal B (second spade)": "pump:B",
    "Solenoid left spade": "sol:L", "Solenoid right spade (neutral)": "sol:R", "Solenoid GND spade": "sol:gnd",
    "Stock Thermal Fuse, right end": "b:fuseR", "Stock Thermal Fuse, left end": "b:fuseL",
    "Boiler element pin TL (top-left)": "b:TL", "Boiler element pin TR (top-right)": "b:TR",
    "Boiler element pin BL (bottom-left)": "b:BL", "Boiler element pin BR (bottom-right)": "b:BR",
    "BN2 splice, side A": "s5:in", "BN2 splice, side B": "s5:out",
    "Pump Thermal Fuse lead, inline Spade 6.3mm": "inl", "inline Spade 6.3mm (joins R12)": "inl", "inline Spade 6.3mm (joins R11)": "inl",
    "Pump Thermal Fuse 110C, leg 1": "pf:in", "Pump Thermal Fuse 110C, leg 2": "pf:out",
    "Cup Heater Ground, lower spade": "cup", "Boiler GND tab": "b:gnd",
    # Plug-and-Play wiring
    "L2b, to the boiler lamp's X1a": "x1a:hx", "X1a, into L2b": "x1a:lamp",
    "L4b, to the lamps' X1b": "x1b:hx", "X1b, into L4b": "x1b:lamp", "X1c, onto N1f's tab": "sol:L",
    "L4b, left loose": "l4b",
    "N1a, on the pump fuse's P2b": "n1a:hx", "P2b, into N1a": "n1a:fuse", "N1a, on the pump fuse's lead": "pf:tab",
    "Pump Thermal Fuse 110C, lead 1": "pf:1", "Pump Thermal Fuse 110C, lead 2": "pf:2",
    # the Shelly add-on (Pro family, custom wiring)
    "Shelly L terminal": "sh:L", "Shelly N terminal": "sh:N", "Shelly O terminal": "sh:O", "Shelly SW terminal": "sh:SW",
    "BN2 S6 Shelly output splice (left side)": "s6:out", "BN2 S6 Shelly output splice (right side)": "s6:in",
}
# ends that name a splice or fuse without saying which side: the run that arrives takes one side, the run that leaves the other
SIDED = {"BN1.25 S1": "s1", "BN1.25 S2": "s2", "Pump Thermal Fuse 110C": "pf", "BN2 neutral splice": "sn"}
# the SSR load terminal on the stock-wiring drawings: Sb comes off the left screw, Sa off the right
SSR_LOAD = {"Sb": "ssr:L", "Sa": "ssr:R"}
CABLES = {
    "TC": ("Thermocouple to J4", [("tc", "J4:+"), ("tc", "J4:−")]),
    "PS": ("Pressure sensor to J6", [("ps:5V", "J6:5V"), ("ps:GND", "J6:GND"), ("ps:OUT", "J6:P")]),
    "SCR": ("Screen to J1", [("scr:GND", "J1:GND"), ("scr:RX", "J1:TX"), ("scr:TX", "J1:RX"), ("scr:5V", "J1:5V")]),
    "TOF": ("ToFnLED to J2, optional", [("tof", "J2:Q")]),
}


# the Classic's stock-wiring drawing names its housing spades the short way
END_GC = {"Brew sw 1": "hs:Brew 1"}


def resolve(end, role, run, fam="GCP"):
    if fam == "GC" and end in END_GC:
        return END_GC[end]
    if end in SIDED:
        return SIDED[end] + (":in" if role == "to" else ":out")
    if end == "SSR load terminal":
        return SSR_LOAD[run["id"]]
    return END.get(end)


# ---------- router ----------
class Router:
    def __init__(self, m, used=None):
        self.m = m
        self.nx, self.ny = W // G + 1, H // G + 1
        self.block = [[False] * self.ny for _ in range(self.nx)]
        self.owner = {}
        for (x0, y0, x1, y1, pid) in m.obs:
            for i in range(max(0, int(x0 // G)), min(self.nx, -int(-x1 // G) + 1)):
                for j in range(max(0, int(y0 // G)), min(self.ny, -int(-y1 // G) + 1)):
                    self.block[i][j] = True
                    self.owner.setdefault((i, j), set()).add(pid)
        for i in range(self.nx):
            for j in range(0, 3):
                self.block[i][j] = True
        self.occ = {}   # (i, j) -> list of (axis, run id, set of terminals, circuit)
        self.bends = {}  # (i, j) -> list of (run id, set of terminals): where a run turns
        self.soft = {}
        for (x0, y0, x1, y1, c) in m.soft:
            for i in range(max(0, int(x0 // G)), min(self.nx, int(x1 // G) + 1)):
                for j in range(max(0, int(y0 // G)), min(self.ny, int(y1 // G) + 1)):
                    self.soft[(i, j)] = self.soft.get((i, j), 0) + c
        # every terminal keeps its own clearance: the cells round it and its way out belong to the runs that end there
        self.stubs = {tn: self.stub(tn) for tn in m.term}
        self.own = {}
        for tn, (cells, _) in self.stubs.items():
            i, j = cells[0]
            zone = {(i + a, j + b) for a in (-1, 0, 1) for b in (-1, 0, 1)}
            if used is None or tn in used:
                zone |= set(cells)
            self.own[tn] = zone
        self.keep = {}
        for tn, zone in self.own.items():
            for c in zone:
                self.keep.setdefault(c, set()).add(tn)
        self.near = {}
        for c, tns in self.keep.items():
            for (a, b) in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                n = (c[0] + a, c[1] + b)
                self.near.setdefault(n, set()).update(tns)
        self.fallback = []

    def stub(self, tn):
        """leave a terminal straight out of its part until clear of every obstacle; returns the cells"""
        x, y, d, part = self.m.term[tn]
        dx, dy = {"u": (0, -1), "d": (0, 1), "l": (-1, 0), "r": (1, 0)}[d]
        i, j = round(x / G), round(y / G)
        cells = [(i, j)]
        n = 0
        while True:
            i += dx
            j += dy
            n += 1
            cells.append((i, j))
            if n >= 3 and (not self.block[i][j] or part not in self.owner.get((i, j), ())):
                break
            if n > 40:
                break
        return cells, (dx, dy)

    def cost(self, cell, axis, nets, grp):
        c = self.soft.get(cell, 0)
        for (ax, rid, ts, g) in self.occ.get(cell, ()):
            if ts & nets:
                c += 0.15
            elif ax == axis:
                c += 14.0
            else:
                c += 9.0 if g == grp else 5.0  # two wires of one colour crossing are the easiest to misread
        for (rid, ts) in self.bends.get(cell, ()):
            if not ts & nets:
                c += 8.0  # crossing right at another wire's corner reads like a junction
        if self.near.get(cell, set()) - nets:
            c += 6
        return c

    def route(self, a, b, rid, grp=""):
        try:
            return self._route(a, b, rid, grp, hard=True)
        except RuntimeError:
            self.fallback.append(rid)
            return self._route(a, b, rid, grp, hard=False)

    def occupy(self, rid, pts):
        """take the cells along an already-routed wire (another map's), so the wires routed now keep off it"""
        nets = {"occ:" + rid}
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            i0, j0, i1, j1 = round(x0 / G), round(y0 / G), round(x1 / G), round(y1 / G)
            axis = "h" if j0 == j1 else "v"
            n = max(abs(i1 - i0), abs(j1 - j0))
            for k in range(n + 1):
                c = (i0 + (i1 - i0) * k // max(n, 1), j0 + (j1 - j0) * k // max(n, 1))
                self.occ.setdefault(c, []).append((axis, rid, nets, "T"))

    def unroute(self, rid):
        for d in (self.occ, self.bends):
            for c in list(d):
                keep = [e for e in d[c] if e[1 if d is self.occ else 0] != rid]
                if keep:
                    d[c] = keep
                else:
                    del d[c]

    def _route(self, a, b, rid, grp, hard):
        ca, da = self.stubs[a]
        cb, db = self.stubs[b]
        nets = {a, b}
        mine = self.own[a] | self.own[b]
        start, goal = ca[-1], cb[-1]
        dirs = ((1, 0), (-1, 0), (0, 1), (0, -1))
        sd = dirs.index(da)
        gd = dirs.index((-db[0], -db[1]))  # arrive moving toward the goal stub's terminal
        openq = [(0, 0, start, sd)]
        best = {(start, sd): 0}
        prev = {}
        endstate = None
        while openq:
            f, g, cell, di = heapq.heappop(openq)
            if cell == goal:
                endstate = (cell, di)
                break
            if g > best.get((cell, di), 1e18):
                continue
            for nd, (dx, dy) in enumerate(dirs):
                if (dx, dy) == (-dirs[di][0], -dirs[di][1]):
                    continue
                ni, nj = cell[0] + dx, cell[1] + dy
                if not (0 <= ni < self.nx and 0 <= nj < self.ny):
                    continue
                if self.block[ni][nj] and (ni, nj) != goal:
                    continue
                kept = (ni, nj) in self.keep and (ni, nj) not in mine
                if kept and hard:
                    continue
                axis = "h" if dx else "v"
                step = 1 + self.cost((ni, nj), axis, nets, grp) + (4 if nd != di else 0) + (40 if kept else 0)
                if (ni, nj) == goal and nd != gd:
                    step += 6
                ng = g + step
                if ng < best.get(((ni, nj), nd), 1e18):
                    best[((ni, nj), nd)] = ng
                    prev[((ni, nj), nd)] = (cell, di)
                    h = abs(ni - goal[0]) + abs(nj - goal[1])
                    heapq.heappush(openq, (ng + h, ng, (ni, nj), nd))
        if not endstate:
            raise RuntimeError(f"{self.m.key}: no route for {rid} ({a} to {b})")
        path = [endstate[0]]
        st = endstate
        while st in prev:
            st = prev[st]
            path.append(st[0])
        path.reverse()
        cells = ca + path[1:] + list(reversed(cb[:-1]))
        for k in range(1, len(cells)):
            (i0, j0), (i1, j1) = cells[k - 1], cells[k]
            axis = "h" if i0 != i1 else "v"
            for c in ((i0, j0), (i1, j1)):
                self.occ.setdefault(c, []).append((axis, rid, nets, grp))
        for k in range(1, len(cells) - 1):
            (i0, j0), (i1, j1), (i2, j2) = cells[k - 1], cells[k], cells[k + 1]
            if (i1 - i0, j1 - j0) != (i2 - i1, j2 - j1):
                self.bends.setdefault(cells[k], []).append((rid, nets))
        # exact terminal points at the ends, grid in between
        pts = [(c[0] * G, c[1] * G) for c in cells]
        ax, ay = self.m.term[a][:2]
        bx, by = self.m.term[b][:2]
        pts[0] = (ax, ay)
        pts[-1] = (bx, by)
        pts = straighten(pts)
        return pts


def straighten(pts):
    """keep the ends exact: nudge the neighbouring points so every segment stays horizontal or vertical, then drop
    points in the middle of straight runs"""
    if len(pts) > 2:
        (x0, y0), (x1, y1) = pts[0], pts[1]
        if pts[1][0] == pts[2][0]:  # second segment vertical, so the first is horizontal
            pts[1] = (x1, y0)
        else:
            pts[1] = (x0, y1)
        (xa, ya), (xb, yb) = pts[-1], pts[-2]
        if pts[-2][0] == pts[-3][0]:
            pts[-2] = (xb, ya)
        else:
            pts[-2] = (xa, yb)
    out = [pts[0]]
    for p in pts[1:]:
        if p == out[-1]:
            continue
        if len(out) >= 2 and (out[-2][0] == out[-1][0] == p[0] or out[-2][1] == out[-1][1] == p[1]):
            out[-1] = p
        else:
            out.append(p)
    return out


def d_of(pts):
    s = f"M{pts[0][0]:g},{pts[0][1]:g}"
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        s += f" H{x1:g}" if y0 == y1 else (f" V{y1:g}" if x0 == x1 else f" L{x1:g},{y1:g}")
    return s


WIRECOL = {"red": "#C2412F", "orange": "#E08A1E", "blue": "#2F5FB3", "green": "#2D7A4C", "white": "#F4F4F2", "black": "#1B1D20",
           "yellow": "#E3C21A", "purple": "#7A4FC0", "brown": "#7A4A2A", "gray": "#8C939A", "magenta": "#C2389B"}


def build_variant(key, v):
    flags = {f["id"]: f["l1"] + "; " + f["l2"] for f in v.get("flags", [])}
    si = v["path"] == "SI"
    title = v["name"]
    if not si:
        m = layout_pnp(key, title, v["fam"], v["volts"], sh=bool(v.get("shelly")))
    elif v["fam"] == "GCP":
        m = layout_gcp(key, title, si, flags, sh=bool(v.get("shelly")))
    else:
        m = layout_gc(key, title, si, flags, v["volts"])
    runs = []
    missing = []
    for run in v["runs"]:
        a = resolve(run["frm"], "frm", run, v["fam"])
        b = resolve(run["to"], "to", run, v["fam"])
        for end, t in ((run["frm"], a), (run["to"], b)):
            if not t or t not in m.term:
                missing.append(f'{key} {run["id"]}: "{end}" -> {t}')
        runs.append((run, a, b))
    if missing:
        raise SystemExit("unplaced ends:\n  " + "\n  ".join(missing))
    piggyback_note(m, runs)
    used = {t for _, a, b in runs for t in (a, b)} | {t for fa, fb, _ in m.links for t in (fa, fa + "~", fb)}
    if v.get("cables"):
        used |= {t for _, legs in CABLES.values() for leg in legs for t in leg}
    r = Router(m, used)
    order = {"H": 0, "L": 1, "N": 2, "E": 3, "LV": 4, "LVG": 4}
    def dist(x):
        (ax, ay), (bx, by) = m.term[x[1]][:2], m.term[x[2]][:2]
        return abs(ax - bx) + abs(ay - by)
    # everything to draw, in routing order: (key, from, to, circuit)
    jobs = [(run["id"], a, b, run["sys"]) for run, a, b in sorted(runs, key=lambda x: (order.get(x[0]["sys"], 5), dist(x)))]
    lmap = []
    for (fa, fb, moved) in m.links:
        fa = fa + "~" if fa + "~" in m.term else fa
        lmap.append((fa, fb, moved))
        jobs.append(("stock:" + fa, fa, fb, "STK"))
    if v.get("cables"):
        for cid, (nm, legs) in CABLES.items():
            jobs += [(f"{cid}#{i}", a, b, "S") for i, (a, b) in enumerate(legs)]
    got = {}
    for jid, a, b, grp in jobs:
        got[jid] = r.route(a, b, jid, grp)
    # then route each again with all the others in place, so the first ones drawn see the last ones
    for _ in range(2):
        r.fallback = []
        for jid, a, b, grp in jobs:
            r.unroute(jid)
            got[jid] = r.route(a, b, jid, grp)
    if r.fallback:
        print(f"  {key}: squeezed past another terminal: {', '.join(r.fallback)}")
    paths = {run["id"]: got[run["id"]] for run, _, _ in runs}
    m.routed_links = [(fa, fb, moved, got["stock:" + fa]) for fa, fb, moved in lmap]
    cab = {}
    if v.get("cables"):
        for cid, (nm, legs) in CABLES.items():
            cab[cid] = [got[f"{cid}#{i}"] for i in range(len(legs))]
    return m, runs, paths, cab


def place_tags(m, runs, paths, cab):
    tags = {}
    taken = [(x0, y0, x1, y1) for (_, _, _, _, (x0, y0, x1, y1)) in m.parts]
    def free(x, y, w):
        bb = (x - w / 2 - 3, y - 11, x + w / 2 + 3, y + 11)
        for t in taken:
            if bb[0] < t[2] and bb[2] > t[0] and bb[1] < t[3] and bb[3] > t[1]:
                return False
        return True
    items = [(run["id"], [paths[run["id"]]]) for run, _, _ in runs] + [(cid, legs) for cid, legs in cab.items()]
    for rid, legs in items:
        w = 8 + 7 * len(rid)
        segs = []
        for pts in legs:
            for p, q in zip(pts, pts[1:]):
                segs.append((abs(p[0] - q[0]) + abs(p[1] - q[1]), p, q))
        segs.sort(key=lambda s: -s[0])
        spot = None
        for ln, p, q in segs:
            for f in (0.5, 0.35, 0.65, 0.2, 0.8, 0.1, 0.9):
                x, y = p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f
                if free(x, y, w):
                    spot = (x, y)
                    break
            if spot:
                break
        if not spot:
            ln, p, q = segs[0]
            spot = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
        tags[rid] = spot
        taken.append((spot[0] - w / 2, spot[1] - 9, spot[0] + w / 2, spot[1] + 9))
    return tags


def svg_variant(key, v):
    m, runs, paths, cab = build_variant(key, v)
    tags = place_tags(m, runs, paths, cab)
    o = [f'<svg viewBox="0 0 {W} {H}" class="dia" data-map="{key}" role="img" aria-labelledby="t-{key}" xmlns="http://www.w3.org/2000/svg">']
    o.append(f'<title id="t-{key}">Wiring map: {esc(v["name"])}. Parts are placed as the official schematic places them; tap a wire or a part.</title>')
    o.append('<g class="parts">')
    o.extend(p[3] for p in m.parts)
    o.append('</g><g class="stocks">')
    for (fa, fb, moved, pts) in getattr(m, "routed_links", []):
        o.append(f'<path d="{d_of(pts)}" class="stk{" moved" if moved else ""}" data-part="{m.term[fa][3]}" data-to="{m.term[fb][3]}"/>')
    o.append('</g><g class="wires">')
    seq = sorted(runs, key=lambda x: {"LV": 0, "LVG": 0, "E": 1, "N": 2, "L": 3, "H": 4}.get(x[0]["sys"], 0))
    for cid, legs in cab.items():
        o.append(f'<g class="run s-S cab" data-run="{cid}" style="--wc:#5CC3C9">')
        for k in ("case", "halo", "wire", "flow", "hit"):
            for pts in legs:
                o.append(f'<path d="{d_of(pts)}" class="{k}"/>')
        o.append('</g>')
    for run, a, b in seq:
        pts = paths[run["id"]]
        col = WIRECOL.get((run.get("color") or "").lower(), "#8C939A")
        opt = " opt" if run.get("opt") else ""
        o.append(f'<g class="run s-{run["sys"]}{opt}" data-run="{esc(run["id"])}" data-a="{esc(m.term[a][3])}" data-b="{esc(m.term[b][3])}" style="--wc:{col}">')
        d = d_of(pts)
        for k in ("case", "halo", "wire", "flow", "hit"):
            o.append(f'<path d="{d}" class="{k}"/>')
        o.append('</g>')
    o.append('</g><g class="tags">')
    allsys = {run["id"]: run["sys"] for run, _, _ in runs}
    for rid, (x, y) in tags.items():
        w = 8 + 7 * len(rid)
        sysc = allsys.get(rid, "S")
        opt = " opt" if any(run["id"] == rid and run.get("opt") for run, _, _ in runs) else ""
        o.append(f'<g class="tag s-{sysc}{opt}" data-run="{esc(rid)}"><rect x="{x - w / 2:g}" y="{y - 8:g}" width="{w}" height="16" rx="4"/>'
                 f'<text x="{x:g}" y="{y + 3.6:g}" text-anchor="middle">{esc(rid)}</text></g>')
    o.append('</g></svg>')
    parts = {p[0]: {"name": p[1], "note": p[2]} for p in m.parts}
    ends = {run["id"]: [m.term[a][3], m.term[b][3]] for run, a, b in runs}
    m.run_terms = [(run["id"], a, b) for run, a, b in runs]
    for cid, legs in cab.items():
        ends[cid] = [m.term[CABLES[cid][1][0][0]][3], "pcb"]
    return "".join(o), parts, ends, paths, m


# ---------- out of the box: the factory harness (factory-data.json) ----------
# Where the machine's own parts sit on each kind of map, so the Out of the box view lines up part for part with the
# map it turns into (main() checks it), plus the factory-only parts: the two thermostats and the factory's crimp splices.
FAC_AT = {
    ("GCP", "SI"): {"cup": (680, 760), "sol": (656, 392), "chassis": (680, 560), "sock": (544, 760), "pump": (824, 600),
                    "bt": (234, 558, "u"), "st": (404, 692, "r"),
                    "J": {"J0": (872, 576), "J1": (776, 232), "J2": (584, 232), "J3": (432, 616), "J4": (312, 232),
                          "J5": (72, 632), "J6": (72, 760)}},
    ("GCP", "CW"): {"cup": (48, 304), "sol": (760, 352), "chassis": (896, 408), "sock": (744, 712), "pump": (920, 632),
                    "bt": (234, 558, "u"), "st": (356, 692, "r"),
                    "J": {"J0": (872, 584), "J1": (776, 232), "J2": (584, 232), "J3": (464, 616), "J4": (312, 232),
                          "J5": (72, 632), "J6": (72, 760)}},
    # the Classic: no crimp splices (two wires share a connector instead), the lamps inside the switch housing
    ("GC", "SI"): {"cup": (680, 760), "sol": (656, 392), "sock": (544, 760), "pump": (824, 600),
                   "bt": (234, 558, "u"), "st": (404, 692, "r"), "lamps": (472, 896), "J": {}},
    ("GC", "CW"): {"cup": (48, 304), "sol": (760, 352), "sock": (744, 712), "pump": (920, 632),
                   "bt": (234, 558, "u"), "st": (356, 692, "r"), "lamps": (536, 896), "J": {}},
}
FAC_COL = dict(WIRECOL, grey="#8C939A", yellowgreen="#7DA82E", lightblue="#4A9BE0")
GC_FAC_USED = {"Brew 1", "Brew P", "Brew 2", "Steam 3", "Steam P", "Spare P", "Spare 6", "On/Off 7", "On/Off P", "On/Off 8"}


def fac_thermostat(m, pid, name, cx, cy, d, note):
    """a stock thermostat: a hexagon on the boiler and its two spades, both leaving toward d (u or r)"""
    s = (f'<polygon points="{cx - 8},{cy - 13} {cx + 8},{cy - 13} {cx + 15},{cy} {cx + 8},{cy + 13} {cx - 8},{cy + 13} {cx - 15},{cy}" class="term"/>'
         f'<circle cx="{cx}" cy="{cy}" r="4" class="inner"/>')
    if d == "u":
        pts = ((cx - 8, cy - 20), (cx + 8, cy - 20))
        s += spade(cx - 8, cy - 15, 7, 10) + spade(cx + 8, cy - 15, 7, 10)
        s += text(cx - 22, cy - 10, name, "tiny ring", "end")
        bb = (cx - 16, cy - 22, cx + 16, cy + 14)
    else:
        pts = ((cx + 20, cy - 7), (cx + 20, cy + 7))
        s += spade(cx + 16, cy - 7, 10, 7) + spade(cx + 16, cy + 7, 10, 7)
        w1, w2 = name.split(" ", 1)
        s += text(cx, cy + 28, w1, "tiny ring") + text(cx, cy + 40, w2, "tiny ring")
        bb = (cx - 16, cy - 14, cx + 22, cy + 14)
    for suf, (x, y) in zip(("a", "b"), pts):
        m.t(f"{pid}:{suf}", x, y, d, pid)
    m.part(pid, name, s, bb, note=note)


def fac_splice(m, jid, name, x, y):
    """one of the factory's crimp splices: a short sleeve that joins several wires, drawn as on Gaggia's diagram"""
    s = (f'<rect x="{x - 12}" y="{y - 6}" width="24" height="12" rx="2" class="fsp"/>'
         + "".join(f'<line x1="{x + dx}" y1="{y - 6}" x2="{x + dx}" y2="{y + 6}" class="fspl"/>' for dx in (-6, 0, 6)))
    m.t(jid + ":a", x - 16, y, "l", jid)
    m.t(jid + ":b", x + 16, y, "r", jid)
    m.part(jid, name, s, (x - 14, y - 8, x + 14, y + 8))


def fac_chassis(m, x, y):
    s = (f'<path d="M{x - 24},{y - 16} l8,8 h12 v-8 h8 v8 h12 l8,-8" class="lead"/>' + spade(x - 8, y, 9, 16) + spade(x + 8, y, 9, 16)
         + text(x, y - 24, "Chassis ground", "tiny"))
    m.t("chassis", x - 8, y + 8, "d", "chassis")
    m.t("chassis:b", x + 8, y + 8, "d", "chassis")
    m.part("chassis", "Chassis ground", s, (x - 42, y - 34, x + 42, y + 8))


def fac_cup(m, at):
    x, y = at
    s = (f'<path d="M{x},{y + 24} L{x + 128},{y} V{y + 112} L{x},{y + 88} Z" class="box"/>'
         + spade(x + 120, y + 52, 18, 9) + spade(x + 120, y + 80, 18, 9)
         + text(x + 56, y + 52, "Cup warmer", "nm") + text(x + 56, y + 66, "ground spades", "tiny"))
    m.t("cup:a", x + 128, y + 52, "r", "cup")
    m.t("cup", x + 128, y + 80, "r", "cup")
    m.part("cup", "Cup warmer ground", s, (x, y, x + 128, y + 112))


FAC_PART_NOTE = {
    "bt": "Out on every Gaggiuino install: the thermocouple goes in its hole, and the PCB takes over brew temperature.",
    "st": "On stock wiring it can stay, unplugged, or come out. On Plug-and-Play wiring the 185 °C resettable fuse goes in its hole.",
}
MACHINE_PARTS = {"lampS", "lampB", "lampP", "swS", "swB", "swP", "housing", "boiler", "pump", "sol", "chassis", "sock", "cup"}
# what each machine part does as it leaves the factory, for its card in the Out of the box view (the install map's
# own part notes describe the finished install, so they aren't used there)
FAC_NOTES = {
    "lampS": "Across the steam thermostat, so it lights once the boiler reaches steam temperature.",
    "lampB": "Across the brew thermostat, so it lights once the boiler reaches brew temperature.",
    "lampP": "Between switched line and neutral, so it lights while the machine is on.",
    "swP": "It breaks both line (spades 4 and 5) and neutral (spades 1 and 2).",
    "swB": "It joins line from after the thermal fuse (spade 4) to the 3-way valve's feed (spade 5), which also feeds the pump.",
    "swS": "Steam off, it completes the 3-way valve's return to neutral. Steam on, it bypasses the brew thermostat, so the boiler heats to the steam thermostat's setting.",
    "housing": "Brew, steam and power rockers in one block, with the boiler lamp inside across brew P(1-2) and 2, and the power lamp across on/off P and 8.",
    "boiler120": "Two elements in parallel, with the 184 °C thermal fuse in series.",
    "boiler230": "Two elements in series, linked TL to BL, with the 184 °C thermal fuse in series.",
    "sol": "The 3-way solenoid valve. It opens while the brew switch is on with steam off.",
    "sock": "The IEC inlet: line, neutral and earth come in here.",
    "sock-noearth": "The IEC inlet. Most 120 V Classics have a two-pole one with no earth pin, so only line and neutral come in.",
    "cup": "The cup warmer plate's earth spades.",
    "cup-noearth": "The cup warmer plate's earth spades. Most 120 V Classics left the factory with no earth wire, so none lands here: the grounding retrofit adds one.",
    "chassis": "Two earth spades on the frame.",
    "pump-nofuse": "This drawing shows no pump fuse. Connector F, on spade B, joins two neutral wires.",
}


def factory_map(key, v, hz, tm=None, troutes=()):
    """the machine as it leaves the factory, on the layout of the map it turns into. For a stock-wiring map, tm is that
    map and troutes its routes: its Gaggiuino parts and new runs are kept clear, so a factory wire that stays sits where
    it will on the finished map."""
    fam, path = v["fam"], v["path"]
    at = FAC_AT[(fam, path)]
    m = Map(key + "-factory", hz["name"])
    if fam == "GCP":
        lamp(m, "lampS", "Steam lamp", "steam temperature", 360, [("lampS:A", "A"), ("lampS:B", "B")])
        rocker(m, "swS", "Steam switch", "DPDT · view: back", 424, "steam", (2, 3, 4, 5))
        lamp(m, "lampB", "Brew lamp", "brew temperature", 568, [("lampB:A", "A"), ("lampB:B", "B")])
        rocker(m, "swB", "Brew switch", "DPST · view: back", 616, "brew", (4, 5))
        lamp(m, "lampP", "Power lamp", "", 760, [("lampP:A", "A"), ("lampP:B", "B")])
        rocker(m, "swP", "Power switch", "DPST · view: back", 808, "pwr", (1, 2, 4, 5))
        fac_chassis(m, *at["chassis"])
    else:
        lx, px = at["lamps"]
        il = box(lx, 64, 56, 96, "opt", 6) + text(lx + 28, 40, "Boiler lamp", "nm") + text(lx + 28, 53, "inside the housing", "tiny")
        m.part("lampB", "Internal boiler lamp", il, (lx - 8, 24, lx + 64, 160), obs=[(lx, 24, lx + 56, 56)],
               note="Inside the switch housing, wired across brew P(1-2) and 2 (dotted on the drawing). It lights once the boiler is up to temperature.")
        # the factory harness leaves spade 1 toward P(5-6), not toward the PCB as the install's map does
        housing(m, 616, GC_FAC_USED, exits={"Brew": ("r", "r", "l"), "Steam": ("r", "l", "r"), "": ("r", "r", "r"), "On/Off": ("r", "r", "r")})
        ip = box(px, 64, 56, 96, "opt", 6) + text(px + 28, 40, "Power lamp", "nm") + text(px + 28, 53, "inside the housing", "tiny")
        m.part("lampP", "Internal power lamp", ip, (px - 8, 24, px + 64, 160), obs=[(px, 24, px + 56, 56)],
               note="Inside the switch housing, wired across on/off P and 8 (dotted on the drawing). It lights while the machine is on.")
    fac_cup(m, at["cup"])
    boiler(m)
    bx, by, bd = at["bt"]
    fac_thermostat(m, "bt", "Brew thermostat", bx, by, bd, FAC_PART_NOTE["bt"])
    sx, sy, sd = at["st"]
    fac_thermostat(m, "st", "Steam thermostat", sx, sy, sd, FAC_PART_NOTE["st"])
    solenoid(m, *at["sol"], gnd_down=(fam == "GC" and path == "SI"))
    socket(m, *at["sock"])
    fused = not (fam == "GC" and v["volts"] == 230)
    pump(m, *at["pump"], fam, si=True, fuse=fused)
    if fused:
        # the fuse's own lead to spade B: Pa on the stock-wiring drawings
        x0, y0 = at["pump"]
        i = next(i for i, p in enumerate(m.parts) if p[0] == "pump")
        pid, nm, _, g, bb = m.parts[i]
        lead = f'<path d="M{x0 + 60},{y0 + 30} H{x0 + 48} V{y0 + 24}" class="lead"/>'
        other = "ends in connector F, which joins two wires" if fam == "GC" else "runs to factory splice J0"
        m.parts[i] = (pid, nm, f"The fuse's own lead plugs onto spade B (Pa, from its fuse). Its other lead {other}.",
                      g[:g.rindex('<rect x="')] + lead + g[g.rindex('<rect x="'):], bb)  # over the pump's body, under its tap target
    for jid, (x, y) in at["J"].items():
        if jid in hz["junctions"]:
            fac_splice(m, jid, hz["junctions"][jid], x, y)
    earthed = any(r["sys"] == "E" for r in hz["runs"])
    for i, (pid, nm, note, g, bb) in enumerate(m.parts):
        if note:
            continue
        k = {"boiler": "boiler" + str(v["volts"]), "cup": "cup" if earthed else "cup-noearth", "sock": "sock" if earthed else "sock-noearth",
             "pump": "pump" if fused else "pump-nofuse"}.get(pid, pid)
        if k in FAC_NOTES:
            m.parts[i] = (pid, nm, FAC_NOTES[k], g, bb)
    if tm is not None:
        # the stock-wiring map's own parts, kept clear but not drawn
        for (pid, _, _, _, bb) in tm.parts:
            if pid not in MACHINE_PARTS:
                m.obs.append(tuple(bb) + ("ghost",))

    def xy(t):
        return at["J"][t] if t in hz["junctions"] else m.term[t][:2]

    def end(t, other):
        """a wire takes the side of a splice that faces its other end"""
        if t in hz["junctions"]:
            return t + (":a" if xy(other)[0] < at["J"][t][0] else ":b")
        return t

    runs = []
    missing = []
    for r in hz["runs"]:
        a, b = end(r["a"], r["b"]), end(r["b"], r["a"])
        for t in (a, b):
            if t not in m.term:
                missing.append(f"{key} factory {r['id']}: {t}")
        runs.append((r, a, b))
    if missing:
        raise SystemExit("unplaced factory ends:\n  " + "\n  ".join(missing))
    used = {t for _, a, b in runs for t in (a, b)}
    rt = Router(m, used)
    for rid, pts in troutes:
        rt.occupy(rid, pts)
    order = {"L": 0, "H": 1, "N": 2, "E": 3, "LMP": 4}

    def dist(x):
        (ax, ay), (bx2, by2) = m.term[x[1]][:2], m.term[x[2]][:2]
        return abs(ax - bx2) + abs(ay - by2)
    jobs = [(r["id"], a, b, r["sys"]) for r, a, b in sorted(runs, key=lambda x: (order.get(x[0]["sys"], 5), dist(x)))]
    got = {}
    for jid, a, b, grp in jobs:
        got[jid] = rt.route(a, b, jid, grp)
    for _ in range(2):
        rt.fallback = []
        for jid, a, b, grp in jobs:
            rt.unroute(jid)
            got[jid] = rt.route(a, b, jid, grp)
    if rt.fallback:
        print(f"  {key} factory: squeezed past another terminal: {', '.join(rt.fallback)}")
    return m, runs, got


def fac_term_name(m, t):
    """a terminal in words, for the factory wire's card"""
    names = {"sock:L": "Power socket, L", "sock:N": "Power socket, N", "sock:G": "Power socket, earth",
             "b:fuseL": "184 °C thermal fuse", "b:fuseR": "184 °C thermal fuse", "b:gnd": "Boiler earth spade",
             "b:TL": "Element pin TL", "b:TR": "Element pin TR", "b:BL": "Element pin BL", "b:BR": "Element pin BR",
             "bt:a": "Brew thermostat", "bt:b": "Brew thermostat", "st:a": "Steam thermostat", "st:b": "Steam thermostat",
             "pump:A": "Pump spade", "pump:B": "Pump spade", "pf:out": "Pump's 110 °C fuse lead", "pf:in": "Pump's 110 °C fuse",
             "sol:L": "3-way valve, left spade", "sol:R": "3-way valve, right spade", "sol:gnd": "3-way valve earth spade",
             "cup": "Cup warmer earth spade", "cup:a": "Cup warmer earth spade", "chassis": "Chassis earth spade",
             "chassis:b": "Chassis earth spade"}
    if t in names:
        return names[t]
    for pre, nm in (("steam", "Steam switch, spade "), ("brew", "Brew switch, spade "), ("pwr", "Power switch, spade ")):
        if t.startswith(pre) and t[len(pre):].isdigit():
            return nm + t[len(pre):]
    if t.startswith("hs:"):
        sec, sp = t[3:].rsplit(" ", 1)
        if sp == "P":
            sp = {"Brew": "P(1-2)", "Steam": "P(3-4)", "Spare": "P(5-6)"}.get(sec, "P")
        return "Switch housing, " + {"Brew": "brew", "Steam": "steam", "Spare": "steam", "On/Off": "on/off"}[sec] + " " + sp
    for lp, nm in (("lampS:", "Steam lamp lead"), ("lampB:", "Brew lamp lead"), ("lampP:", "Power lamp lead")):
        if t.startswith(lp):
            return nm
    if t[:1] == "J" and t.split(":")[0][1:].isdigit():
        return "Factory splice " + t.split(":")[0]
    return t


def svg_factory(key, v, hz, m, runs, paths):
    fid = "fac-" + hz["id"] + "-" + v["path"]
    o = [f'<svg viewBox="0 0 {W} {H}" class="dia fac" data-map="{fid}" role="img" aria-labelledby="t-{fid}" xmlns="http://www.w3.org/2000/svg">']
    o.append(f'<title id="t-{fid}">Out of the box: {esc(hz["name"])}. Every factory wire, drawn from the official docs\' drawing of the stock machine; tap a wire or a part.</title>')
    o.append('<g class="parts">')
    o.extend(p[3] for p in m.parts)
    o.append('</g><g class="wires">')
    seq = sorted(runs, key=lambda x: {"LMP": 0, "E": 1, "N": 2, "H": 3, "L": 4}.get(x[0]["sys"], 0))
    for r, a, b in seq:
        col = FAC_COL.get(r["color"], "#8C939A")
        o.append(f'<g class="run s-{r["sys"]} fw" data-run="{esc(r["id"])}" data-a="{esc(m.term[a][3])}" data-b="{esc(m.term[b][3])}" style="--wc:{col}">')
        d = d_of(paths[r["id"]])
        for k in ("case", "halo", "wire", "flow", "hit"):
            o.append(f'<path d="{d}" class="{k}"/>')
        o.append('</g>')
    o.append('</g></svg>')
    meta = {}
    for r, a, b in runs:
        meta[r["id"]] = {"color": r["color"], "sys": r["sys"], "what": r.get("what", ""), "lab": r.get("lab", ["", ""]),
                         "frm": fac_term_name(m, a), "to": fac_term_name(m, b), "n": [r["a"], r["b"]]}
    parts = {p[0]: {"name": p[1], "note": p[2]} for p in m.parts}
    ends = {r["id"]: [m.term[a][3], m.term[b][3]] for r, a, b in runs}
    return "".join(o), meta, parts, ends


def factory_for(key, v, fd, tm, tpaths):
    """the Out of the box view for one schematic, and what the animation changes: go (factory wires that come out),
    stay (the ones a stock-wiring install leaves alone), out (factory-only parts that leave), keep (ones that stay)"""
    fv = fd["variants"].get(v.get("base", key))
    if not fv:
        return None
    hz = dict(fd["harness"][fv["harness"]], id=fv["harness"])
    si = v["path"] == "SI"
    troutes = []
    if si:
        troutes = [(rid, pts) for rid, pts in tpaths.items()] + [("stock:" + fa, pts) for fa, fb, mv, pts in tm.routed_links]
    m, runs, got = factory_map(key, v, hz, tm if si else None, troutes)
    svg, meta, parts, ends = svg_factory(key, v, hz, m, runs, got)
    # every machine part sits exactly where the map it turns into has it
    tb = {p[0]: p[4] for p in tm.parts}
    for p in m.parts:
        if p[0] in MACHINE_PARTS and p[0] in tb and p[0] not in ("boiler", "pump", "lampB", "lampP", "lampS"):
            assert tuple(tb[p[0]]) == tuple(p[4]), f"{key}: factory {p[0]} at {p[4]}, map has it at {tb[p[0]]}"
    if si:
        moves = set(fv.get("moves", []))
        go = [r["id"] for r, a, b in runs if any(l in moves for l in r.get("lab", []) if l)]
        stay = [r["id"] for r, a, b in runs if r["id"] not in go]
        out = list(fv.get("out", ["bt"])) + ["st"]
        keep = [p for p in hz["junctions"]]
    else:
        go = [r["id"] for r, a, b in runs]
        stay = []
        out = ["bt", "st"] + [p for p in hz["junctions"]]
        keep = []
    rel = fac_relations(v, hz, m, runs, tm, fv, si)
    return {"svg": svg, "runs": meta, "parts": parts, "ends": ends, "name": hz["name"], "src": hz["src"], "rel": rel,
            "srcname": hz["srcname"], "noearth": hz.get("noearth", ""), "go": go, "stay": stay, "out": out, "keep": keep,
            "moves": sorted(fv.get("moves", [])) if si else [], "becomes": {} if si else fv.get("becomes", {})}


def fac_relations(v, hz, fm, fruns, tm, fv, si):
    """for each factory wire, what the install puts at each of its ends: for the Out of the box view's Compare.
    Ends are matched by terminal name, since the factory view is drawn with the same parts on the same layout. Each
    end: t (the terminal in words), k (term, splice, bt, st, fuse or pfuse), now (the new runs that land there after
    the install). On stock wiring, mv lists each stock connector on the wire that moves and the runs it ends up on;
    on Plug-and-Play wiring, nb is the harness run a factory lead stays on as (its becomes)."""
    at = {}
    for rid, a, b in getattr(tm, "run_terms", []):
        for t in (a, b):
            at.setdefault(t, []).append(rid)
    for cid, (nm, legs) in (CABLES.items() if v.get("cables") else []):
        for leg in legs:
            at.setdefault(leg[0], []).append(cid) if cid not in at.get(leg[0], []) else None
    fuse_runs = sorted({rid for t in ("rf:L", "rf:R") for rid in at.get(t, [])})
    moves = set(fv.get("moves", [])) if si else set()
    becomes = {} if si else fv.get("becomes", {})
    rel = {}
    for r, a, b in fruns:
        ends = []
        for t in (a, b):
            part = fm.term[t][3]
            if part in hz["junctions"]:
                e = {"t": "Factory splice " + part, "k": "splice", "now": []}
            elif part in ("bt", "st"):
                e = {"t": fac_term_name(fm, t), "k": part, "now": []}
            elif t in ("b:fuseL", "b:fuseR") and not si:
                e = {"t": fac_term_name(fm, t), "k": "fuse", "now": fuse_runs}
            elif t in ("pf:out", "pf:in") and not si:
                e = {"t": fac_term_name(fm, t), "k": "pfuse", "now": sorted({x for tt in ("pf:1", "pf:2", "pf:tab") for x in at.get(tt, [])})}
            else:
                # the factory's second earth spade on the chassis and the cup warmer is the same point as the map's one
                tt = {"chassis:b": "chassis", "cup:a": "cup"}.get(t, t)
                now = at.get(t, []) + at.get(tt, [])
                if not si and t == "pump:B":
                    now += at.get("pf:tab", [])  # the harness's pump fuse tab sits on spade B
                e = {"t": fac_term_name(fm, t), "k": "term", "now": list(dict.fromkeys(now))}
            ends.append(e)
        if si:
            # a stock connector that stays on its spade can take a new wire piggybacked on it (N on F, on the 230 V Classic)
            for i, lab in enumerate(r.get("lab", ["", ""])):
                if lab and lab not in moves and ends[i]["k"] == "term":
                    ends[i]["now"] = list(dict.fromkeys(ends[i]["now"] + at.get("f:" + lab, []) + at.get("f:" + lab + "~", [])))
        o = {"ends": ends}
        if si:
            mv = []
            for i, lab in enumerate(r.get("lab", ["", ""])):
                if lab and lab in moves:
                    note = next((pp[2] for pp in tm.parts if pp[0] == "f:" + lab), "")
                    mv.append({"lab": lab, "end": i, "to": list(at.get("f:" + lab, []) + at.get("f:" + lab + "~", [])), "note": note})
            if mv:
                o["mv"] = mv
        elif r["id"] in becomes:
            o["nb"] = becomes[r["id"]]
        rel[r["id"]] = o
    return rel


def main():
    import addons
    data = addons.expand(json.load(open(os.path.join(HERE, "wiring-data.json"))))
    fd = json.load(open(os.path.join(HERE, "factory-data.json")))
    out = {}
    for key, v in data["variants"].items():
        svg, parts, ends, paths, m = svg_variant(key, v)
        out[key] = {"svg": svg, "parts": parts, "ends": ends,
                    "cables": {cid: CABLES[cid][0] for cid in CABLES} if v.get("cables") else {},
                    # for the power-on checks' map (checks-guide.js): where every terminal sits on this drawing
                    # (x, y, the side its wire leaves from, its part), and the two terminals each run lands on
                    "tp": {t: [x, y, d, part] for t, (x, y, d, part) in m.term.items()},
                    "rt": {rid: [a, b] for rid, a, b in m.run_terms}}
        fac = factory_for(key, v, fd, m, paths)
        if fac:
            # a Shelly map's factory view is its base map's: keep one copy
            rel = fac.pop("rel")
            same = next((k for k, o in out.items() if o.get("fac", {}).get("svg") == fac["svg"] and o["fac"].get("go") == fac["go"]), None)
            out[key]["fac"] = {"same": same} if same else fac
            out[key]["rel"] = rel
        elif fd.get("missing", {}).get(v.get("base", key)):
            out[key]["facnote"] = fd["missing"][v.get("base", key)]
        print(key, len(v["runs"]), "runs drawn", len(svg) // 1024, "KB", (f"+ factory {len(fac['runs'])} wires {len(fac['svg']) // 1024} KB" if fac else ""))
    json.dump(out, open(os.path.join(HERE, "wiring-maps.json"), "w"), ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main()
