"""Measure the 3D model's geometry, the way the anatomy-skill review did (claude/3d-model-review.md), and stop the build
if it gets worse.

For every drawing in wiring-3d.json (each schematic, and each factory drawing) it samples every wire on the same
centripetal Catmull-Rom curve the viewer draws, at the radius the viewer draws it, and counts:

- through:  a wire passing more than 1 mm into a part it doesn't land on, over at least 3 mm (its own connectors and
            the parts its ends sit on don't count);
- walls:    a wire whose two ends are inside the housing but which passes more than 1 mm through a wall, over 3 mm;
- overlap:  two wires inside each other by more than 1 mm over at least 5 mm, away from a terminal they share (pairs,
            and the total length in mm).

The counts are kept in audit3d-baseline.json. site.py calls check(): any drawing with more of any count than the
baseline (or more than 5 mm of extra overlap) stops the build and says where. When a change makes the model better,
run  python3 audit3d.py --update  to lower the baseline; run it with no arguments to print the table.
"""
import json
import math
import os
import sys

import numpy as np

import relax3d

HERE = os.path.dirname(os.path.abspath(__file__))
SYS_R = {"L": 1.45, "H": 1.45, "N": 1.45, "E": 1.35, "LV": 1.0, "LVG": 1.0, "S": 1.2, "LMP": 1.1, "STK": 1.0, "OPT": 1.0}
DEPTH, RUN_PART, RUN_WIRE, SHARED = 1.0, 3.0, 5.0, 10.0
BASE = os.path.join(HERE, "audit3d-baseline.json")


def sample(pts, step=1.0):
    q, _ = relax3d.resample(relax3d.catmull(pts, 16), step)
    return q


def runs(mask, step):
    """the longest stretch of True, in mm"""
    best = cur = 0
    for m in mask:
        cur = cur + 1 if m else 0
        best = max(best, cur)
    return best * step


def drawing(lib, wires, stk):
    allw = dict(wires)
    allw.update(stk or {})
    parts = lib["parts"]
    terms = lib["terms"]

    def owns(wid):
        w = allw[wid]
        s = set()
        for t in (w["a"], w["b"]):
            T = terms[t]
            s.add(T["part"])
            if T.get("o"):
                s.add(T["o"])
        for pid in list(s):
            if parts.get(pid, {}).get("of"):
                s.add(parts[pid]["of"])
        s |= {pid for pid, d in parts.items() if d.get("of") in s}
        return s

    used = set()
    for wid in allw:
        used |= owns(wid)
    used |= {pid for pid, d in parts.items() if d.get("ctx")}
    used = {p for p in used if p in parts and not p.startswith("x:") and parts[p].get("prims")}
    solids = {pid: relax3d.shape_fns(parts[pid]["prims"]) for pid in used}
    S = {}
    for wid, w in allw.items():
        r = 1.0 if wid in (stk or {}) and wid not in wires else SYS_R.get(w.get("sys"), 1.3)
        S[wid] = (sample(w["p"]), r)
    out = {"through": [], "walls": [], "overlap": []}
    # through parts
    for wid, (q, r) in S.items():
        mine = owns(wid)
        for pid, fns in solids.items():
            if pid in mine:
                continue
            sd = np.full(len(q), 1e9)
            for f, c, rad in fns:
                near = np.all(np.abs(q - c) <= rad + r + 2, axis=1)
                if near.any():
                    sd[near] = np.minimum(sd[near], f(q[near]))
            if runs(r - sd > DEPTH, 1.0) >= RUN_PART:
                out["through"].append([wid, pid])
    # walls
    f = lib["shell"]["foot"]
    walls = []
    for i in range(len(f)):
        (x0, z0), (x1, z1) = f[i], f[(i + 1) % len(f)]
        nx, nz = z1 - z0, -(x1 - x0)
        L = math.hypot(nx, nz)
        nx, nz = nx / L, nz / L
        if nx * -x0 + nz * -z0 < 0:
            nx, nz = -nx, -nz
        walls.append((x0, z0, x1, z1, nx, nz))

    def inside(p):
        return all((p[0] - x0) * nx + (p[2] - z0) * nz > -0.5 for x0, z0, x1, z1, nx, nz in walls)

    for wid, (q, r) in S.items():
        w = allw[wid]
        if not (inside(terms[w["a"]]["p"]) and inside(terms[w["b"]]["p"])):
            continue
        for x0, z0, x1, z1, nx, nz in walls:
            ax, az = x1 - x0, z1 - z0
            t = ((q[:, 0] - x0) * ax + (q[:, 2] - z0) * az) / (ax * ax + az * az)
            dn = (q[:, 0] - x0) * nx + (q[:, 2] - z0) * nz
            if runs((t > 0) & (t < 1) & (r - dn > DEPTH), 1.0) >= RUN_PART:
                out["walls"].append(wid)
                break
    # wire in wire
    ids = sorted(S)
    lo = {k: S[k][0].min(0) for k in ids}
    hi = {k: S[k][0].max(0) for k in ids}
    for i, a in enumerate(ids):
        qa, ra = S[a]
        ta = (allw[a]["a"], allw[a]["b"])
        for b in ids[i + 1:]:
            qb, rb = S[b]
            if np.any(lo[a] > hi[b] + 4) or np.any(lo[b] > hi[a] + 4):
                continue
            d = np.linalg.norm(qa[:, None, :] - qb[None, :, :], axis=2).min(1)
            bad = (ra + rb - d) > DEPTH
            shared = set(ta) & {allw[b]["a"], allw[b]["b"]}
            if shared:
                for t in shared:
                    p = np.array(terms[t]["p"])
                    bad &= np.linalg.norm(qa - p, axis=1) > SHARED
            L = runs(bad, 1.0)
            if L >= RUN_WIRE:
                out["overlap"].append([a, b, round(L)])
    return out


def measure(path=os.path.join(HERE, "wiring-3d.json")):
    J = json.load(open(path))
    res = {}
    for k, v in J["variants"].items():
        res[k] = drawing(J["lib"][v["lib"]], v["wires"], v.get("stk"))
    for k, v in J["fac"].items():
        res["fac:" + k] = drawing(J["lib"][v["lib"]], v["wires"], None)
    return res


def summary(res):
    return {k: {"through": len(v["through"]), "walls": len(v["walls"]), "pairs": len(v["overlap"]),
                "mm": sum(x[2] for x in v["overlap"])} for k, v in res.items()}


def check():
    """for site.py: stop the build if any drawing got worse than the baseline"""
    if not os.path.exists(BASE):
        raise SystemExit("audit3d: no baseline yet; run python3 audit3d.py --update")
    base = json.load(open(BASE))
    res = measure()
    now = summary(res)
    worse = []
    for k, s in now.items():
        b = base.get(k)
        if not b:
            worse.append(f"{k}: new drawing, not in the baseline")
            continue
        for m in ("through", "walls", "pairs"):
            if s[m] > b[m]:
                extra = {"through": res[k]["through"], "walls": res[k]["walls"], "pairs": res[k]["overlap"]}[m]
                worse.append(f"{k}: {m} {b[m]} -> {s[m]} ({extra})")
        if s["mm"] > b["mm"] + 5:
            worse.append(f"{k}: overlap {b['mm']} -> {s['mm']} mm")
    if worse:
        raise SystemExit("3D model geometry got worse (audit3d.py; if it's on purpose, run python3 audit3d.py --update):\n  " + "\n  ".join(worse))
    return now


if __name__ == "__main__":
    res = measure()
    s = summary(res)
    print(f"{'drawing':18}{'through':>8}{'walls':>7}{'pairs':>7}{'mm':>7}")
    for k, v in s.items():
        print(f"{k:18}{v['through']:>8}{v['walls']:>7}{v['pairs']:>7}{v['mm']:>7}")
    if "--update" in sys.argv:
        json.dump(s, open(BASE, "w"), indent=1, sort_keys=True)
        print("baseline written:", BASE)
    if "-v" in sys.argv:
        for k, v in res.items():
            print(k, v)
