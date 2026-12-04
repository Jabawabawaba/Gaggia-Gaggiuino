/* ---------- Show the change, in 3D ----------
   The Gaggia's wiring page only, loaded the first time Show the change plays with the map in 3D. Instead of mirroring
   the 2D animation, it films the install on the model: the machine as it comes (closed, plugged in), then every step
   that happens inside it, in the runbook's order. The cord comes out, the tank and tray, the two top screws, the cover
   and the funnel; factory wires come off their spades (on Plug-and-Play wiring the old harness comes out; on stock
   wiring the stock connectors move); the thermostats unscrew; each new part goes in; every new run goes in one at a
   time with its connectors pushed on; the covers go back on and the cord back in. The camera moves in on whatever the
   step works on. Captions are the runbook's own words (runbook-how.js) and its part guides' (part-guides-data.js).

   It runs on ChangePlayer (pause, speed, back and forward a step, drag to any point): one track covers the whole film
   and draws the frame for any moment from scratch, by replaying the film's actions up to it, so it plays and scrubs
   either way. Reduced motion gets the same steps with fades and camera cuts. While it plays it owns the model
   (wiring-3d.js's _film); dispose() hands it back. Drag the model and the camera stays where you put it until the
   next shot.

   The model is the site's simplified one: connectors are plain sleeves, the cover a flat plate. How a connector comes
   off, a thermostat out of the boiler or the cover off is drawn plainly, not measured. */
window.W3DFilm = (function () {
  'use strict';
  function clamp(x, a, b) { return x < a ? a : x > b ? b : x; }
  function ease(p) { return p < .5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2; }
  var MOUNT = { pcb: 1, ssr: 1, screen: 1, cup: 1, tc: 1, psens: 1, tof: 1, rf: 1, shelly: 1, encl: 1 };
  var SL = 10;   // how far a connector slides to come off its spade, mm

  function make(cx) {
    var FS = { wires: {}, parts: {}, glows: [], anim: false, jset: [] };
    var H = cx.view._film(FS);
    if (!H || !H.lib || !H.lib.film) { cx.view._film(null); return null; }
    var T = H.T, P = H.P, WR = H.WR, lib = H.lib, TM = lib.terms, FL = lib.film, RM = H.RM, b = cx.b;
    var v = cx.v, f = cx.f, SI = v.path === 'SI', rel = cx.rel || {}, tparts = cx.S.tparts, fparts = cx.S.fparts, esc = cx.esc;
    function v3(a) { return new T.Vector3(a[0], a[1], a[2]); }

    /* ----- words: the runbook's how lines and its part guides' steps, for this drawing and Your Gaggia ----- */
    /* the screen and its mount, as picked on the runbook page (it keeps them); otherwise a Gen 3.5 screen on the front
       mount. The runbook's own conditions scr: and mnt: follow them */
    var RBK = {}; try { RBK = JSON.parse(localStorage.getItem('gaggia-install-runbook-v1') || '{}') || {}; } catch (e) {}
    var MNT = /^(front|funnel|rear)$/.test(RBK.mount) ? RBK.mount : 'front', SCR = /^(p4|s3|hl)$/.test(RBK.screen) ? RBK.screen : 'p4';
    function ok(w) {
      if (!w) return true;
      var m = true, rest = String(w).split(';').filter(function (c) {
        var x = /^(!?)(mnt|scr):(.*)$/.exec(c); if (!x) return true;
        var hit = x[3].split(',').indexOf(x[2] === 'mnt' ? MNT : SCR) >= 0; m = m && (x[1] ? !hit : hit); return false;
      });
      return m && (!rest.length || cx.REFS.okFor(rest.join(';'), v));
    }
    function fill(s) { return cx.REFS.fillT ? cx.REFS.fillT(s) : s; }
    function md(s) { return esc(fill(s)).replace(/\*\*(.+?)\*\*/g, '<b>$1</b>').replace(/\[([^\]]+)\]\([^)]*\)/g, '$1'); }
    function item(x) {
      if (x == null) return null;
      if (typeof x === 'string') return x;
      var t = Array.isArray(x) ? x[0] : x.t, w = Array.isArray(x) ? x[1] : x.w;
      if (!ok(w)) return null;
      return typeof t === 'string' ? t : (cx.GM && cx.GM.txt ? cx.GM.txt(t) : '');
    }
    function lines(id) { var h = cx.HOW && cx.HOW[id]; return h && h.how ? h.how.map(item).filter(function (s) { return !!s; }) : []; }
    function dtext(d) { return typeof d === 'string' ? d : Array.isArray(d) ? d.map(item).filter(function (s) { return !!s; }).join(' ') : ''; }
    function sent1(s) { s = String(s || ''); var m = /^([\s\S]{20,240}?[.!?])(\s|$)/.exec(s); return m ? m[1] : s.slice(0, 240); }
    var STEP = {};
    (cx.REFS.RB || []).forEach(function (ph, pi) { (ph.steps || []).forEach(function (s) { STEP[s.id] = { s: s, phase: pi }; }); });
    function has(id) { var x = STEP[id]; return !!x && ok(x.s.w); }
    function title(id) { var x = STEP[id]; if (!x) return ''; var t = x.s.t; return fill(Array.isArray(t) ? t.map(function (y) { return typeof y === 'string' ? y : y[0]; }).join(' ') : t); }
    function sname(id) { var x = STEP[id]; return x ? 'Phase ' + x.phase + ': ' + title(id) : ''; }
    /* the step's own summary on the runbook (its d), the first n parts that apply */
    function summ(id, n) { var x = STEP[id]; if (!x || !x.s.d) return ''; var d = x.s.d; d = Array.isArray(d) ? d.map(item).filter(function (q) { return !!q; }) : [d]; return d.slice(0, n || 9).join(' '); }
    function sents(s) { return String(s || '').match(/[^.!?]+[.!?]+(\s+|$)/g) || [String(s || '')]; }
    function guide(id) {
      var out = [];
      ((cx.FIG || {})[id] || []).forEach(function (fg) {
        if (fg[0] !== 'g' || !ok(fg[4])) return;
        var G = cx.REFS.PGD && cx.REFS.PGD[fg[1]]; if (!G) return;
        var vk = fg[2] === '@path' ? v.path : fg[2] === '@fam' ? v.fam : fg[2] === '@mnt' ? MNT : fg[2];
        var all = Array.isArray(G.steps) ? G.steps : (G.steps[vk] || G.steps.all || []), want = fg[3];
        if (want && want !== 'all' && !Array.isArray(want)) want = want[vk] || [];
        all.forEach(function (s, i) {
          if (!ok(s.when)) return;
          if (want !== 'all' && !(want || []).some(function (w) { return typeof w === 'string' ? w === s.t : (w[0] === s.t && ok(w[1])); })) return;
          out.push({ g: fg[1], t: s.t, d: dtext(s.d), n: i + 1, h: fg[5] || null });
        });
      });
      return out;
    }
    function gs(id, t0) { return guide(id).filter(function (s) { return s.t === t0; })[0] || null; }
    /* a part guide's steps for a runbook step, by title, under the figure's own heading where it has one */
    function gtitles(id, skip) {
      var out = [], cur = null;
      guide(id).forEach(function (x) { if (skip && skip(x)) return; if (x.h !== cur) { cur = x.h; if (x.h) out.push(esc(x.h) + ':'); } out.push('<b>' + esc(x.t) + '.</b>'); });
      return out.join(' ');
    }
    function gmain(g, alt) { return g ? '<b>' + esc(g.t) + '.</b> ' + md(sent1(g.d)) : md(alt || ''); }
    function rt(html) { var n = String(html || '').replace(/<[^>]+>/g, '').replace(/&[#\w]+;/g, 'x').length; return Math.min(6, 1.2 + n / 42); }

    /* ----- the frame: every part's and wire's look, reset and rebuilt for each moment ----- */
    var PIDS = Object.keys(P), WKEYS = Object.keys(WR);
    var S = { p: {}, w: {}, sk: {} }, I = { p: {}, w: {} }, flowOn = false, open = false;
    function drawn(g, q) { return !!(g && g.querySelector(q)); }
    PIDS.forEach(function (id) {
      var d = P[id].d, op = 0;
      if (fparts[id] || /^x:/.test(id)) op = 1;
      else if (id === 'bfuse') op = drawn(fparts.boiler, '.fuse') ? 1 : 0;
      else if (id === 'pfuse') op = drawn(fparts.pump, '.fuse') ? 1 : 0;
      else if (d.ctx) op = .22;
      I.p[id] = op;
      S.p[id] = { op: 0, off: [0, 0, 0], ang: 0, out: 0, hl: 0, lab: 0 };
    });
    WKEYS.forEach(function (k) { I.w[k] = /^F:/.test(k) ? 1 : 0; S.w[k] = { op: 0, r1: 1, kA: 0, kB: 0, ly: 0, hl: 0, lab: 0, grey: 0 }; });
    function endPart(tn) { var t = TM[tn]; return t ? t.part : null; }
    function endOn(k, pid) { var o = WR[k]; if (!o) return -1; return endPart(o.w.a) === pid ? 0 : endPart(o.w.b) === pid ? 1 : -1; }
    var DZ = +FL.sockdz || 0, K0 = {};
    if (DZ) WKEYS.forEach(function (k) { var e = /^F:/.test(k) ? endOn(k, 'sock') : -1; if (e >= 0) K0[k] = e ? [0, DZ / SL] : [DZ / SL, 0]; });
    function k0(k, end) { return K0[k] ? K0[k][end] : 0; }

    /* ----- actions: each sets part of the frame from its own progress p (0 to 1); they're replayed in start order ----- */
    var acts = [];
    function act(t0, d, fn) { acts.push({ t0: t0, d: Math.max(d, .001), fn: fn, n: acts.length }); return t0 + d; }
    function E(p) { return RM ? (p >= 1 ? 1 : 0) : ease(p); }
    function F(p) { return RM ? p : ease(p); }
    function pOp(id, t0, d, a, z) { if (!P[id]) return t0 + d; return act(t0, d, function (p) { S.p[id].op = a + (z - a) * F(p); }); }
    function pOff(id, t0, d, a, z) { if (!P[id]) return t0 + d; return act(t0, d, function (p) { var e = E(p), o = S.p[id].off; for (var i = 0; i < 3; i++) o[i] = a[i] + (z[i] - a[i]) * e; }); }
    function pScrew(id, t0, d, a0, a1, o0, o1) { if (!P[id]) return t0 + d; return act(t0, d, function (p) { var e = E(p), s = S.p[id]; s.ang = a0 + (a1 - a0) * e; s.out = o0 + (o1 - o0) * e; }); }
    function pHl(id, t0, d) { if (P[id]) act(t0, d, function (p) { if (p < 1) { S.p[id].hl = 1; S.p[id].lab = 1; } }); }
    function pLab(id, t0, d) { if (P[id]) act(t0, d, function (p) { if (p < 1) S.p[id].lab = 1; }); }
    function wOp(k, t0, d, a, z) { if (!WR[k]) return t0 + d; return act(t0, d, function (p) { S.w[k].op = a + (z - a) * F(p); }); }
    function wBend(k, end, t0, d, a, z) { if (!WR[k]) return t0 + d; return act(t0, d, function (p) { S.w[k][end ? 'kB' : 'kA'] = a + (z - a) * E(p); }); }
    function wGrow(k, t0, d) {
      if (!WR[k]) return t0 + d;
      return act(t0, d, function (p) {
        var s = S.w[k]; if (RM) { s.op = p; return; }
        var e = ease(p); s.op = 1; s.r1 = p >= 1 ? 1 : Math.max(.003, e);
        if (p > 0 && p < 1) FS.glows.push({ key: k, f: e, col: COL[k] || null, s: 1.3 });
      });
    }
    function wLift(k, t0, d) {
      if (!WR[k]) return t0 + d;
      return act(t0, d, function (p) { var s = S.w[k]; if (RM) { s.op = 1 - p; return; } s.ly = 150 * ease(p); s.op = 1 - ease(clamp((p - .3) / .7, 0, 1)); });
    }
    function wHl(k, t0, d) { if (WR[k]) act(t0, d, function (p) { if (p < 1) { S.w[k].hl = 1; S.w[k].lab = 1; } }); }
    function wGrey(k, t0, d, op) { if (WR[k]) act(t0, d, function (p) { var s = S.w[k], g = F(p); s.grey = g; s.op = 1 + (op - 1) * g; }); }
    function sTurn(tn, t0, d, o0, o1, a0, a1) { act(t0, d, function (p) { var e = E(p), s = S.sk[tn] || (S.sk[tn] = { out: 0, ang: 0 }); s.out = o0 + (o1 - o0) * e; s.ang = a0 + (a1 - a0) * e; }); }
    var FLAB = [];
    function fLab(text, pos, t0, d) { var o = H.label('end', text, pos.clone(), 0); o.fon = 0; FLAB.push(o); act(t0, d, function (p) { if (p < 1) o.fon = 1; }); }

    /* ----- shots: where the camera looks from each moment on; it eases from one to the next ----- */
    var shots = [];
    function shotAt(t0, c, r, dir, orb, d) {
      dir = dir.clone().normalize();
      var L = shots[shots.length - 1];
      if (L && L.t0 >= t0 - 1e-6) { shots.pop(); L = shots[shots.length - 1]; }
      if (L && !orb && !L.orb && L.c.distanceTo(c) < 7 && Math.abs(L.r - r) < r * .12 && L.dir.angleTo(dir) < .16) return;
      shots.push({ t0: t0, c: c.clone(), r: r, dir: dir, orb: orb || 0, d: d || 1 });
    }
    function area(t0, name, orb, d) { var a = (FL.shots && FL.shots[name]) || (lib.areas && lib.areas[name]); if (a) shotAt(t0, v3(a.c), a.r, v3(a.dir), orb, d); }
    function dirFor(parts, keys) {
      var s = new T.Vector3();
      (keys || []).forEach(function (k) { var o = WR[k]; if (o) [o.w.a, o.w.b].forEach(function (tn) { var t = TM[tn]; if (t && t.e) s.add(v3(t.e)); }); });
      (parts || []).forEach(function (id) {
        var ax = FL.ax && FL.ax[id];
        if (ax) s.add(v3(ax.e).multiplyScalar(2));
        else Object.keys(TM).forEach(function (tn) { var t = TM[tn]; if (t.part === id && t.e) s.add(v3(t.e).multiplyScalar(.4)); });
      });
      if (s.lengthSq() > 1e-6) s.normalize();
      s.add(new T.Vector3(-.15, .95, .45));
      if (s.y < .4) s.y = .4;
      return s.normalize();
    }
    function look(t0, o) {
      var bx = new T.Box3(), any = false;
      (o.parts || []).forEach(function (id) { var q = P[id]; if (q) { bx.union(q.box); any = true; } });
      (o.keys || []).forEach(function (k) { var q = WR[k]; if (q) { for (var i = 0; i < q.sm.length; i += 2) bx.expandByPoint(q.sm[i]); bx.expandByPoint(q.sm[q.sm.length - 1]); any = true; } });
      (o.pts || []).forEach(function (q) { bx.expandByPoint(q); any = true; });
      if (!any) return;
      var sp = new T.Sphere(); bx.getBoundingSphere(sp);
      shotAt(t0, sp.center, Math.max(o.min || 50, sp.radius * (o.k || 1.3)), o.dir ? v3(o.dir) : dirFor(o.parts, o.keys), o.orb, o.d);
    }

    /* ----- the timeline, beat by beat: a caption, a shot, what moves ----- */
    var t = 0;
    function say(t0, k, main) { b.say(t0, '<span class="ma-k">' + esc(k) + '</span>' + main); }
    function beat(o) {
      var t0 = t;
      if (o.shot) o.shot(t0);
      say(t0, o.k, o.m);
      var e = o.fn ? o.fn(t0) : t0, end = Math.max(e, t0 + (o.d != null ? o.d : rt(o.m)));
      b.step(t0, end, o.label || o.k);
      t = end + (o.gap == null ? .2 : o.gap);
      return t0;
    }
    var present = {}, waiting = {}, inst = {}, stkShown = {}, stkOn = {}, succ = {}, COL = {}, CSS = {};
    PIDS.forEach(function (id) { if (I.p[id] >= 1 && !/^x:/.test(id)) present[id] = true; });
    var MT = {}; Object.keys(MOUNT).forEach(function (k) { MT[k] = 1; });
    if (DZ) { present.sock = false; MT.sock = 1; }
    (cx.S.stk || []).forEach(function (x) { stkOn[x.part] = true; });
    var DEF = new T.Color(0x8a8f96);
    Object.keys((cx.cols && cx.cols.wires) || {}).forEach(function (k) { var c = cx.cols.wires[k]; if (c && c.col) { COL[k] = c.col; CSS[k] = c.css || ''; } });
    function ckind(tn) {
      var tt = TM[tn]; if (!tt) return null; var pt = tt.part;
      if (pt === 'pcb') return /^J4:/.test(tn) ? null : /^J1[0-3]:/.test(tn) ? 'spade' : 'plug';
      if (pt === 'ssr') return 'fork';
      if (/^(J\d|sn|s6|x1a|x1b|n1a|l4b|tc|psens|screen|tof|shelly|encl)$/.test(pt) || /^f:/.test(pt) || /^b:(fuse|bt|st)/.test(tn)) return null;
      return 'spade';
    }
    function bring(pid, at) {
      if (!P[pid] || present[pid]) return;
      present[pid] = true;
      pOp(pid, at, .45, 0, tparts[pid] || fparts[pid] ? 1 : .22);
      if (/^f:/.test(pid) && stkOn[pid] && !stkShown[pid] && WR['S:' + pid]) { stkShown[pid] = true; wOp('S:' + pid, at + .1, .5, 0, 1); }
    }

    /* stock wiring: a stock connector that moves comes off its spade, at its own step, and shows where it went (the
       map's stock lead); once the last of a wire's moving connectors is off, the wire as the map draws it gives way */
    var mvLeft = {};
    function rehome(fid, m, s) {
      var k = 'F:' + fid;
      wHl(k, s, 1.0);
      if (m) wBend(k, m.end, s + .3, .45, k0(k, m.end), k0(k, m.end) + 1); else { wBend(k, 0, s + .3, .45, k0(k, 0), k0(k, 0) + 1); wBend(k, 1, s + .3, .45, k0(k, 1), k0(k, 1) + 1); }
      var c = s + .9;
      if (!m || --mvLeft[fid] <= 0) wOp(k, c, .6, 1, 0);
      if (m) bring('f:' + m.lab, c);
      return c + .6;
    }
    /* a wire of the old harness: its connectors come off, then it's pulled up and out (a crimped end, at a splice,
       comes with it) */
    function pull(id, s) {
      var k = 'F:' + id, o = WR[k]; if (!o) return s;
      wHl(k, s, .75);
      if (ckind(o.w.a)) wBend(k, 0, s + .2, .4, k0(k, 0), k0(k, 0) + 1);
      if (ckind(o.w.b)) wBend(k, 1, s + .2, .4, k0(k, 1), k0(k, 1) + 1);
      wLift(k, s + .6, .95);
      return s + 1.55;
    }
    /* a screwed-in part (a thermostat) turns out of its hole along its axis, then comes away */
    function unscrew(id, s) {
      var ax = FL.ax && FL.ax[id]; if (!P[id] || !present[id] || !ax) return s;
      present[id] = false;
      pHl(id, s - .3, 2.0);
      pScrew(id, s, 1.4, 0, 6 * Math.PI, 0, 12);
      pOff(id, s + 1.4, .7, [0, 0, 0], [ax.e[0] * 36, ax.e[1] * 36 + 46, ax.e[2] * 36]);
      pOp(id, s + 1.55, .55, 1, 0);
      return s + 2.15;
    }
    function screwIn(id, s, appear) {
      var ax = FL.ax && FL.ax[id]; if (!P[id] || !ax) return s;
      present[id] = true;
      if (appear) { pScrew(id, s, .001, 6 * Math.PI, 6 * Math.PI, 16, 16); pOp(id, s, .45, 0, 1); s += .5; }
      pHl(id, s, 2.0);
      pScrew(id, s, 1.5, 6 * Math.PI, 0, 16, 0);
      return s + 1.6;
    }
    /* a mounted part: it comes up to its place and settles there */
    var FROM = { ssr: [0, 0, 42], pcb: [0, 0, 42], screen: [0, 0, 60], psens: [0, 34, 0], tof: [0, -30, 0], encl: [0, 0, -40], shelly: [0, 0, -40] };
    function mount(id, s) {
      if (!P[id] || present[id] || !tparts[id]) return s;
      present[id] = true;
      var fr = FROM[id] || [0, 30, 0];
      pOff(id, s, .001, fr, fr); pOp(id, s, .4, 0, 1); pHl(id, s, 2.0);
      pOff(id, s + .35, 1.0, fr, [0, 0, 0]);
      return s + 1.45;
    }
    /* a connector that waited for its part goes on */
    function plugOn(k, end, at) {
      var o = WR[k]; if (!o) return at;
      var tn = end ? o.w.b : o.w.a;
      wHl(k, at - .1, .8);
      if (ckind(tn) === 'fork') { sTurn(tn, at - .35, .35, 0, 2.5, 0, 3 * Math.PI); sTurn(tn, at + .3, .45, 2.5, 0, 3 * Math.PI, 0); }
      wBend(k, end, at, .35, 1, 0);
      return at + .45;
    }
    /* the waiting connectors go on one at a time; a wire that shares its connector with one of them goes on with it */
    function flush(pid, s, gapT) {
      var w = waiting[pid] || [], at = {}, n = 0; waiting[pid] = [];
      w.forEach(function (x) {
        var t = x.sh && at[x.sh] != null ? at[x.sh] : null;
        if (t != null) { wHl(x.k, t - .1, .8); wBend(x.k, x.end, t, .35, 1, 0); }
        else { t = s + n++ * (gapT || .3); plugOn(x.k, x.end, t); }
        at[x.k.slice(2)] = t;
      });
      return s + n * (gapT || .3) + .3;
    }

    /* a new run goes in: its first connector on, the wire laid along its route, its second connector on. An end whose
       part isn't in yet (the PCB, the screen, the cover's earth tab) waits, loose, for that part's step */
    var plan = cx.ip.plan || [], totalIn = 0, nIn = 0, defer = {};
    plan.forEach(function (pl) { totalIn += pl.runs.length; });
    if (has('p3d')) defer.TC = 'p3d';
    function runsAt(id) { var out = []; plan.forEach(function (pl) { if (pl.s && pl.s.id === id) pl.runs.forEach(function (r) { if (!inst[r] && (!defer[r] || defer[r] === id)) out.push(r); }); }); if (has(id)) Object.keys(defer).forEach(function (r) { if (defer[r] === id && !inst[r] && out.indexOf(r) < 0 && cx.S.tw[r]) out.push(r); }); return out; }
    /* two wires crimped into one connector (the data's share, where the end is a connector "for two wires" or "two
       leads", not a piggyback or a splice): the second one to go in goes into the connector the first put on */
    var skipConn = {}, RUN = {}, TWO = /\b(two|three) (wires|leads)\b/i;
    (v.runs || []).forEach(function (r) { RUN[r.id] = r; });
    function coOn(id, i) {
      var r = RUN[id], sh = r && r.share && r.share[i];
      if (!sh || !sh.length || !TWO.test((r.ends || [])[i] || '')) return null;
      for (var n = 0; n < sh.length; n++) {
        var q = RUN[sh[n]], qs = (q && q.share) || [[], []];
        if (!q || !inst[q.id]) continue;
        var j = qs[0].indexOf(id) >= 0 ? 0 : qs[1].indexOf(id) >= 0 ? 1 : -1;
        if (j >= 0 && TWO.test((q.ends || [])[j] || '')) return { id: q.id, lab: (q.lab || [])[j] && q.lab[j] !== q.id ? q.lab[j] : '' };
      }
      return null;
    }
    var LOOSE ={ sock: 'its socket end goes on once the socket is in the enclosure', pcb: 'its PCB end goes on in the plug-in step', screen: 'its screen end goes on with the screen', cup: 'its cup warmer end goes on with the cover', ssr: 'its SSR end goes on once the SSR is in' };
    function install(id, stepId) {
      var k = 'T:' + id, o = WR[k];
      if (!o || inst[id] || !cx.S.tw[id]) return;
      inst[id] = true; nIn++;
      var ends = [o.w.a, o.w.b].map(endPart), loose = [false, false], br = [], notes = [], wt = [null, null];
      ends.forEach(function (pid, i) {
        if (!pid || present[pid]) return;
        if (MT[pid]) { loose[i] = true; wt[i] = { k: k, end: i }; (waiting[pid] || (waiting[pid] = [])).push(wt[i]); if (LOOSE[pid] && notes.indexOf(LOOSE[pid]) < 0) notes.push(LOOSE[pid]); }
        else if (P[pid] && (tparts[pid] || fparts[pid])) br.push(pid);
      });
      var same = [false, false];
      [o.w.a, o.w.b].forEach(function (tn, i) {
        var p = coOn(id, i); if (!p) return;
        var lab = (o.w.lab || [])[i] || ((RUN[id] || {}).lab || [])[i] || '';
        if (lab === id) lab = '';
        skipConn[k + '|' + i] = 1;
        if (wt[i]) wt[i].sh = p.id; else same[i] = true;
        notes.push('it shares ' + (lab ? 'its ' + lab + ' ' : p.lab ? 'the ' + p.lab + ' ' : 'a ') + (ckind(tn) === 'fork' ? 'fork' : 'connector') + ' with ' + p.id + (wt[i] ? '' : ', already on'));
      });
      var live = ends.indexOf('l4b') >= 0 ? sents(lines('p4i').filter(function (q) { return /L4b stays loose/.test(q); })[0] || '').filter(function (q, i) { return i < 2 && /L4b|live/.test(q); }).join(' ').trim() : '';
      var m = '<b>' + esc(id) + '</b> · ' + esc(cx.runText(id) || '') + (notes.length ? '. ' + esc(notes.join('; ').replace(/^./, function (c) { return c.toUpperCase(); })) : '') + (live ? '. ' + md(live) : '');
      beat({
        k: 'In ' + nIn + ' of ' + totalIn + ' · ' + (stepId ? sname(stepId) : 'Also on the map'), m: m, label: id, d: live || same[0] || same[1] || (wt[0] && wt[0].sh) || (wt[1] && wt[1].sh) ? rt(m) : 0, gap: .12,
        shot: function (t0) { look(t0, { keys: [k], parts: br, min: 46, k: 1.22 }); },
        fn: function (t0) {
          var s = t0 + .2, D = clamp(.6 + o.len / 280, .75, 1.45);
          br.forEach(function (p, i) { bring(p, s - .1 + i * .08); });
          (succ[id] || []).forEach(function (fk) { wOp(fk, s, .5, .7, 0); });
          wHl(k, s, D + 1.0);
          [0, 1].forEach(function (i) { wBend(k, i, s, .001, 1, 1); });
          var tA = o.w.a;
          if (same[0]) wBend(k, 0, s + .02, .001, 1, 0);
          else if (!loose[0] && ckind(tA)) { if (ckind(tA) === 'fork') { sTurn(tA, s - .05, .3, 0, 2.5, 0, 3 * Math.PI); sTurn(tA, s + .6, .45, 2.5, 0, 3 * Math.PI, 0); } wBend(k, 0, s + .2, .35, 1, 0); }
          else if (!loose[0]) wBend(k, 0, s + .02, .001, 1, 0);
          wGrow(k, s, D);
          var tB = o.w.b, e = s + D;
          if (same[1]) wBend(k, 1, e, .001, 1, 0);
          else if (!loose[1] && ckind(tB)) { if (ckind(tB) === 'fork') { sTurn(tB, e - .3, .3, 0, 2.5, 0, 3 * Math.PI); sTurn(tB, e + .35, .45, 2.5, 0, 3 * Math.PI, 0); } wBend(k, 1, e, .35, 1, 0); e += .45; }
          else if (!loose[1]) wBend(k, 1, e, .001, 1, 0);
          return e + .3;
        }
      });
    }
    var STOP = { the: 1, and: 1, with: 1, into: 1, onto: 1, from: 1, your: 1, its: 1, for: 1, then: 1 };
    function words(s) { return String(s || '').toLowerCase().split(/[^a-z0-9]+/).filter(function (w) { return w.length > 2 && !STOP[w]; }); }
    function caption(id, shotFn, fnx, d) {
      var g = guide(id), L = lines(id), tw = words(title(id));
      var same = g.length && words(g[0].t).some(function (w) { return tw.indexOf(w) >= 0; });
      var sm = summ(id), m = same ? gmain(g[0]) : sm ? md(sm) : L.length ? md(L[0]) : g.length ? gmain(g[0]) : md(title(id));
      beat({ k: sname(id), m: m, label: title(id), shot: shotFn || function (t0) { area(t0, 'whole'); }, fn: fnx, d: d });
    }
    var whole = function (t0) { area(t0, 'whole'); };

    /* ================= Phase 2: open it up ================= */
    var nF = Object.keys(f.runs || {}).length, P2 = sname('p2a') || 'Phase 2', L2 = lines('p2a');
    var prof = (cx.GM && cx.GM.get && cx.GM.get()) || {}, evo = v.fam === 'GCP' && /^(EVO|E24)$/.test(prof.model || '');
    beat({ k: 'Out of the box', m: esc('The machine as it comes, closed and plugged in. Its factory drawing has ' + nF + ' wires inside.' + (evo ? ' That drawing is of the Classic Pro: an Evo Pro or E24 can have connector blocks and other colors.' : '')), label: 'Out of the box', d: evo ? 3.4 : 2.4, shot: function (t0) { area(t0, 'low'); } });
    beat({
      k: P2, m: md(L2[0] || 'Switch off and unplug.'), label: 'Unplug', shot: function (t0) { area(t0, 'cord'); },
      fn: function (t0) {
        var a = t0 + .5, c = a + 1.05;
        pLab('x:cord', t0, 3.2);
        pOff('x:cord', 0, .001, [0, 0, DZ], [0, 0, DZ]); pOff('x:plug', 0, .001, [0, 0, DZ], [0, 0, DZ]);
        pOff('x:plug', a, .7, [0, 0, DZ], [0, 0, DZ + 14]);
        pOff('x:cord', c, .75, [0, 0, DZ], [0, 0, DZ - 26]); pOff('x:plug', c, .75, [0, 0, DZ + 14], [0, 0, DZ - 12]);
        pOp('x:cord', c + .7, .5, 1, 0); pOp('x:plug', c + .7, .5, 1, 0);
        return c + 1.3;
      }
    });
    beat({
      k: P2, m: md(L2[1] || 'Take out the water tank and the drip tray.'), label: 'Tank and tray out', shot: function (t0) { area(t0, 'low'); },
      fn: function (t0) { pLab('x:tank', t0, 1.4); pLab('x:tray', t0, 1.7); pOp('x:tank', t0 + .45, .8, 1, 0); pOp('x:tray', t0 + .75, .8, 1, 0); return t0 + 1.7; }
    });
    beat({
      k: P2, m: md(L2[2] || 'Undo the two screws on top.'), label: 'Two top screws', shot: function (t0) { look(t0, { parts: ['x:scr1', 'x:scr2'], dir: [-.5, .72, -.48], min: 112 }); },
      fn: function (t0) {
        var e = t0;
        ['x:scr1', 'x:scr2'].forEach(function (id, i) { var a = t0 + .35 + i * .45; pHl(id, t0, 2.9); pScrew(id, a, 1.2, 0, 6 * Math.PI, 0, 7); pOff(id, a + 1.2, .6, [0, 0, 0], [0, 34, 0]); e = pOp(id, a + 1.3, .5, 1, 0); });
        return e;
      }
    });
    var lidParts = ['x:cover'].concat((FL.with_cover || []).filter(function (id) { return !/^x:scr/.test(id); })), cupF = WKEYS.filter(function (k) { return /^F:/.test(k) && endOn(k, 'cup') >= 0; });
    beat({
      k: P2, m: md(L2[3] || 'Lift the cover off.'), label: 'Top cover off', shot: function (t0) { look(t0, { parts: ['x:cover'], dir: [-.7, .55, .55], k: 1.05 }); },
      fn: function (t0) {
        var a = t0 + .35, c = a + 1.35;
        act(a, .001, function (p) { if (p >= 1) open = true; });
        pLab('x:cover', t0, 2.4);
        lidParts.forEach(function (id) { pOff(id, a, .8, [0, 0, 0], [0, 18, 0]); });
        cupF.forEach(function (k) { wHl(k, a, 1.6); wBend(k, endOn(k, 'cup'), a + .55, .5, 0, 1); });
        lidParts.forEach(function (id) { pOff(id, c, .9, [0, 18, 0], [0, 140, 0]); pOp(id, c + .3, .6, I.p[id], 0); });
        present.cup = false;
        return c + 1.15;
      }
    });
    beat({
      k: P2, m: md(L2[4] || 'Lift out the water funnel.'), label: 'Funnel out', shot: function (t0) { area(t0, 'top'); },
      fn: function (t0) { return t0 + 1; }
    });
    var goIds = (f.go || []).filter(function (id) { return WR['F:' + id]; });
    beat({ k: 'Inside', m: esc(nF + ' factory wires, as the factory drawing has them'), label: 'Inside', d: 2.2, shot: whole });
    if (SI) {
      var stayIds = (f.stay || []).filter(function (id) { return WR['F:' + id]; });
      beat({
        k: 'Inside', m: esc('This install changes ' + goIds.length + ' of them: a stock connector moves at one end or both. The rest stay, grey from here on'), label: 'What stays', d: 2.8, shot: whole,
        fn: function (t0) { stayIds.forEach(function (id) { wGrey('F:' + id, t0 + .3, .8, .5); }); return t0 + 1.2; }
      });
    }
    if (has('p2p')) beat({ k: sname('p2p'), m: md(lines('p2p')[0] || title('p2p')), label: 'Photograph', d: 3.4, shot: function (t0) { area(t0, 'whole', 1.0, 3.2); } });
    ['p2b', 'p2b2'].forEach(function (id) {
      if (!has(id)) return;
      var L = lines(id), m = SI ? (L.filter(function (s) { return /move/.test(s); })[0] || L[0]) : L[0];
      var labs = [];
      if (SI) cx.rem.forEach(function (x) { var o = WR['F:' + x.id]; ((rel[x.id] || {}).mv || []).forEach(function (mv) { var tn = mv.end ? o.w.b : o.w.a; if (TM[tn]) labs.push([mv.lab, v3(TM[tn].p).add(v3(TM[tn].e).multiplyScalar(6))]); }); });
      beat({
        k: sname(id), m: md(m || title(id)), label: 'Labels', d: labs.length ? 3.6 : null,
        shot: function (t0) { if (labs.length) look(t0, { pts: labs.map(function (x) { return x[1]; }), k: 1.15, min: 80 }); else area(t0, 'whole'); },
        fn: function (t0) { labs.forEach(function (x, i) { fLab(x[0], x[1], t0 + .3 + i * .12, 3.3 - i * .12); }); return t0 + 1; }
      });
    });
    [['p2d', ['swP', 'swB', 'swS', 'housing']], ['p2e', ['swP', 'housing']], ['p2e2', ['swP', 'housing']], ['p2f', ['sock']], ['p2g', ['pump']]].forEach(function (x) {
      if (!has(x[0])) return;
      var ps = x[1].filter(function (id) { return present[id]; }), sh = function (t0) { look(t0, { parts: ps, min: 70 }); }, hl = function (t0) { ps.forEach(function (id) { pHl(id, t0, 2.6); }); return t0 + 1.2; };
      /* on Plug-and-Play the harness brings the earth wires, so the inlet step is the inlet alone (the runbook's line for it) */
      var cw = !SI && x[0] === 'p2f' && lines('p2f').filter(function (q) { return /Plug-and-Play/.test(q); })[0];
      if (cw) beat({ k: sname(x[0]), m: md(cw), label: title(x[0]), shot: sh, fn: hl });
      else if (guide(x[0]).length > 1) beat({ k: sname(x[0]), m: gtitles(x[0]), label: title(x[0]), shot: sh, fn: hl });
      else caption(x[0], sh, hl);
    });
    /* Plug-and-Play wiring: the old harness comes out here (the runbook's Phase 2), a part of the machine at a time.
       The leads the new harness reuses (the lamps' own, the pump fuse's) are cut free and stay */
    var outs = {}, left = {};
    function leaves(id, at) {
      (f.ends[id] || []).forEach(function (p) { if (outs[p] && --left[p] === 0) { pOp(p, at, .5, 1, 0); present[p] = false; delete outs[p]; } });
    }
    if (!SI) {
      (f.out || []).forEach(function (p) { if (!/^(bt|st)$/.test(p) && present[p]) { outs[p] = 1; left[p] = 0; } });
      var fuseOut = !!(P.bfuse && I.p.bfuse > 0 && !drawn(tparts.boiler, '.fuse'));
      goIds.forEach(function (id) { (f.ends[id] || []).forEach(function (p) { if (outs[p]) left[p]++; }); });
      var kept = goIds.filter(function (id) { return rel[id] && rel[id].nb != null; }), pulled = goIds.filter(function (id) { return kept.indexOf(id) < 0; });
      kept.forEach(function (id) { var nb = rel[id].nb; if (nb) (succ[nb] || (succ[nb] = [])).push('F:' + id); });
      var lh = lines('p2h').filter(function (s) { return /stock harness/.test(s); })[0] || 'Take out the stock harness.';
      var A = lib.areas || {}, grp = {}, ORD = ['front', 'boiler', 'pump', 'rear'];
      pulled.forEach(function (id) {
        var o = WR['F:' + id], c = new T.Vector3(); o.sm.forEach(function (q) { c.add(q); }); c.divideScalar(o.sm.length);
        var best = 'rear', bd = 1e9; ORD.forEach(function (a) { if (A[a]) { var d = c.distanceTo(v3(A[a].c)); if (d < bd) { bd = d; best = a; } } });
        (grp[best] || (grp[best] = [])).push(id);
      });
      var nOut = 0, first = true;
      ORD.forEach(function (a) {
        var ids = grp[a] || [];
        for (var i = 0; i < ids.length; i += 7) (function (ch) {
          var n0 = nOut + 1; nOut += ch.length;
          beat({
            k: 'Out ' + n0 + (ch.length > 1 ? ' to ' + nOut : '') + ' of ' + pulled.length + ' · ' + sname('p2h'),
            m: first ? md(lh) : '<b>' + esc(ch.join(', ')) + '</b> ' + esc(ch.length > 1 ? 'come out' : 'comes out'), label: 'Old harness ' + n0, d: 0,
            shot: function (t0) { look(t0, { keys: ch.map(function (id) { return 'F:' + id; }), k: 1.15, min: 60 }); },
            fn: function (t0) { var e = t0; ch.forEach(function (id, j) { var s = t0 + .3 + j * .38; e = pull(id, s); leaves(id, e - .3); }); return e + .1; }
          });
          first = false;
        })(ids.slice(i, i + 7));
      });
      if (fuseOut) {
        var fl = lines('p3a').filter(function (q) { return /one-shot thermal fuse comes out/.test(q); })[0] || '', fs = sents(fl);
        var fm = fs.slice(0, 1).concat(fs.filter(function (q) { return /^If your kit has none/.test(q); })).join(' ').trim();
        beat({ k: sname('p2h'), m: md(fm || 'With a resettable fuse, the stock one-shot thermal fuse comes out with the old harness.'), label: 'Stock fuse', shot: function (t0) { look(t0, { parts: ['bfuse', 'st'], min: 62 }); },
          fn: function (t0) { pHl('bfuse', t0, 1.6); pOff('bfuse', t0 + .5, .8, [0, 0, 0], [0, 40, 0]); pOp('bfuse', t0 + .8, .5, 1, 0); present.bfuse = false; return t0 + 1.4; } });
      }
      var reuse = kept.filter(function (id) { return rel[id].nb; }), idle = kept.filter(function (id) { return !rel[id].nb; });
      if (kept.length) beat({
        k: sname('p2h'), m: (reuse.length ? '<b>' + esc(reuse.join(', ')) + '</b> ' + esc('stay: leads the new harness reuses, cut free of the old splices; they get new ends later.') + ' ' : '') +
          (idle.length ? '<b>' + esc(idle.join(', ')) + '</b> ' + esc((idle.length > 1 ? 'stay' : 'stays') + ' on the unused brew lamp.') : ''), label: 'Leads kept', d: 3.2,
        shot: function (t0) { look(t0, { keys: kept.map(function (id) { return 'F:' + id; }), min: 70 }); },
        fn: function (t0) {
          kept.forEach(function (id) {
            var k = 'F:' + id, o = WR[k], cut = /^J\d$/.test(endPart(o.w.a)) ? 0 : /^J\d$/.test(endPart(o.w.b)) ? 1 : -1;
            wHl(k, t0, 1.6); if (cut >= 0) wBend(k, cut, t0 + .3, .45, k0(k, cut), k0(k, cut) + 1); wGrey(k, t0 + .9, .6, .7); leaves(id, t0 + .9);
          });
          return t0 + 1.6;
        }
      });
    }

    /* ================= Phases 3 to 5, in the runbook's order ================= */
    var seq = (cx.ip.seq || []).filter(function (s) { return s.phase >= 3 && s.phase <= 5; });
    var stopAt = seq.map(function (s) { return s.id; }).filter(function (id) { return /^p5(d|s)$/.test(id); })[0];
    /* which step each stock connector moves at: off the brew thermostat when it comes out; otherwise the step of the
       first new run that lands on it, or for one that's parked or moved to another spade, the first step about the
       part it sits on */
    var remAt = {}, remLate = [];
    function moveStep(x, R, m) {
      var e = (R.ends || [])[m.end] || {}, best = null, bk = 1e9, fe = (f.ends[x.id] || [])[m.end], i;
      if (e.k === 'bt' && seq.some(function (q) { return q.id === 'p3a'; })) return 'p3a';
      (m.to || []).forEach(function (rid) { var r = cx.ip.rank[rid]; if (r && r.step && r.k < bk) { bk = r.k; best = r.step.id; } });
      if (best) return best;
      var re = new RegExp('(^|[^\\w-])' + m.lab.replace(/[^\w-]/g, '') + '($|[^\\w-])');
      for (i = 0; i < seq.length; i++) if (guide(seq[i].id).some(function (q) { return re.test(q.t); })) return seq[i].id;
      for (i = 0; i < seq.length; i++) if (seq[i].parts.indexOf(fe) >= 0) return seq[i].id;
      return x.step ? x.step.id : '';
    }
    if (SI) cx.rem.forEach(function (x) {
      var R = rel[x.id] || {}, mv = R.mv || [];
      function put(st, it) { if (st) (remAt[st] || (remAt[st] = [])).push(it); else remLate.push(it); }
      mvLeft[x.id] = mv.length;
      if (!mv.length) put(x.step ? x.step.id : '', { fid: x.id, m: null });
      mv.forEach(function (m) { put(moveStep(x, R, m), { fid: x.id, m: m }); });
    });
    function note(x) { if (!x.m) return x.fid + ' comes off'; var mm = /^stock: (.*); now: (.*)$/.exec(x.m.note || ''); return x.m.lab + ' comes ' + (mm ? mm[1] + ', now ' + mm[2] : 'off'); }
    function rehomeBeats(id, list, g0) {
      var groups = [], byG = {};
      list.forEach(function (x) {
        var lab = x.m ? x.m.lab.replace(/[^\w-]/g, '') : null;
        var g = g0 || (lab ? guide(id).filter(function (q) { return new RegExp('(^|[^\\w-])' + lab + '($|[^\\w-])').test(q.t); })[0] : null), gk = g ? g.t : '';
        if (!byG[gk]) { byG[gk] = { g: g, xs: [] }; groups.push(byG[gk]); }
        byG[gk].xs.push(x);
      });
      /* in the part guide's own order */
      groups.sort(function (x, y) { return (x.g ? x.g.n : 99) - (y.g ? y.g.n : 99); });
      groups.forEach(function (G) {
        if (G.g) usedG[id + '|' + G.g.t] = 1;
        var fids = G.xs.map(function (x) { return x.fid; }).filter(function (v2, i, a) { return a.indexOf(v2) === i; });
        var keys = fids.map(function (fid) { return 'F:' + fid; }).concat(G.xs.filter(function (x) { return x.m && WR['S:f:' + x.m.lab] && stkOn['f:' + x.m.lab]; }).map(function (x) { return 'S:f:' + x.m.lab; }));
        beat({
          k: 'Moves · ' + (id ? sname(id) : 'Also on the map'), m: G.g ? gmain(G.g) : '<b>' + esc(fids.join(', ')) + '</b> · ' + esc(G.xs.map(note).filter(function (q, i, a) { return a.indexOf(q) === i; }).join('; ')), label: fids.join(', '), d: 0, gap: .12,
          shot: function (t0) { look(t0, { keys: keys, min: 50, k: 1.2 }); },
          fn: function (t0) { var e = t0; G.xs.forEach(function (x, j) { e = rehome(x.fid, x.m, t0 + .15 + j * .45); }); return e + .2; }
        });
      });
    }
    var usedG = {};
    function doRuns(id) {
      var rr = runsAt(id);
      if (!rr.length) return false;
      var g = guide(id).filter(function (x) { return !/^check/i.test(x.t) && !usedG[id + '|' + x.t]; });
      var lj = id === 'p3j' ? lines(id).filter(function (q) { return /lower than|right side/.test(q); }) : [];
      if (lj.length) beat({ k: sname(id), m: md(lj.join(' ')), label: title(id), shot: function (t0) { look(t0, { parts: ['psens'], min: 64 }); } });
      else if (g.length && (!/^p3/.test(id) || id === 'p3d')) beat({ k: sname(id), m: g.map(function (x, i) { return i ? '<b>' + esc(x.t) + '.</b>' : gmain(x); }).join(' '), label: title(id), shot: whole });
      rr.forEach(function (r) { install(r, id); });
      return true;
    }
    var done = {};
    seq.forEach(function (st) {
      var id = st.id;
      if (done.stop || done[id]) return;
      done[id] = 1;
      if ((st.phase === 5 || id === 'p4z') && !done.late) late();
      var did = false;
      if (remAt[id] && id !== 'p3a') { rehomeBeats(id, remAt[id]); did = true; }
      if (id === 'p3a') {
        var L3 = lines('p3a'), K3 = sname('p3a');
        beat({ k: K3, m: md(L3[0] || title('p3a')), label: 'The boiler', shot: function (t0) { area(t0, 'boiler'); }, fn: function (t0) { pLab('boiler', t0, 2.6); return t0 + 1; } });
        if (remAt.p3a) rehomeBeats('p3a', remAt.p3a, gs('p3a', 'Unplug the brew thermostat'));
        var bt = gs('p3a', 'Unscrew the thermostat');
        if (present.bt) beat({ k: K3, m: gmain(bt, 'Unscrew the brew thermostat.'), label: 'Brew thermostat out', shot: function (t0) { look(t0, { parts: ['bt'], min: 58 }); }, fn: function (t0) { return unscrew('bt', t0 + .4); } });
        if (!SI && present.st) beat({ k: K3, m: md(L3.filter(function (s) { return /steam thermostat too/.test(s); })[0] || 'Unscrew the steam thermostat too.'), label: 'Steam thermostat out', shot: function (t0) { look(t0, { parts: ['st'], min: 58 }); }, fn: function (t0) { return unscrew('st', t0 + .4); } });
        did = true;
      } else if (id === 'p3c') {
        var gp = gs('p3c', 'Paste on the thread'), gsi = gs('p3c', 'Screw it in, barely finger tight');
        beat({ k: sname('p3c'), m: gmain(gp, 'Thermal paste on the thermocouple\'s thread.'), label: 'Paste', shot: function (t0) { look(t0, { parts: ['tc'], min: 52 }); }, fn: function (t0) { pScrew('tc', t0, .001, 6 * Math.PI, 6 * Math.PI, 16, 16); pOp('tc', t0, .45, 0, 1); pHl('tc', t0, 2.5); present.tc = true; return t0 + 1; } });
        beat({ k: sname('p3c'), m: gmain(gsi, 'Screw it in, barely finger tight.'), label: 'Thermocouple in', shot: function (t0) { look(t0, { parts: ['tc'], min: 52 }); }, fn: function (t0) { return screwIn('tc', t0 + .2, false); } });
        did = true;
      } else if (id === 'p3r') {
        if (!SI && tparts.rf) {
          var g3 = guide('p3r');
          if (present.st) beat({ k: sname('p3r'), m: gmain(gs('p3r', 'Steam thermostat out')), label: 'Steam thermostat out', shot: function (t0) { look(t0, { parts: ['st'], min: 58 }); }, fn: function (t0) { return unscrew('st', t0 + .4); } });
          beat({ k: sname('p3r'), m: gmain(gs('p3r', 'Fuse in, hand tight'), (g3[0] || {}).t), label: 'Resettable fuse in', shot: function (t0) { look(t0, { parts: ['rf'], min: 56 }); }, fn: function (t0) { return screwIn('rf', t0 + .2, true); } });
        } else beat({ k: sname('p3r'), m: md(summ('p3r', 2) || title('p3r')) + ' ' + esc(SI ? 'The stock-wiring drawing leaves it out, so the film does too.' : 'This drawing leaves it out, so the film does too.'), label: title('p3r'), shot: function (t0) { look(t0, { parts: ['st', 'boiler'], min: 70 }); } });
        did = true;
      } else if (id === 'p3e') {
        var L3e = lines('p3e').filter(function (q) { return /kit came with/.test(q); })[0];
        beat({ k: sname('p3e'), m: '<b>' + esc('A pressure tap block or a T-fitting.') + '</b> ' + md(L3e || ''), label: 'Pressure sensor', shot: function (t0) { look(t0, { parts: ['psens'], min: 60 }); }, fn: function (t0) { return mount('psens', t0 + .2); } });
        did = true;
      } else if (/^p3[ihfg]$/.test(id)) {
        /* the sensor's plumbing: the model has no pipes to show it on, so its part guide's steps by title */
        if (guide(id).length) beat({ k: sname(id), m: gtitles(id), label: title(id), shot: function (t0) { look(t0, { parts: ['psens'], min: 64 }); }, fn: function (t0) { pLab('psens', t0, 2.5); return t0 + 1; } });
        did = true;
      } else if (id === 'p3k' || id === 'p4k' || id === 'p4m' || id === 'p4z') {
        caption(id, id === 'p3k' ? function (t0) { area(t0, 'boiler'); } : whole);
        did = true;
      } else if (id === 'p4a' || id === 'p4h') {
        var gq = guide(id);
        beat({ k: sname(id), m: gq.length ? gq.slice(0, 2).map(function (x, i) { return i ? '<b>' + esc(x.t) + '.</b> ' + md(sent1(x.d)) : gmain(x); }).join(' ') : md(lines(id)[0] || title(id)), label: 'SSR in', shot: function (t0) { look(t0, { parts: ['ssr'], min: 64 }); }, fn: function (t0) { return flush('ssr', mount('ssr', t0 + .2)); } });
        did = true;
      } else if (id === 'p4p') {
        beat({ k: sname('p4p'), m: md(lines('p4p')[1] || lines('p4p')[0] || title('p4p')), label: 'PCB in', shot: function (t0) { look(t0, { parts: ['pcb'], min: 70 }); }, fn: function (t0) { return mount('pcb', t0 + .2); } });
        did = true;
      } else if (id === 'p4t') {
        beat({ k: sname('p4t'), m: gmain(gs('p4t', 'Down the side, then over the tank'), title('p4t')), label: 'ToFnLED in', shot: function (t0) { look(t0, { parts: ['tof'], min: 70 }); }, fn: function (t0) { return mount('tof', t0 + .2); } });
        did = true;
      } else if (id === 'p4s') {
        beat({ k: sname('p4s'), m: gmain(gs('p4s', 'Move the socket into the enclosure'), title('p4s')), label: 'Shelly in', shot: function (t0) { look(t0, { parts: ['encl', 'sock'], min: 90 }); },
          fn: function (t0) { var e = mount('encl', t0 + .2); if (DZ) { pHl('sock', e, 1.6); pOff('sock', e, 1.0, [0, 0, DZ], [0, 0, 0]); present.sock = true; e = flush('sock', e + 1.1); } return mount('shelly', e); } });
        did = true;
      } else if (id === 'p5a') {
        var gsc = guide('p5a');
        if (gsc.length > 1) beat({ k: sname('p5a'), m: gtitles('p5a', function (x) { return x.t === gsc[gsc.length - 1].t; }), label: 'Screen housing', shot: function (t0) { look(t0, { parts: ['screen'], dir: [-.35, .45, 1], min: 80 }); } });
        beat({ k: sname('p5a'), m: gsc.length ? gmain(gsc[gsc.length - 1]) : md(title('p5a')), label: 'Screen', shot: function (t0) { look(t0, { parts: ['screen'], dir: [-.35, .45, 1], min: 80 }); }, fn: function (t0) { var e = mount('screen', t0 + .2); return flush('screen', e); } });
        did = true;
      } else if (id === 'p5b') {
        var L5 = lines('p5b');
        beat({ k: sname('p5b'), m: md(L5[0] || title('p5b')), label: 'Funnel and cover on', shot: function (t0) { look(t0, { parts: ['x:cover'], dir: [-.7, .55, .55], k: 1.05 }); },
          fn: function (t0) {
            var a = t0 + .6;
            lidParts.forEach(function (id) { pOff(id, a, .001, [0, 140, 0], [0, 140, 0]); pOp(id, a, .45, 0, id === 'cup' ? (tparts.cup ? 1 : P.cup && P.cup.d.ctx ? .22 : 0) : 1); pOff(id, a + .1, .85, [0, 140, 0], [0, 18, 0]); pOff(id, a + 1.05, .6, [0, 18, 0], [0, 0, 0]); });
            present.cup = true;
            act(a + 1.65, .001, function (p) { if (p >= 1) open = false; });
            var c = a + 1.1;
            if (SI) cupF.forEach(function (k) { if ((f.stay || []).indexOf(k.slice(2)) >= 0) c = plugOn(k, endOn(k, 'cup'), c); });
            c = flush('cup', c);
            return c + .2;
          } });
        beat({ k: sname('p5b'), m: md(L5[1] || 'Refit the two top screws.'), label: 'Two top screws', shot: function (t0) { look(t0, { parts: ['x:scr1', 'x:scr2'], dir: [-.25, .9, .5], min: 70 }); },
          fn: function (t0) {
            var e = t0;
            ['x:scr1', 'x:scr2'].forEach(function (sid, i) { var a = t0 + .2 + i * .45; pOff(sid, a, .001, [0, 34, 0], [0, 34, 0]); pScrew(sid, a, .001, 6 * Math.PI, 6 * Math.PI, 7, 7); pOp(sid, a, .4, 0, 1); pHl(sid, a, 2.2); pOff(sid, a + .3, .5, [0, 34, 0], [0, 0, 0]); e = pScrew(sid, a + .8, 1.1, 6 * Math.PI, 0, 7, 0); });
            return e;
          } });
        did = true;
      } else if (id === 'p5c') {
        beat({ k: sname('p5c'), m: md((lines('p5c').slice(0, 2)).join(' ') || title('p5c')), label: 'Tank and tray', shot: function (t0) { area(t0, 'low'); }, fn: function (t0) { pOp('x:tank', t0 + .3, .7, 0, 1); pOp('x:tray', t0 + .6, .7, 0, 1); return t0 + 1.4; } });
        did = true;
      } else if (id === stopAt) {
        beat({ k: sname(id), m: md(lines(id)[0] || summ(id) || title(id)), label: 'Plug in', shot: function (t0) { area(t0, 'cord'); },
          fn: function (t0) {
            var a = t0 + .3;
            pOff('x:cord', a, .001, [0, 0, -26], [0, 0, -26]); pOff('x:plug', a, .001, [0, 0, -12], [0, 0, -12]); pOp('x:cord', a, .45, 0, 1); pOp('x:plug', a, .45, 0, 1);
            pOff('x:cord', a + .5, .75, [0, 0, -26], [0, 0, 0]); pOff('x:plug', a + .5, .75, [0, 0, -12], [0, 0, 14]);
            pOff('x:plug', a + 1.45, .7, [0, 0, 14], [0, 0, 0]); pLab('x:cord', t0, 2.6);
            return a + 2.2;
          } });
        done.stop = 1;
        return;
      }
      if (doRuns(id)) did = true;
      if (SI && present.st && id === 'p4b') {
        beat({ k: sname('p4b'), m: md(lines('p4b').filter(function (s) { return /out of the circuit/.test(s); })[0] || 'The steam thermostat is now out of the circuit.'), label: 'Steam thermostat', shot: function (t0) { look(t0, { parts: ['st'], min: 58 }); }, fn: function (t0) { return unscrew('st', t0 + .4); } });
      }
      if (id === 'p4q') {
        var nw = (waiting.pcb || []).length;
        if (nw) beat({ k: sname('p4q'), m: md(lines('p4q').slice(0, 2).join(' ') || title('p4q')), label: 'Plug into the PCB', d: 0, shot: function (t0) { look(t0, { parts: ['pcb'], min: 72, dir: [-.1, .5, 1] }); }, fn: function (t0) { return flush('pcb', t0 + .3, .28); } });
        did = true;
      }
      if (!did && /^p4/.test(id)) caption(id, whole);
    });
    /* runs no step names, and stock-wiring moves no step claims: before Phase 5 (or at the end, if it has none) */
    function late() {
      done.late = 1;
      if (remLate.length) { rehomeBeats('', remLate); remLate = []; }
      plan.forEach(function (pl) { pl.runs.forEach(function (r) { if (!inst[r] && !defer[r]) install(r, pl.s ? pl.s.id : null); }); });
    }
    if (!done.late) late();
    ['pcb', 'screen', 'cup', 'ssr'].forEach(function (pid) { if ((waiting[pid] || []).length) { mount(pid, t); t = flush(pid, t + .3) + .2; } });

    /* ================= the end: what's under the cover now ================= */
    var nRun = Object.keys(inst).filter(function (id) { return !/^(TC|PS|SCR|TOF)$/.test(id); }).length;
    beat({
      k: 'Your wiring', m: esc(nRun + ' runs' + (Object.keys(inst).length > nRun ? ', and the sensor and screen cables' : '') + (SI ? '. Grey: the factory wires that stay' : '') + '. The cover is drawn see-through, to show them'), label: 'Your wiring', d: 3.2, shot: whole,
      fn: function (t0) {
        act(t0 + .2, .001, function (p) { if (p >= 1) open = true; });
        ['x:cover', 'x:scr1', 'x:scr2'].forEach(function (id) { pOp(id, t0 + .2, .8, 1, id === 'x:cover' ? .1 : 0); });
        Object.keys(stkOn).forEach(function (p) { if (!stkShown[p] && WR['S:' + p]) { stkShown[p] = true; bring(p, t0 + .2); wOp('S:' + p, t0 + .3, .6, 0, 1); } });
        WKEYS.forEach(function (k) { if (/^F:/.test(k) && !SI && (rel[k.slice(2)] || {}).nb === '') wOp(k, t0 + .2, .6, .7, 0); });
        return t0 + 1.2;
      }
    });
    var END = t;
    acts.sort(function (x, y) { return x.t0 - y.t0 || x.n - y.n; });
    b.track(0, END, function (p) { render(p * END); });

    /* ----- drawing a moment ----- */
    var PB = {}, SKM = {}, CN = {}, CGEO = {}, QA = new T.Quaternion(), VA = new T.Vector3(), VB = new T.Vector3(), CT = new T.Color(), WHITE = new T.Color(0xffffff);
    PIDS.forEach(function (id) { var o = P[id]; PB[id] = { lp: o.lab ? o.lab.pos.clone() : null }; });
    if (P.ssr) P.ssr.meshes.forEach(function (m) { var k = m.userData.k; if (k) (SKM[k] || (SKM[k] = [])).push({ m: m, p: m.position.clone(), q: m.quaternion.clone() }); });
    function geo(o, kA, kB) {
      if (!o._g0) o._g0 = o.mesh.geometry;
      var q = Math.round(kA * 40) / 40, r = Math.round(kB * 40) / 40;
      if (!q && !r) return o._g0;
      var id = q + ',' + r, keep = (q === 0 || q === 1) && (r === 0 || r === 1), c = o._gc || (o._gc = {});
      if (keep && c[id]) return c[id];
      if (!keep && o._gt && o._gtid === id) return o._gt;
      var pts = o.w.p.map(v3), n = pts.length, ta = TM[o.w.a], tb = TM[o.w.b];
      if (ta && q) { var ea = v3(ta.e).multiplyScalar(SL * q); pts[0].add(ea); pts[1].add(ea); if (n > 4) pts[2].addScaledVector(ea, .4); }
      if (tb && r) { var eb = v3(tb.e).multiplyScalar(SL * r); pts[n - 1].add(eb); pts[n - 2].add(eb); if (n > 4) pts[n - 3].addScaledVector(eb, .4); }
      var g = new T.TubeGeometry(new T.CatmullRomCurve3(pts, false, 'centripetal'), o.segs, o.rad, o.RS, false);
      if (keep) c[id] = g; else { if (o._gt) o._gt.dispose(); o._gt = g; o._gtid = id; }
      return g;
    }
    function cgeo(kind, e) {
      var ax = Math.abs(e[0]) > .5 ? 'x' : Math.abs(e[1]) > .5 ? 'y' : 'z', id = kind + ax;
      if (CGEO[id]) return CGEO[id];
      var d = kind === 'plug' ? [6.5, 6.5, 8] : kind === 'fork' ? [7.4, 7.4, .9] : [7.8, 3.6, 11];
      var s = ax === 'x' ? [d[2], d[1], d[0]] : ax === 'y' ? [d[0], d[2], d[1]] : [d[0], d[1], d[2]];
      return (CGEO[id] = new T.BoxGeometry(s[0], s[1], s[2]));
    }
    var COFF = { spade: -3.4, plug: 3.6, fork: -2.6 };
    function conn(o, k, s) {
      var c = CN[k];
      if (c === undefined) c = CN[k] = [o.w.a, o.w.b].map(function (tn, ei) {
        var kind = ckind(tn); if (!kind || /^S:/.test(k) || skipConn[k + '|' + ei]) return null;
        var tt = TM[tn], m = new T.Mesh(cgeo(kind, tt.e), new T.MeshStandardMaterial({ color: kind === 'fork' ? 0xb7bcc2 : kind === 'plug' ? 0x2c2e33 : 0xffffff, roughness: kind === 'fork' ? .35 : .55, metalness: kind === 'fork' ? .5 : 0, transparent: true }));
        m.userData.tt = tt; m.userData.kind = kind; m.visible = false; m.renderOrder = 1; H.G.fx.add(m); return m;
      });
      for (var i = 0; i < 2; i++) {
        var m = c[i]; if (!m) continue;
        var vis = s.op > .03 && (i === 0 || s.r1 >= .97);
        m.visible = vis; if (!vis) continue;
        var tt = m.userData.tt, kk = i ? s.kB : s.kA;
        m.position.set(tt.p[0], tt.p[1] + s.ly, tt.p[2]).addScaledVector(VA.set(tt.e[0], tt.e[1], tt.e[2]), COFF[m.userData.kind] + SL * kk);
        if (m.userData.kind === 'spade') m.material.color.copy(COL[k] || DEF).lerp(WHITE, .3);
        m.material.opacity = Math.min(1, s.op); m.material.depthWrite = s.op > .98;
      }
    }
    function pushParts() {
      PIDS.forEach(function (id) {
        var o = P[id], s = S.p[id], ax = FL.ax && FL.ax[id];
        o.op = o.opT = s.op; o.kf = 1; o.live = s.hl > 0 && s.op > .3; o.sel = o.live; o.markT = null;
        if (o.badge) o.badge.on = false;
        var moved = s.off[0] || s.off[1] || s.off[2] || s.ang || s.out;
        if (!moved) { if (o._mv) { o.g.position.set(0, 0, 0); o.g.quaternion.identity(); o._mv = false; } }
        else {
          VA.set(s.off[0], s.off[1], s.off[2]);
          if (ax) {
            var e = VB.set(ax.e[0], ax.e[1], ax.e[2]);
            QA.setFromAxisAngle(e, s.ang); VA.addScaledVector(e, s.out);
            VA.add(v3(ax.p)).sub(v3(ax.p).applyQuaternion(QA));
          } else QA.identity();
          o.g.quaternion.copy(QA); o.g.position.copy(VA); o._mv = true;
        }
        if (o.lab) { o.lab.on = !!s.lab && s.op > .25; if (PB[id].lp) o.lab.pos.copy(PB[id].lp).applyQuaternion(o.g.quaternion).add(o.g.position); }
        if (o.edge) { o.box.getCenter(VA); VA.applyQuaternion(o.g.quaternion).add(o.g.position); o.edge.position.copy(VA); o.fill.position.copy(VA); }
      });
      Object.keys(SKM).forEach(function (tn) {
        var s = S.sk[tn] || { out: 0, ang: 0 }, tt = TM[tn], e = tt ? VB.set(tt.e[0], tt.e[1], tt.e[2]) : VB.set(0, 0, 1);
        QA.setFromAxisAngle(e, s.ang);
        SKM[tn].forEach(function (x) { x.m.position.copy(x.p).addScaledVector(e, s.out); x.m.quaternion.copy(QA).multiply(x.q); });
      });
    }
    function pushWires() {
      var dark = H.theme.dark;
      WKEYS.forEach(function (k) {
        var o = WR[k], s = S.w[k], vis = s.op > .012;
        o.op = o.opT = s.op; o.st = null;
        var col = COL[k] || DEF;
        if (s.grey > 0) col = CT.copy(col).lerp(H.theme.muted, s.grey);
        o.mat.color.copy(col); o.mat.emissive.copy(col); o.mat.emissiveIntensity = s.hl ? .75 : dark ? .34 : .2;
        var g = geo(o, vis ? s.kA : 0, vis ? s.kB : 0);
        if (o.mesh.geometry !== g) o.mesh.geometry = g;
        if (s.r1 < .999) H.setRange(o.mesh, o, 0, s.r1); else g.setDrawRange(0, Infinity);
        o.mesh.position.set(0, s.ly, 0);
        if (s.hl && vis && !s.ly && s.r1 >= .999 && s.kA < .01 && s.kB < .01) H.halo(o, H.theme.accent, dark ? .55 : .32);
        else if (o.halo) o.halo.visible = false;
        if (o.bold) o.bold.visible = false;
        var lab = !!s.lab && vis && s.ly < 1 && s.r1 >= .999;
        if (o.tag) { o.tag.on = lab; o.tag.pri = 1; o.tag.el.classList.toggle('sel', lab); o.tag.el.style.borderColor = lab ? (CSS[k] || '') : ''; }
        if (o.e0) { o.e0.on = lab && /^T:/.test(k); o.e1.on = o.e0.on; }
        conn(o, k, s);
      });
    }

    /* ----- the camera: the shot for this moment, eased in from the one before; a drag keeps it until the next ----- */
    var user = -1, cur = -1;
    function onStart() { user = cur; }
    H.ctl.addEventListener('start', onStart);
    function poseOf(s, tt) {
      var dir = s.dir;
      if (s.orb && !RM) dir = s.dir.clone().applyAxisAngle(new T.Vector3(0, 1, 0), s.orb * ease(clamp((tt - s.t0) / s.d, 0, 1)));
      return { c: s.c, dir: dir, dist: H.pose(s.c, s.r, dir).distanceTo(s.c) };
    }
    function camera(tt) {
      if (!shots.length) return;
      var i = 0; while (i + 1 < shots.length && shots[i + 1].t0 <= tt + 1e-6) i++;
      if (i !== cur) { cur = i; if (user !== i) user = -1; }
      if (user === i) return;
      var s = shots[i], q = poseOf(s, tt), k = RM || i === 0 ? 1 : clamp((tt - s.t0) / .9, 0, 1);
      var c = q.c.clone(), dir = q.dir.clone(), dist = q.dist;
      if (k < 1) { var q0 = poseOf(shots[i - 1], s.t0), e = ease(k); c.copy(q0.c).lerp(q.c, e); dir.copy(q0.dir).lerp(q.dir, e).normalize(); dist = Math.exp(Math.log(q0.dist) + (Math.log(q.dist) - Math.log(q0.dist)) * e); }
      H.setCam(c.clone().add(dir.multiplyScalar(dist)), c);
    }
    function render(tt) {
      PIDS.forEach(function (id) { var s = S.p[id]; s.op = I.p[id]; s.off[0] = s.off[1] = s.off[2] = 0; s.ang = 0; s.out = 0; s.hl = 0; s.lab = 0; });
      WKEYS.forEach(function (k) { var s = S.w[k]; s.op = I.w[k]; s.r1 = 1; s.kA = k0(k, 0); s.kB = k0(k, 1); s.ly = 0; s.hl = 0; s.lab = 0; s.grey = 0; });
      if (DZ) S.p.sock.off[2] = DZ;
      for (var sk in S.sk) { S.sk[sk].out = 0; S.sk[sk].ang = 0; }
      FLAB.forEach(function (o) { o.fon = 0; });
      FS.glows.length = 0; flowOn = false; open = false;
      for (var i = 0; i < acts.length; i++) { var a = acts[i]; if (a.t0 > tt + 1e-6) break; a.fn(clamp((tt - a.t0) / a.d, 0, 1)); }
      H.L.forEach(function (o) { if (o.kind === 'pin' || o.kind === 'j') o.on = false; });
      H.walls(!open);
      pushParts(); pushWires();
      FLAB.forEach(function (o) { o.on = !!o.fon; });
      var fw = {};
      if (flowOn && !RM) WKEYS.forEach(function (k) { if (/^T:/.test(k) && inst[k.slice(2)]) fw[k] = { flow: 3 }; });
      FS.wires = fw; FS.anim = flowOn && !RM;
      camera(tt); H.draw();
    }
    function dispose() {
      H.ctl.removeEventListener('start', onStart);
      PIDS.forEach(function (id) {
        var o = P[id]; o.g.position.set(0, 0, 0); o.g.quaternion.identity(); o._mv = false; o.live = false; o.sel = false;
        if (o.lab && PB[id].lp) o.lab.pos.copy(PB[id].lp);
        if (o.edge) { o.box.getCenter(VA); o.edge.position.copy(VA); o.fill.position.copy(VA); }
      });
      Object.keys(SKM).forEach(function (k) { SKM[k].forEach(function (x) { x.m.position.copy(x.p); x.m.quaternion.copy(x.q); }); });
      WKEYS.forEach(function (k) {
        var o = WR[k];
        if (o._g0) o.mesh.geometry = o._g0;
        Object.keys(o._gc || {}).forEach(function (id) { o._gc[id].dispose(); });
        if (o._gt) o._gt.dispose();
        o._gc = o._gt = o._g0 = null; o._gtid = null;
        o.mesh.position.set(0, 0, 0); o.mesh.geometry.setDrawRange(0, Infinity); o.range = null;
        if (o.halo) o.halo.visible = false;
      });
      Object.keys(CN).forEach(function (k) { (CN[k] || []).forEach(function (m) { if (m) { H.G.fx.remove(m); m.material.dispose(); } }); });
      Object.keys(CGEO).forEach(function (k) { CGEO[k].dispose(); });
      FLAB.forEach(function (o) { H.unlabel(o); });
      FS.glows.length = 0; FS.wires = {}; FS.anim = false;
      H.walls(false);
      cx.view._film(null);
    }
    var out = { end: END, render: render, dispose: dispose, _dbg: { acts: acts, shots: shots, S: S, b: b, CN: CN } };
    api.last = out;
    return out;
  }
  var api = { make: make, last: null };
  return api;
})();
