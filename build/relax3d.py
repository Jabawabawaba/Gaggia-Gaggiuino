"""Settle the 3D model's wires so they lie beside each other and clear of the parts, the way a real harness does.

The loom router (wiring_3d.py) gives each wire a path of a few points through the loom's nodes. On a slanted loom
edge two wires can land on the same spot, and a path can cut the corner of a part it doesn't land on. This pass takes
every wire of one drawing together, samples each one along the same centripetal Catmull-Rom curve the viewer draws,
and then, a step at a time:

- pushes apart any two points of different wires closer than their two radii plus a small gap;
- pushes any point out of a part it doesn't land on (boxes, turned boxes, cylinders, balls and tubes);
- smooths each wire, and pulls it gently back toward its first path, so bundles keep to the walls they ran along.

Each wire's end, and the short lead straight out of its terminal, never move, so every wire still starts and ends on
the same terminals. Near its own ends a wire may touch the part it lands on, and wires that share a terminal may
touch each other there. The result is thinned back to the fewest points that keep the curve within a fraction of a
millimetre, so the model's data stays small.

Run from wiring_3d.py: relax(lib, wires, radius_of, solids_for) for each drawing.
"""
import math

import numpy as np

GAP = 0.35          # mm of air kept between two wires
PART_GAP = 0.5      # and between a wire and a part
END_FREE = 9.0      # mm from an end where a wire may touch the part it lands on
SHARE_FREE = 5.0    # mm from a shared terminal where wires that share it may touch (they meet in one connector)
STEP = 2.0          # mm between samples
EXT = {}            # per zip tie, how far out from its middle the wires it holds reach (for drawing it cinched)
LONG_FREE = 24.0    # in-line connectors are long: a wire may run inside its own for this far from its end
import re as _re
LONG = _re.compile(r"^(f:|x1a$|x1b$|n1a$|l4b$|sn$|s6$)")


def catmull(pts, per=16):
    """three.js CatmullRomCurve3, centripetal, open"""
    P = [np.asarray(p, float) for p in pts]
    n = len(P)
    if n < 2:
        return np.array(P)
    out = []
    for i in range(n - 1):
        p0 = P[i - 1] if i > 0 else 2 * P[0] - P[1]
        p1, p2 = P[i], P[i + 1]
        p3 = P[i + 2] if i + 2 < n else 2 * P[-1] - P[-2]
        d0 = max(np.sum((p1 - p0) ** 2) ** .25, 1e-4)
        d1 = max(np.sum((p2 - p1) ** 2) ** .25, 1e-4)
        d2 = max(np.sum((p3 - p2) ** 2) ** .25, 1e-4)
        if d1 < 1e-4:
            d1 = 1.0
        t1 = ((p1 - p0) / d0 - (p2 - p0) / (d0 + d1) + (p2 - p1) / d1) * d1
        t2 = ((p2 - p1) / d1 - (p3 - p1) / (d1 + d2) + (p3 - p2) / d2) * d1
        c0, c1 = p1, t1
        c2 = -3 * p1 + 3 * p2 - 2 * t1 - t2
        c3 = 2 * p1 - 2 * p2 + t1 + t2
        for k in range(per):
            w = k / per
            out.append(c0 + c1 * w + c2 * w * w + c3 * w * w * w)
    out.append(P[-1])
    return np.array(out)


def resample(curve, step):
    seg = np.linalg.norm(np.diff(curve, axis=0), axis=1)
    s = np.concatenate([[0], np.cumsum(seg)])
    L = s[-1]
    n = max(2, int(math.ceil(L / step)) + 1)
    t = np.linspace(0, L, n)
    return np.stack([np.interp(t, s, curve[:, k]) for k in range(3)], axis=1), L


# ----- distance from points to each kind of part shape (negative inside), in the site's axes (x right, y up, z out)

def _box(q, c, s, rx=0.0):
    d = q - c
    if rx:
        cs, sn = math.cos(rx), math.sin(rx)
        # into the box's own axes (it was turned by rx about x)
        d = np.stack([d[:, 0], d[:, 1] * cs + d[:, 2] * sn, -d[:, 1] * sn + d[:, 2] * cs], axis=1)
    h = np.asarray(s, float) / 2
    a = np.abs(d) - h
    out = np.linalg.norm(np.maximum(a, 0), axis=1)
    inside = np.minimum(np.max(a, axis=1), 0)
    return out + inside


def _cyl(q, c, r, h, ax):
    i = "xyz".index(ax)
    d = q - c
    along = np.abs(d[:, i]) - h / 2
    rad = np.linalg.norm(np.delete(d, i, axis=1), axis=1) - r
    a = np.stack([rad, along], axis=1)
    return np.linalg.norm(np.maximum(a, 0), axis=1) + np.minimum(np.max(a, axis=1), 0)


def _sph(q, c, r):
    return np.linalg.norm(q - c, axis=1) - r


def _caps(q, pts, r):
    best = np.full(len(q), 1e9)
    for a, b in zip(pts[:-1], pts[1:]):
        ab = b - a
        L2 = float(ab @ ab) or 1e-9
        t = np.clip(((q - a) @ ab) / L2, 0, 1)
        best = np.minimum(best, np.linalg.norm(q - (a + t[:, None] * ab), axis=1))
    return best - r


def shape_fns(prims):
    """one distance function per solid shape of a part"""
    fns = []
    for p in prims:
        t = p["t"]
        if t == "box":
            fns.append((lambda q, c=np.array(p["p"], float), s=p["s"], rx=p.get("rx", 0.0): _box(q, c, s, rx),
                        np.array(p["p"], float), float(np.linalg.norm(p["s"])) / 2))
        elif t == "cyl":
            r = max(p["r"], p.get("r2") or 0)
            fns.append((lambda q, c=np.array(p["p"], float), r=r, h=p["h"], a=p.get("a", "y"): _cyl(q, c, r, h, a),
                        np.array(p["p"], float), math.hypot(r, p["h"] / 2)))
        elif t == "sph":
            fns.append((lambda q, c=np.array(p["p"], float), r=p["r"]: _sph(q, c, r), np.array(p["p"], float), p["r"]))
        elif t == "tube":
            pts = catmull(p["pts"], 8)
            c = (pts.min(0) + pts.max(0)) / 2
            fns.append((lambda q, pts=pts, r=p["r"]: _caps(q, pts, r), c, float(np.linalg.norm(pts.max(0) - pts.min(0))) / 2 + p["r"]))
    return fns


def _grad(f, q, e=0.05):
    g = np.zeros_like(q)
    for k in range(3):
        d = np.zeros(3)
        d[k] = e
        g[:, k] = (f(q + d) - f(q - d)) / (2 * e)
    n = np.linalg.norm(g, axis=1, keepdims=True)
    return g / np.maximum(n, 1e-9)


def _dp(pts, tol):
    """Douglas-Peucker on a polyline: indices to keep"""
    keep = np.zeros(len(pts), bool)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        i, j = stack.pop()
        if j <= i + 1:
            continue
        a, b = pts[i], pts[j]
        ab = b - a
        L2 = float(ab @ ab) or 1e-9
        seg = pts[i + 1:j]
        t = np.clip(((seg - a) @ ab) / L2, 0, 1)
        d = np.linalg.norm(seg - (a + t[:, None] * ab), axis=1)
        k = int(np.argmax(d))
        if d[k] > tol:
            m = i + 1 + k
            keep[m] = True
            stack += [(i, m), (m, j)]
    return np.nonzero(keep)[0]


def relax(wires, radius, solids, own, iters=160, tol=0.3, walls=(), keep_in=None, ties=None):
    """wires: {id: {"p": [[x,y,z]...], "a": term, "b": term}}; radius(id) -> mm; solids: {part id: [shape fns]};
    own(id, end) -> set of part ids that end lands on. Changes each wire's "p" in place."""
    ids = list(wires)
    if not ids:
        return
    W = {}
    for wid in ids:
        p = np.array(wires[wid]["p"], float)
        if len(p) < 4:
            continue
        ends = (p[:2], p[-2:])
        mid = catmull(p[1:-1], 16)
        s, L = resample(mid, STEP)
        W[wid] = dict(q=s, q0=s.copy(), L=L, r=radius(wid), head=ends[0], tail=ends[1],
                      own=(own(wid, 0), own(wid, 1)), a=wires[wid]["a"], b=wires[wid]["b"])
    if not W:
        return
    # wires that share a terminal meet in one connector: each leaves its barrel beside the others, not through them,
    # so their lead points (and the first sample after) sit side by side across the way the lead points
    groups = {}
    for w in W:
        groups.setdefault(W[w]["a"], []).append((w, 0))
        groups.setdefault(W[w]["b"], []).append((w, 1))
    for t, g in groups.items():
        if len(g) < 2:
            continue
        g.sort()
        w0, e0 = g[0]
        tip, lead = (W[w0]["head"][0], W[w0]["head"][1]) if e0 == 0 else (W[w0]["tail"][1], W[w0]["tail"][0])
        e = lead - tip
        e = e / (np.linalg.norm(e) or 1)
        ref = np.array([0, 1.0, 0]) if abs(e[1]) < .8 else np.array([1.0, 0, 0])
        u = np.cross(ref, e)
        u /= np.linalg.norm(u) or 1
        pitch = max(W[w]["r"] for w, _ in g) * 2 + GAP
        for k, (w, end) in enumerate(g):
            off = u * (k - (len(g) - 1) / 2) * pitch
            if end == 0:
                W[w]["head"] = (W[w]["head"][0], W[w]["head"][1] + off)
                W[w]["q"][0] += off
                W[w]["q0"][0] += off
            else:
                W[w]["tail"] = (W[w]["tail"][0] + off, W[w]["tail"][1])
                W[w]["q"][-1] += off
                W[w]["q0"][-1] += off
    order = list(W)
    # every sample in one array, with the wire it belongs to and its distance from each end
    Q = np.concatenate([W[w]["q"] for w in order])
    Q0 = Q.copy()
    wi = np.concatenate([np.full(len(W[w]["q"]), k) for k, w in enumerate(order)])
    sl = []
    for w in order:
        n = len(W[w]["q"])
        s = np.linspace(0, W[w]["L"], n)
        sl.append(np.stack([s, W[w]["L"] - s], axis=1))
    SE = np.concatenate(sl)
    R = np.array([W[w]["r"] for w in order])[wi]
    first = np.r_[0, np.cumsum([len(W[w]["q"]) for w in order])[:-1]]
    last = first + np.array([len(W[w]["q"]) for w in order]) - 1
    fixed = np.zeros(len(Q), bool)
    fixed[first] = fixed[last] = True
    # which parts each sample may touch: the parts its wire lands on, near that end
    terms = [(W[w]["a"], W[w]["b"]) for w in order]
    # parts near the wires (a quick filter)
    lo, hi = Q.min(0) - 20, Q.max(0) + 20
    shapes = []
    for pid, fns in solids.items():
        for f, c, rad in fns:
            if np.all(c + rad >= lo) and np.all(c - rad <= hi):
                shapes.append((pid, f, c, rad))
    held = {}
    for it in range(iters):
        D = np.zeros_like(Q)
        # 1. wire against wire: a coarse grid, then the pairs closer than their radii plus the gap
        cell = 6.0
        keys = np.floor(Q / cell).astype(int)
        buckets = {}
        for i, k in enumerate(map(tuple, keys)):
            buckets.setdefault(k, []).append(i)
        for k, idx in buckets.items():
            near = []
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for dz in (-1, 0, 1):
                        near += buckets.get((k[0] + dx, k[1] + dy, k[2] + dz), [])
            if len(near) < 2:
                continue
            A = np.array(idx)
            B = np.array(near)
            d = Q[A][:, None, :] - Q[B][None, :, :]
            dist = np.linalg.norm(d, axis=2)
            need = R[A][:, None] + R[B][None, :] + GAP
            same = wi[A][:, None] == wi[B][None, :]
            hit = (dist < need) & ~same
            if not hit.any():
                continue
            # wires that share a terminal may touch near it
            for ia, ib in zip(*np.nonzero(hit)):
                a, b = A[ia], B[ib]
                ta, tb = terms[wi[a]], terms[wi[b]]
                sh = set(ta) & set(tb)
                if sh:
                    fa = SE[a][0] if ta[0] in sh else SE[a][1]
                    fb = SE[b][0] if tb[0] in sh else SE[b][1]
                    if min(fa, fb) < SHARE_FREE:
                        continue
                dd = dist[ia, ib]
                # two samples on the very same spot (wires leaving one terminal together): split them sideways,
                # one each way
                v = d[ia, ib] / dd if dd > 1e-3 else np.array([1.0 if a < b else -1.0, 0.3, 0])
                D[a] += v * (need[ia, ib] - dd) * 0.65
        # 2. wire against part
        for pid, f, c, rad in shapes:
            m = np.all(np.abs(Q - c) <= rad + R[:, None] + PART_GAP + 1, axis=1)
            if not m.any():
                continue
            idx = np.nonzero(m)[0]
            sd = f(Q[idx])
            need = R[idx] + PART_GAP
            bad = sd < need
            if not bad.any():
                continue
            idx, sd, need = idx[bad], sd[bad], need[bad]
            ok = np.ones(len(idx), bool)
            for j, i in enumerate(idx):
                w = order[wi[i]]
                ef = LONG_FREE if LONG.match(pid) else END_FREE
                if (SE[i][0] < ef and pid in W[w]["own"][0]) or (SE[i][1] < ef and pid in W[w]["own"][1]):
                    ok[j] = False
            if not ok.any():
                continue
            idx, sd, need = idx[ok], sd[ok], need[ok]
            g = _grad(f, Q[idx])
            D[idx] += g * (need - sd)[:, None] * 0.8
        # 2b. the housing's walls (a plane each, over its length), for wires kept inside
        if walls and keep_in is not None:
            km = np.array([order[k] in keep_in for k in range(len(order))])[wi]
            for (x0, z0), (x1, z1), (nx, nz) in walls:
                ax, az = x1 - x0, z1 - z0
                L2 = ax * ax + az * az
                t = ((Q[:, 0] - x0) * ax + (Q[:, 2] - z0) * az) / L2
                dn = (Q[:, 0] - x0) * nx + (Q[:, 2] - z0) * nz
                need = R + PART_GAP + 0.5
                hit = km & (t > -0.02) & (t < 1.02) & (dn < need) & (dn > -40)
                if hit.any():
                    D[hit, 0] += nx * (need[hit] - dn[hit]) * 0.8
                    D[hit, 2] += nz * (need[hit] - dn[hit]) * 0.8
        # 2c. zip ties: a wire that passes close to one is drawn into it
        if ties:
            for tname, c, ax_, rt, reach in ties:
                c = np.asarray(c, float)
                ax_ = np.asarray(ax_, float)
                for k, w in enumerate(order):
                    a0, a1 = first[k], last[k] + 1
                    q = Q[a0:a1]
                    rel = q - c
                    along = rel @ ax_
                    rad = rel - along[:, None] * ax_
                    dist = np.linalg.norm(rel, axis=1)
                    j = int(np.argmin(dist))
                    if dist[j] > reach:
                        continue
                    if it == iters - 1:
                        held.setdefault(w, []).append(tname)
                        rr0 = float(np.linalg.norm(rad[j]))
                        EXT[tname] = max(EXT.get(tname, 0.0), rr0 + W[w]["r"])
                    lim = rt - W[w]["r"] - 0.2
                    for jj in range(max(0, j - 1), min(len(q), j + 2)):
                        rr = np.linalg.norm(rad[jj])
                        if rr > lim and not fixed[a0 + jj]:
                            D[a0 + jj] -= rad[jj] / rr * (rr - lim) * 0.6
                        if abs(along[jj]) > 6 and not fixed[a0 + jj]:
                            D[a0 + jj] -= ax_ * along[jj] * 0.1
        # 3. smoothing and a light pull back toward the first path
        S = np.zeros_like(Q)
        inner = ~fixed
        prev = np.r_[0, np.arange(len(Q) - 1)]
        nxt = np.r_[np.arange(1, len(Q)), len(Q) - 1]
        S[inner] = (Q[prev][inner] + Q[nxt][inner]) / 2 - Q[inner]
        D += S * 0.35 + (Q0 - Q) * 0.02
        D[fixed] = 0
        # never move more than a millimetre a step
        n = np.linalg.norm(D, axis=1, keepdims=True)
        D *= np.minimum(1, 1.0 / np.maximum(n, 1e-9))
        Q += D
    # back into each wire: its fixed ends, then the fewest points that keep the curve
    for k, w in enumerate(order):
        q = Q[first[k]:last[k] + 1]
        keep = _dp(q, tol)
        pts = [W[w]["head"][0], W[w]["head"][1]] + [q[i] for i in keep[1:-1]] + [W[w]["tail"][0], W[w]["tail"][1]]
        wires[w]["p"] = [[round(float(x), 1) for x in p] for p in pts]
        if held.get(w):
            wires[w]["ties"] = sorted(held[w])
