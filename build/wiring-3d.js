/* ---------- the 3D wiring view ----------
   Shared by both sites' wiring pages, the Gaggia's and the Silvia's: nothing in here knows one machine from another,
   so keep the two copies identical. It reads either site's drawing: a part is a .part group (the Gaggia's) or an .ap
   group with its tap area in .phits (the Silvia's). Loaded only when a reader switches the map to 3D, after the
   three.js bundle (window.THREE3D) and the model (window.WM3D, from that site's wiring_3d.py).

   The 2D map stays the one source of truth. It is still in the page, out of sight, and every button, list and link
   works on it exactly as before; this file only mirrors what it shows. W3D.mirror() reads the SVG (which runs and
   parts are there, how visible each is, its color, what is picked, how far the change player has drawn a wire) and
   W3D.create() draws the same state on a simplified model of the machine that can be turned, moved and zoomed.
   W3D.attach() joins the two: it watches the SVG, and hands a tap in the model back to the SVG as a click on the
   same wire, part or socket.

   The model is a guide to where things are, not a drawing to measure from: parts are plain shapes placed roughly
   where they sit, and the wires are routed tidily between the terminals the wiring data names. */
window.W3D = (function () {
  'use strict';
  var T = window.THREE3D;
  var RM = false;
  try { RM = window.matchMedia('(prefers-reduced-motion: reduce)').matches; } catch (e) {}

  /* materials by name */
  var MAT = {
    steel: { c: 0xc3c8ce, m: .35, r: .42 }, alu: { c: 0xaeb3b9, m: .3, r: .55 }, brass: { c: 0xc9a24e, m: .4, r: .42 },
    black: { c: 0x26282c, m: .05, r: .6 }, dark: { c: 0x3a3d43, m: .1, r: .7 }, white: { c: 0xf1eee4, m: 0, r: .7 },
    cream: { c: 0xe6dcc0, m: 0, r: .75 }, pcb: { c: 0x2f7450, m: .05, r: .6 }, red: { c: 0xc8402f, m: 0, r: .5 },
    blue: { c: 0x3168c0, m: 0, r: .5 }, orange: { c: 0xd9772b, m: 0, r: .8 }, copper: { c: 0xb87333, m: .4, r: .4 },
    glass: { c: 0xe6eef3, m: 0, r: .2, o: .6 }, screen: { c: 0x12294a, m: .1, r: .25, e: 0x1d4f90 }, green: { c: 0x2d7a4c, m: 0, r: .6 },
    glassbox: { c: 0x9fb4c8, m: 0, r: .4, o: .22 }, water: { c: 0x7fb2d9, m: 0, r: .2, o: .4 },
    funnel: { c: 0x3d4148, m: .05, r: .55, ds: 1 }, cord: { c: 0x202226, m: 0, r: .7 },
    nylon: { c: 0xefe6d0, m: 0, r: .3, o: .9 }, nylonR: { c: 0xd23a2a, m: 0, r: .3, o: .88 }, nylonB: { c: 0x2f6fd0, m: 0, r: .3, o: .88 },
    shroud: { c: 0x1e2024, m: 0, r: .7, o: .26 }
  };
  function v3(a) { return new T.Vector3(a[0], a[1], a[2]); }
  function clamp(x, a, b) { return x < a ? a : x > b ? b : x; }
  function ease(p) { return p < .5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2; }
  /* a computed CSS color: rgb(), rgba() or color(srgb ...) */
  function rgba(s) {
    s = String(s || '');
    var m = /rgba?\(\s*([\d.]+)[,\s]+([\d.]+)[,\s]+([\d.]+)(?:[,\s\/]+([\d.]+%?))?/.exec(s), r, g, b, a;
    if (m) { r = m[1] / 255; g = m[2] / 255; b = m[3] / 255; a = m[4]; }
    else { m = /color\(\s*srgb\s+([\d.e-]+)\s+([\d.e-]+)\s+([\d.e-]+)(?:\s*\/\s*([\d.]+%?))?/.exec(s); if (!m) return null; r = +m[1]; g = +m[2]; b = +m[3]; a = m[4]; }
    a = a == null ? 1 : (/%$/.test(a) ? parseFloat(a) / 100 : parseFloat(a));
    return { c: new T.Color().setRGB(clamp(r, 0, 1), clamp(g, 0, 1), clamp(b, 0, 1), T.SRGBColorSpace), a: a, css: 'rgb(' + Math.round(r * 255) + ',' + Math.round(g * 255) + ',' + Math.round(b * 255) + ')', lum: .2126 * r + .7152 * g + .0722 * b };
  }

  /* ================= the viewer ================= */
  function create(host, data, opts) {
    opts = opts || {};
    var canvas = document.createElement('canvas');
    canvas.className = 'm3-canvas'; canvas.tabIndex = 0;
    canvas.setAttribute('role', 'img');
    canvas.setAttribute('aria-label', '3D model of the wiring');
    var labels = document.createElement('div'); labels.className = 'm3-labels'; labels.setAttribute('aria-hidden', 'true');
    var tip = document.createElement('div'); tip.className = 'm3-tip'; tip.hidden = true; tip.setAttribute('aria-hidden', 'true');
    host.appendChild(canvas); host.appendChild(labels); host.appendChild(tip);
    var renderer;
    try { renderer = new T.WebGLRenderer({ canvas: canvas, antialias: true, alpha: true, powerPreference: 'low-power' }); }
    catch (e) { canvas.remove(); labels.remove(); tip.remove(); return null; }
    renderer.setClearColor(0x000000, 0);
    renderer.outputColorSpace = T.SRGBColorSpace;
    var scene = new T.Scene(), cam = new T.PerspectiveCamera(32, 1, 4, 6000);
    var hemi = new T.HemisphereLight(0xffffff, 0x8a8a8a, 1.5), sun = new T.DirectionalLight(0xffffff, 1.7), fill = new T.DirectionalLight(0xffffff, .7);
    sun.position.set(-260, 520, 420); fill.position.set(340, 180, -380);
    scene.add(hemi); scene.add(sun); scene.add(fill);
    var ctl = new T.OrbitControls(cam, canvas);
    ctl.enableDamping = !RM; ctl.dampingFactor = .12; ctl.rotateSpeed = .8; ctl.zoomSpeed = .9; ctl.panSpeed = .9;
    ctl.minDistance = 40; ctl.maxDistance = 1500; ctl.enableZoom = false; ctl.screenSpacePanning = true; ctl.zoomToCursor = true;
    ctl.addEventListener('change', function () { dirty = true; kick(); });
    /* three.js r170 hands a pinch's middle to its zoom-to-the-pointer code in page coordinates, where that code
       wants the window's. On a page scrolled down to the map, a pinch then slid the model up or down instead of
       zooming. Put right here; if a later three.js names these differently, a pinch zooms about the middle instead. */
    (function () {
      var uz = ctl._updateZoomParameters, md = ctl._handleTouchMoveDolly, pinch = false;
      if (typeof uz !== 'function' || typeof md !== 'function') { canvas.addEventListener('pointerdown', function (e) { ctl.zoomToCursor = e.pointerType === 'mouse'; }, true); return; }
      ctl._handleTouchMoveDolly = function (ev) { pinch = true; try { md.call(ctl, ev); } finally { pinch = false; } };
      ctl._updateZoomParameters = function (x, y) { if (pinch) { x -= window.pageXOffset || 0; y -= window.pageYOffset || 0; } uz.call(ctl, x, y); };
    })();

    var theme = { ink: new T.Color(0x1b1d20), accent: new T.Color(0xc2412f), surface: new T.Color(0xffffff), muted: new T.Color(0x70757c), dark: false };
    var G = { shell: new T.Group(), parts: new T.Group(), wires: new T.Group(), fx: new T.Group(), pick: new T.Group() };
    scene.add(G.shell); scene.add(G.parts); scene.add(G.wires); scene.add(G.fx);
    var lib = null, libKey = null, sig = null, P = {}, WR = {}, JS = {}, L = [], areas = {}, wallMat = null, floorMat = null;
    var dirty = true, raf = 0, lastT = 0, labelsOn = true, state = null, camAnim = null, disposed = false, onscreen = true, closeWas = null, phoneWas = null;
    var W = 300, H = 200, DPR = 1, YEL = new T.Color(0xffc21a);

    /* ----- materials ----- */
    function mat(name) {
      var d = MAT[name], ghost = name === 'ghost' || name === 'ghost2';
      if (name === 'boiler') d = opts.brass ? MAT.brass : MAT.alu;
      if (ghost) { var gm = new T.MeshBasicMaterial({ color: theme.ink, transparent: true, opacity: .08, depthWrite: false }); gm.userData.ghost = name; return gm; }
      if (!d) d = MAT.steel;
      var m = new T.MeshStandardMaterial({ color: d.c, metalness: d.m || 0, roughness: d.r == null ? .6 : d.r });
      if (d.e) { m.emissive = new T.Color(d.e); m.emissiveIntensity = .9; }
      m.userData.base = d.o == null ? 1 : d.o;
      if (m.userData.base < 1) { m.transparent = true; m.opacity = m.userData.base; m.depthWrite = false; }
      if (d.ds) m.side = T.DoubleSide;
      return m;
    }
    function primMesh(p, material) {
      var g;
      if (p.t === 'box') g = new T.BoxGeometry(p.s[0], p.s[1], p.s[2]);
      else if (p.t === 'cyl') { g = new T.CylinderGeometry(p.r2 == null ? p.r : p.r2, p.r, p.h, p.seg || 24, 1, !!p.open); if (p.a === 'x') g.rotateZ(Math.PI / 2); else if (p.a === 'z') g.rotateX(Math.PI / 2); }
      /* a flat plate cut to a footprint (x, z pairs), lying on y = p.y, p.h thick */
      else if (p.t === 'slab') { var sh = new T.Shape(p.foot.map(function (q) { return new T.Vector2(q[0], -q[1]); })); g = new T.ExtrudeGeometry(sh, { depth: p.h, bevelEnabled: false }); g.rotateX(-Math.PI / 2); g.translate(0, p.y, 0); }
      else if (p.t === 'sph') g = new T.SphereGeometry(p.r, 16, 12);
      else if (p.t === 'tube') { var cv = new T.CatmullRomCurve3(p.pts.map(v3), false, 'centripetal'); g = new T.TubeGeometry(cv, 28, p.r, 8, false); }
      var m = new T.Mesh(g, material);
      if (p.p) m.position.set(p.p[0], p.p[1], p.p[2]);
      /* a shape tipped about its own centre, around the x axis (a spade that slopes down) */
      if (p.rx) m.rotation.x = p.rx;
      return m;
    }

    /* ----- the shell: the housing's walls and floor face inward only, so whichever are nearest the camera are
       never drawn and the inside is always in view ----- */
    function buildShell(S) {
      var foot = S.foot, h = S.h, cx = 0, cz = 0, i, n = foot.length;
      foot.forEach(function (p) { cx += p[0] / n; cz += p[1] / n; });
      wallMat = new T.MeshStandardMaterial({ color: 0xc9cdd3, metalness: .05, roughness: .8, side: T.FrontSide });
      floorMat = new T.MeshStandardMaterial({ color: 0xb9bec5, metalness: .05, roughness: .9, side: T.FrontSide });
      var pos = [], idx = [];
      for (i = 0; i < n; i++) {
        var a = foot[i], b = foot[(i + 1) % n], k = pos.length / 3;
        pos.push(a[0], 0, a[1], b[0], 0, b[1], b[0], h, b[1], a[0], h, a[1]);
        /* the triangle (a, b, b') faces along (-ez, 0, ex); wind each wall so that points at the middle of the housing */
        var ex = b[0] - a[0], ez = b[1] - a[1], mx = (a[0] + b[0]) / 2, mz = (a[1] + b[1]) / 2;
        if (-ez * (cx - mx) + ex * (cz - mz) > 0) idx.push(k, k + 1, k + 2, k, k + 2, k + 3); else idx.push(k, k + 2, k + 1, k, k + 3, k + 2);
      }
      var wg = new T.BufferGeometry(); wg.setAttribute('position', new T.Float32BufferAttribute(pos, 3)); wg.setIndex(idx); wg.computeVertexNormals();
      G.shell.add(new T.Mesh(wg, wallMat));
      /* the floor: a fan from the middle, wound to face up */
      var fp = [cx, 0, cz], fi = [];
      foot.forEach(function (p) { fp.push(p[0], 0, p[1]); });
      for (i = 0; i < n; i++) {
        var p1 = foot[i], p2 = foot[(i + 1) % n], up = (p1[1] - cz) * (p2[0] - cx) - (p1[0] - cx) * (p2[1] - cz);
        if (up > 0) fi.push(0, i + 1, (i + 1) % n + 1); else fi.push(0, (i + 1) % n + 1, i + 1);
      }
      var fg = new T.BufferGeometry(); fg.setAttribute('position', new T.Float32BufferAttribute(fp, 3)); fg.setIndex(fi); fg.computeVertexNormals();
      G.shell.add(new T.Mesh(fg, floorMat));
      /* the outline: the rim (the top cover is off), the corners and the floor's edge, so the case reads from any side */
      var lp = [];
      for (i = 0; i < n; i++) { var a2 = foot[i], b2 = foot[(i + 1) % n]; lp.push(a2[0], h, a2[1], b2[0], h, b2[1], a2[0], 0, a2[1], b2[0], 0, b2[1], a2[0], 0, a2[1], a2[0], h, a2[1]); }
      var lg = new T.BufferGeometry(); lg.setAttribute('position', new T.Float32BufferAttribute(lp, 3));
      var lines = new T.LineSegments(lg, new T.LineBasicMaterial({ color: theme.ink, transparent: true, opacity: .5 })); lines.userData.ink = true;
      G.shell.add(lines);
      (S.vents || []).forEach(function (p) { var mv = new T.Mesh(new T.BoxGeometry(8, 3, .6), new T.MeshBasicMaterial({ color: 0x3a3d42 })); mv.position.set(p[0], p[1], p[2]); G.shell.add(mv); });
      (S.ghost || []).forEach(function (p) { var gm = primMesh(p, mat(p.c)); gm.renderOrder = -1; G.shell.add(gm); });
    }

    /* ----- parts ----- */
    function buildPart(id, d) {
      var g = new T.Group(), mats = {}, box = new T.Box3(), meshes = [];
      d.prims.forEach(function (p) {
        var mm = mats[p.c] || (mats[p.c] = mat(p.c)), me = primMesh(p, mm);
        me.userData.part = id; if (p.j) me.userData.j = p.j; if (p.k) me.userData.k = p.k;
        g.add(me); meshes.push(me);
      });
      g.updateMatrixWorld(true); box.setFromObject(g);
      G.parts.add(g); g.visible = false;
      return { id: id, d: d, g: g, mats: Object.keys(mats).map(function (k) { return mats[k]; }), box: box, meshes: meshes, op: 0, opT: 0, mark: null, edge: null, sel: false };
    }
    function markBox(o, color, pad) {
      if (!o.edge) {
        var s = new T.Vector3(); o.box.getSize(s); var c = new T.Vector3(); o.box.getCenter(c);
        var bg = new T.BoxGeometry(s.x + 2 * pad, s.y + 2 * pad, s.z + 2 * pad);
        o.edge = new T.LineSegments(new T.EdgesGeometry(bg), new T.LineBasicMaterial({ color: color, transparent: true, depthTest: false }));
        o.edge.position.copy(c); o.edge.renderOrder = 5; G.fx.add(o.edge);
        o.fill = new T.Mesh(bg, new T.MeshBasicMaterial({ color: color, transparent: true, opacity: .12, depthWrite: false }));
        o.fill.position.copy(c); o.fill.renderOrder = 4; G.fx.add(o.fill);
      }
      o.edge.material.color.copy(color); o.fill.material.color.copy(color);
    }

    /* ----- wires ----- */
    var SYS_R = { L: 1.45, H: 1.45, N: 1.45, E: 1.35, LV: 1.0, LVG: 1.0, S: 1.2, LMP: 1.1, STK: 1.0, OPT: 1.0 };
    function buildWire(key, w, sys) {
      var pts = w.p.map(v3), curve = new T.CatmullRomCurve3(pts, false, 'centripetal'), len = curve.getLength();
      var segs = clamp(Math.ceil(len / 3.5), 14, 220), rad = SYS_R[sys] || 1.3, RS = 7;
      var m = new T.MeshStandardMaterial({ color: 0x888888, roughness: .55, metalness: 0 });
      var mesh = new T.Mesh(new T.TubeGeometry(curve, segs, rad, RS, false), m); mesh.userData.wire = key;
      /* evenly spaced points along it: for the moving dots, pulses, labels and picking */
      var N = segs * 2, sm = curve.getSpacedPoints(N);
      var line = new T.Line(new T.BufferGeometry().setFromPoints(sm), new T.LineBasicMaterial()); line.userData.wire = key;
      G.wires.add(mesh); G.pick.add(line); mesh.visible = false;
      var o = { key: key, w: w, sys: sys, curve: curve, len: len, segs: segs, RS: RS, rad: rad, mesh: mesh, mat: m, sm: sm, N: N, line: line, op: 0, opT: 0, halo: null, st: null, range: null };
      if (w.cn) o.cn = [0, 1].map(function (i) { return w.cn[i] ? connMesh(w.cn[i], w.p, i) : null; });
      return o;
    }
    /* what a wire end wears (the generator's cn): a 6.3 mm female flag over the spade (f), a bare female (b), a fork
       under a screw (k), a JST plug (j), the boiler's covered circular connector (c). Each sits on the terminal and
       turns to the way the wire leaves it; the wire's own opacity shows and hides it. */
    var CNS = { f: [7.8, 3.6, 11, -3.4], b: [6.8, 1.8, 8.5, -3.6], k: [7.4, 9, 1.1, -1.4], j: [6.5, 6.5, 8, 3.6], c: [6, 6, 9, -2.4] };
    function connMesh(c, p, end) {
      var d = CNS[c[0]]; if (!d) return null;
      var tip = v3(end ? p[p.length - 1] : p[0]), out = v3(end ? p[p.length - 2] : p[1]).sub(tip).normalize();
      var g = c[0] === 'c' ? new T.CylinderGeometry(d[0] / 2, d[0] / 2, d[2], 16).rotateX(Math.PI / 2) : new T.BoxGeometry(d[0], d[1], d[2]);
      var m = new T.Mesh(g, mat(c[1])); m.userData.cn = 1;
      m.quaternion.setFromUnitVectors(new T.Vector3(0, 0, 1), out);
      m.position.copy(tip).addScaledVector(out, d[3]);
      /* the barrel the wire goes into, just behind the body */
      if (c[0] !== 'j') {
        var br = new T.Mesh(new T.CylinderGeometry(c[0] === 'k' ? 1.6 : 2.4, c[0] === 'k' ? 1.6 : 2.4, 4, 12).rotateX(Math.PI / 2), m.material);
        br.position.set(0, c[0] === 'k' ? -d[1] / 2 - 1 : -d[1] / 4, c[0] === 'k' ? 1.6 : d[2] / 2 + 1.6); m.add(br);
      }
      m.visible = false; G.wires.add(m);
      return m;
    }
    function at(o, f, out) {
      var x = clamp(f, 0, 1) * o.N, i = Math.min(o.N - 1, Math.floor(x)), t = x - i;
      return (out || new T.Vector3()).copy(o.sm[i]).lerp(o.sm[i + 1], t);
    }
    /* a halo is a sheath round the wire of which only the far, inner side is drawn: a band of light either side of
       the wire that never veils the wire itself. On a dark page it adds light rather than covering. */
    function halo(o, color, opacity) {
      if (!o.halo) {
        o.halo = new T.Mesh(new T.TubeGeometry(o.curve, o.segs, o.rad * 3.6, 8, false), new T.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: .3, depthWrite: false, side: T.BackSide }));
        o.halo.renderOrder = 2; G.fx.add(o.halo);
      }
      o.halo.visible = opacity > .01;
      o.halo.material.blending = theme.dark ? T.AdditiveBlending : T.NormalBlending;
      o.halo.material.color.copy(color); o.halo.material.opacity = opacity;
    }
    /* a picked wire is drawn again, thicker and in its flat, unshaded color, over everything that is dimmed, so it
       reads at a glance on a small screen and on a dark page */
    var BOLD = 1.9;
    function bold(o, color) {
      if (!o.bold) {
        o.bold = new T.Mesh(new T.TubeGeometry(o.curve, o.segs, o.rad * BOLD, 8, false), new T.MeshBasicMaterial({ color: 0xffffff, transparent: true }));
        o.bold.renderOrder = 6; G.fx.add(o.bold);
      }
      o.bold.visible = true; o.bold.material.color.copy(color);
    }
    function setRange(mesh, o, a, b, rs) {
      var per = (rs || o.RS) * 6, s0 = Math.floor(clamp(a, 0, 1) * o.segs), s1 = Math.ceil(clamp(b, 0, 1) * o.segs);
      mesh.geometry.setDrawRange(s0 * per, Math.max(0, s1 - s0) * per);
    }

    /* ----- the moving dots on a wire that is picked or carrying current, and the glows (pulses, the change
       player's bright head) ----- */
    var BEADS = 1800, beadMat = new T.MeshBasicMaterial({ color: 0xffffff });
    var beads = new T.InstancedMesh(new T.SphereGeometry(1, 8, 6), beadMat, BEADS); beads.frustumCulled = false; beads.count = 0; G.fx.add(beads);
    var glowTex = (function () {
      var c = document.createElement('canvas'); c.width = c.height = 64; var x = c.getContext('2d'), g = x.createRadialGradient(32, 32, 0, 32, 32, 32);
      g.addColorStop(0, 'rgba(255,255,255,1)'); g.addColorStop(.25, 'rgba(255,255,255,.75)'); g.addColorStop(1, 'rgba(255,255,255,0)');
      x.fillStyle = g; x.fillRect(0, 0, 64, 64); var t = new T.CanvasTexture(c); t.colorSpace = T.SRGBColorSpace; return t;
    })();
    var glows = [];
    function glow(i) {
      while (glows.length <= i) {
        var s = new T.Sprite(new T.SpriteMaterial({ map: glowTex, transparent: true, depthTest: false, depthWrite: false }));
        s.renderOrder = 8; s.visible = false; G.fx.add(s); glows.push(s);
      }
      return glows[i];
    }
    var M4 = new T.Matrix4(), V = new T.Vector3(), Q = new T.Quaternion(), SC = new T.Vector3();

    /* ----- labels: plain HTML over the canvas, placed each frame, the important ones first; one that would cover
       another is left out ----- */
    function label(kind, text, pos, pri, extra) {
      var el = document.createElement('span'); el.className = 'm3l m3l-' + kind; el.textContent = text; el.style.display = 'none'; labels.appendChild(el);
      var o = { el: el, kind: kind, pos: pos, pri: pri, on: false, shown: false, w: 0, h: 0, text: text, rect: null };
      if (extra) for (var k in extra) o[k] = extra[k];
      L.push(o); return o;
    }
    function setText(o, t) { if (o.text !== t) { o.text = t; o.el.textContent = t; o.w = 0; } }
    function hide(o) { if (o.shown) { o.el.style.display = 'none'; o.shown = false; } o.rect = null; }
    /* the model's own buttons sit over its corners: a label that would land under one is left out */
    var avoid = [];
    function measureAvoid() {
      var hr = host.getBoundingClientRect(); avoid = [];
      Array.prototype.forEach.call(host.querySelectorAll('.m3b'), function (b) { var r = b.getBoundingClientRect(); if (r.width) avoid.push([r.left - hr.left - 3, r.top - hr.top - 3, r.right - hr.left + 3, r.bottom - hr.top + 3]); });
      dirty = true;
    }
    function layoutLabels() {
      var placed = avoid.slice(), endsAt = [], i, o, q = [];
      for (i = 0; i < L.length; i++) { o = L[i]; if (o.on && (labelsOn || o.kind === 'end' || o.kind === 'new')) q.push(o); else hide(o); }
      q.sort(function (a, b) { return a.pri - b.pri; });
      for (i = 0; i < q.length; i++) {
        o = q[i];
        if (o.e && V.copy(cam.position).sub(o.pos).normalize().dot(o.e) < -.12) { hide(o); continue; }
        V.copy(o.pos).project(cam);
        var ok = V.z > -1 && V.z < 1 && Math.abs(V.x) < 1.02 && Math.abs(V.y) < 1.02;
        if (ok) {
          if (!o.w) { o.el.style.display = ''; o.shown = true; o.w = o.el.offsetWidth || 30; o.h = o.el.offsetHeight || 14; }
          var x = (V.x * .5 + .5) * W, y = (-V.y * .5 + .5) * H + (o.dy || 0), hw = o.w / 2 + 2, hh = o.h / 2 + 1.5, j;
          x = clamp(x, hw, W - hw); y = clamp(y, hh, H - hh);
          /* the same end label twice, a little apart (three legs at one splice): one does */
          if (o.kind === 'end') for (j = 0; j < endsAt.length && ok; j++) if (endsAt[j][2] === o.text && Math.abs(endsAt[j][0] - x) < 60 && Math.abs(endsAt[j][1] - y) < 60) ok = false;
          /* with only some wires lit, a name that would cover another steps one line up or down before it is left
             out, and keeps a short line back to its own spot, so it can't be read as naming its neighbor; a wire's
             end label stays where its end is. With everything lit there are too many names for that: one gives way. */
          if (ok) {
            var tries = !pert || o.kind === 'end' || o.kind === 'new' ? 1 : 3, step = o.h + 4, t, y0 = y;
            for (t = 0; t < tries; t++) {
              y = clamp(y0 + [0, -step, step][t], hh, H - hh);
              for (j = 0; j < placed.length; j++) { var b = placed[j]; if (x - hw < b[2] && x + hw > b[0] && y - hh < b[3] && y + hh > b[1]) break; }
              if (j === placed.length) break;
            }
            ok = t < tries;
          }
          if (ok) {
            o.rect = [x - hw, y - hh, x + hw, y + hh]; placed.push(o.rect); if (o.kind === 'end') endsAt.push([x, y, o.text]);
            o.el.style.transform = 'translate(' + (x - o.w / 2).toFixed(1) + 'px,' + (y - o.h / 2).toFixed(1) + 'px)';
            var ld = Math.round(Math.abs(y - y0) - o.h / 2), lk = ld > 1 ? (y < y0 ? 'd' : 'u') + ld : '';
            if (lk !== (o.lead || '')) { o.lead = lk; if (lk) { o.el.setAttribute('data-lead', lk.charAt(0)); o.el.style.setProperty('--lead', ld + 'px'); } else o.el.removeAttribute('data-lead'); }
            if (!o.shown) { o.el.style.display = ''; o.shown = true; }
          }
        }
        if (!ok) hide(o);
      }
    }

    /* ----- a scene for one drawing: its family's parts, its own wires, its stock leads and its factory harness ----- */
    function clearScene() {
      [G.shell, G.parts, G.wires, G.pick].forEach(function (g) { for (var i = g.children.length - 1; i >= 0; i--) { var c = g.children[i]; g.remove(c); c.traverse(function (m) { if (m.geometry) m.geometry.dispose(); if (m.material && m.material.dispose) m.material.dispose(); }); } });
      for (var i = G.fx.children.length - 1; i >= 0; i--) { var c = G.fx.children[i]; if (c === beads || glows.indexOf(c) >= 0) continue; G.fx.remove(c); if (c.geometry) c.geometry.dispose(); if (c.material) c.material.dispose(); }
      L.forEach(function (o) { o.el.remove(); }); L = []; P = {}; WR = {}; JS = {};
    }
    function setScene(key, o2) {
      var vv = data.variants[key]; if (!vv) return false;
      var brass = !!(o2 && o2.brass), s2 = key + '|' + brass;
      if (s2 === sig) return true;
      var sameLib = vv.lib === libKey;
      opts.brass = brass;
      clearScene(); sig = s2; libKey = vv.lib; lib = data.lib[vv.lib]; areas = lib.areas || {};
      buildShell(lib.shell);
      Object.keys(lib.parts).forEach(function (id) {
        var d = lib.parts[id], o = P[id] = buildPart(id, d), c = new T.Vector3(); o.box.getCenter(c);
        var lp = d.lp ? v3(d.lp) : c.clone().setY(o.box.max.y + 8);
        if (d.s !== '') o.lab = label('part', d.s || d.n, lp, 4, { part: id });
        o.badge = label('new', 'NEW', lp, 1, { part: id, dy: -21 });
      });
      function addWires(set, ws) {
        Object.keys(ws || {}).forEach(function (id) {
          var w = ws[id], k2 = set + ':' + id, o = WR[k2] = buildWire(k2, w, set === 'S' ? 'STK' : w.sys);
          o.id = id; o.set = set;
          if (set !== 'S') {
            o.tag = label('tag', id, at(o, .5), 5, { wire: k2 });
            var d = Math.min(.3, 22 / o.len);
            o.e0 = label('end', (w.lab || [id, id])[0], at(o, d), 0, { wire: k2 });
            o.e1 = label('end', (w.lab || [id, id])[1], at(o, 1 - d), 0, { wire: k2 });
          }
        });
      }
      addWires('T', vv.wires); addWires('S', vv.stk);
      if (vv.fac && data.fac[vv.fac]) addWires('F', data.fac[vv.fac].wires);
      /* terminal names: shown close up, or for the part that is picked */
      Object.keys(lib.terms).forEach(function (nm) {
        var t = lib.terms[nm]; if (!t.l || /~$/.test(nm) || /^f:/.test(t.part)) return;
        label('pin', t.part === 'pcb' ? t.l.replace(/^J\d+\s+/, '') : t.l, v3(t.p), 7, { part: t.part, term: nm, dy: -9, e: t.e ? v3(t.e) : null });
      });
      /* socket names sit on the board's face, and show from the side that face is on */
      Object.keys(lib.jsock || {}).forEach(function (J) { JS[J] = { p: v3(lib.jsock[J]), lab: label('j', J, v3(lib.jsock[J]), 3, { j: J, e: lib.jdir ? v3(lib.jdir) : null }) }; });
      applyTheme(); closeWas = null;
      if (!sameLib || !cam.userData.set) view('whole', true);
      if (opts.onScene) opts.onScene(lib);
      if (state) apply(state);
      dirty = true; kick(); return true;
    }

    /* ----- camera ----- */
    function frameTo(c, r, dir, instant) {
      var half = cam.fov * Math.PI / 360, d = r / Math.sin(half);
      if (W < H) d = r / Math.sin(Math.atan(Math.tan(half) * W / H));
      d = clamp(d, ctl.minDistance, ctl.maxDistance);
      var to = c.clone().add(dir.clone().normalize().multiplyScalar(d));
      cam.userData.set = true;
      if (instant || RM) { camAnim = null; ctl.target.copy(c); cam.position.copy(to); ctl.update(); dirty = true; kick(); return; }
      camAnim = { t0: performance.now(), d: 520, p0: cam.position.clone(), p1: to, c0: ctl.target.clone(), c1: c.clone() };
      kick();
    }
    /* a named spot (lib.areas: the whole machine, the switches...), or the whole machine from one side. The side
       buttons go straight to side(), so an area that shares a side's name (the Gaggia's "front", its switches)
       doesn't take that side's button over. lib.top: where the view from above centres, when the model gives one */
    var DIRS = { front: [0, .3, 1], back: [0, .3, -1], left: [-1, .3, .04], right: [1, .3, .04], top: [0, 1, .03] };
    function side(name, instant) {
      var w = areas.whole || { c: [0, 60, 0], r: 180, dir: [-.55, .62, .78] }, tp = (lib && lib.top) || { c: [0, 75, 0], r: 165 };
      if (DIRS[name]) frameTo(v3(name === 'top' ? tp.c : w.c), name === 'top' ? tp.r : w.r, v3(DIRS[name]), instant);
    }
    function view(name, instant) {
      var a = areas[name];
      if (a) { frameTo(v3(a.c), a.r, v3(a.dir), instant); return; }
      side(name, instant);
    }
    function zoom(k) { var d = cam.position.clone().sub(ctl.target), n = clamp(d.length() * k, ctl.minDistance, ctl.maxDistance); cam.position.copy(ctl.target).add(d.setLength(n)); ctl.update(); dirty = true; kick(); }
    /* frame what is picked: the wires, or the part with a little of what is round it */
    function fit(instant) {
      var ws = Object.keys(WR).filter(function (k) { var o = WR[k]; return o.st && o.st.sel && o.opT > .2; }), ps = Object.keys(P).filter(function (k) { return P[k].sel && P[k].opT > .2; });
      if (!ws.length && !ps.length) { view('whole', instant); return false; }
      return frameKeys(ws, ps, instant);
    }
    function frameKeys(ws, ps, instant) {
      var b = new T.Box3(), any = false, part = false;
      (ws || []).forEach(function (k) { var o = WR[k]; if (o) { o.sm.forEach(function (p) { b.expandByPoint(p); }); any = true; } });
      (ps || []).forEach(function (k) { var o = P[k]; if (o) { b.union(o.box); any = true; part = true; } });
      if (!any) return false;
      var s = new T.Sphere(); b.getBoundingSphere(s);
      var dir = cam.position.clone().sub(ctl.target); if (dir.lengthSq() < 1) dir.set(-.5, .6, .8);
      dir.normalize(); if (dir.y < .25) { dir.y = .25; dir.normalize(); }
      frameTo(s.center, part ? Math.max(70, s.radius * 2.1) : Math.max(64, s.radius * 1.22), dir, instant);
      return true;
    }

    /* ----- theme ----- */
    function applyTheme() {
      G.shell.traverse(function (m) {
        if (!m.material) return;
        if (m.userData.ink) m.material.color.copy(theme.ink);
        if (m.material.userData && m.material.userData.ghost) { m.material.color.copy(theme.ink); m.material.opacity = m.material.userData.ghost === 'ghost' ? (theme.dark ? .1 : .055) : (theme.dark ? .18 : .1); }
      });
      if (wallMat) { wallMat.color.set(theme.dark ? 0x5b6068 : 0xc9cdd3); floorMat.color.set(theme.dark ? 0x4c5159 : 0xb7bcc3); }
      glows.forEach(function (s) { s.material.blending = theme.dark ? T.AdditiveBlending : T.NormalBlending; });
      hemi.intensity = theme.dark ? 1.25 : 1.5;
    }
    function setTheme(t) {
      ['ink', 'accent', 'surface', 'muted'].forEach(function (k) { if (t[k] && t[k].isColor) theme[k] = t[k]; });
      theme.dark = !!t.dark; applyTheme();
      for (var k in P) P[k].mark = undefined;
      dirty = true; kick();
    }

    /* ----- the state the mirror read ----- */
    function apply(st) {
      if (film) return;
      state = st; if (!lib) return;
      var inst = !!st.instant, seen = {}, k, termLab = {}, nlit = 0;
      /* with only some wires lit (a pick, a layer, what stays, a flow state), the names that show are theirs: the
         parts and sockets those wires land on, and those terminals */
      pert = st.dim ? { parts: {}, terms: {}, js: {} } : null;
      for (k in st.wires) {
        var s = st.wires[k], o = WR[k]; if (!o) continue; seen[k] = 1;
        var lit = s.lit && s.op > .3, up = s.sel && lit && !!s.col;
        o.st = s; o.opT = s.op;
        if (inst) o.op = s.op;
        if (s.col) { o.mat.color.copy(s.col); o.mat.emissive.copy(s.col); o.mat.emissiveIntensity = st.dim && lit ? .7 : theme.dark ? .34 : .2; }
        if (s.range) { o.range = s.range; setRange(o.mesh, o, s.range[0], s.range[1]); } else if (o.range) { o.range = null; o.mesh.geometry.setDrawRange(0, Infinity); }
        /* a picked wire's halo is the accent color, bright on either theme; the others are the drawing's own */
        var hc = up ? theme.accent : s.halo, ho = up ? (theme.dark ? .6 : .36) : (s.haloOp == null ? .3 : s.haloOp);
        if (hc && s.op > .01) { halo(o, hc, ho); if (s.range) setRange(o.halo, o, s.range[0], s.range[1], 8); else o.halo.geometry.setDrawRange(0, Infinity); }
        else if (o.halo) o.halo.visible = false;
        if (up) { bold(o, s.col); if (s.range) setRange(o.bold, o, s.range[0], s.range[1], 8); else o.bold.geometry.setDrawRange(0, Infinity); }
        else if (o.bold) o.bold.visible = false;
        if (o.tag) { o.tag.pri = s.sel ? 1 : s.lit ? 3 : 5; o.tag.el.classList.toggle('sel', !!s.sel); o.tag.el.style.borderColor = s.css || ''; }
        if (o.e0) endLabels(o, s, termLab);
        if (pert && lit) { nlit++; mine(o.w.a); mine(o.w.b); }
      }
      few = nlit <= 8;
      /* a zip tie (a part marked tie) shows with the wires it holds */
      var tieOp = {};
      for (k in WR) { var xt = WR[k]; if (seen[k] && xt.w.ties) xt.w.ties.forEach(function (t) { tieOp[t] = Math.max(tieOp[t] || 0, xt.opT); }); }
      for (k in WR) if (!seen[k]) { var x = WR[k]; x.opT = 0; x.st = null; if (inst) x.op = 0; if (x.halo) x.halo.visible = false; if (x.bold) x.bold.visible = false; if (x.tag) x.tag.on = false; if (x.e0) { x.e0.on = false; x.e1.on = false; } }
      for (k in P) {
        var po = P[k], ps = st.parts[k], ctx = !ps && po.d.ctx;
        po.opT = ps ? ps.op : ctx ? (po.d.cop || .22) : po.d.tie ? (tieOp[k] || 0) : 0; if (inst) po.op = po.opT;
        po.sel = !!(ps && ps.sel); po.markT = ps ? ps.mark : null; po.live = !!ps;
        var own = !pert || !!pert.parts[k] || po.sel || !!(ps && ps.mark);
        /* a part the pick has nothing to do with is fainter here than on the drawing, where it is only an outline */
        po.kf = !own && ps && ps.op < .6 ? .55 : 1;
        if (po.lab) { po.lab.on = !!ps && ps.op > .25 && own; po.lab.pri = po.sel || (ps && ps.mark) ? 2 : 4; po.lab.el.classList.toggle('dim', !!ps && ps.op < .6); po.lab.el.classList.toggle('sel', po.sel); }
        po.badge.on = !!(ps && ps.badge);
      }
      for (k in JS) { var jo = JS[k], on = st.jsel === k; jo.lab.on = !!(st.jset && st.jset.indexOf(k) >= 0) && !!P.pcb && P.pcb.opT > .5 && (!pert || on || !!pert.js[k]); jo.lab.el.classList.toggle('sel', on); jo.lab.pri = on ? 0 : 3; }
      pins();
      dirty = true; kick();
    }
    var pert = null, few = false, film = null;
    function mine(tn) { var t = lib.terms[tn]; if (!t) return; pert.terms[tn] = 1; pert.parts[t.part] = 1; if (t.o) pert.parts[t.o] = 1; if (t.part === 'pcb') pert.js[tn.split(':')[0]] = 1; }
    /* a lit wire's two end labels. Two plugs on one terminal (a piggyback) share a label: "N1f + X1c" */
    function endLabels(o, s, termLab) {
      [[o.e0, o.w.a, 0], [o.e1, o.w.b, 1]].forEach(function (x) {
        var lab = x[0], tn = x[1], txt = (o.w.lab || [o.id, o.id])[x[2]];
        lab.on = false; if (!s.ends || s.op < .35) return;
        var own = termLab[tn];
        if (!own) { termLab[tn] = { lab: lab, t: [txt] }; lab.on = true; setText(lab, txt); }
        else if (own.t.indexOf(txt) < 0 && /^[A-Z0-9][A-Za-z0-9-]{0,7}$/.test(txt)) { own.t.push(txt); setText(own.lab, own.t.join(' + ')); }
      });
    }
    /* what shows at this zoom: wire tags once you are in closer than the whole machine (or always, when only some
       wires are lit), terminal names closer still (or for the part that is picked). With only some wires lit, the
       terminal names are the ones those wires land on, at any zoom when the wires are few. On a phone-sized view
       there's no room for all that: part names only, until something is picked; then that pick's tags and names. */
    function zlevel() { var d = cam.position.distanceTo(ctl.target) * 152 / ((areas.whole && areas.whole.r) || 152); return d < 410 ? 2 : d < 520 ? 1 : 0; }
    function pins() {
      var z = zlevel(), k, ph = W < 560; closeWas = z; phoneWas = ph;
      if (film) return;
      for (var i = 0; i < L.length; i++) {
        var o = L[i]; if (o.kind !== 'pin') continue; var po = P[o.part];
        o.on = labelsOn && !!po && !!po.live && po.opT > .5 && (po.sel || (pert ? !!pert.terms[o.term] && (few || z === 2) : z === 2 && !ph));
      }
      for (k in WR) { var w = WR[k], s = w.st; if (w.tag) w.tag.on = labelsOn && !!s && s.tag > .35 && s.op > .35 && ((z > 0 && !ph) || !!(state && state.dim)); }
    }

    /* ----- per frame ----- */
    function needs() {
      if (dirty || camAnim) return true;
      var k; for (k in WR) if (Math.abs(WR[k].op - WR[k].opT) > .004) return true;
      for (k in P) if (Math.abs(P[k].op - P[k].opT) > .004) return true;
      return !!(state && state.anim);
    }
    function kick() { if (!raf && !disposed && onscreen) raf = requestAnimationFrame(tick); }
    function tick(now) {
      raf = 0; if (disposed) return;
      var dt = lastT ? Math.min(.1, (now - lastT) / 1000) : .016; lastT = now;
      if (camAnim) {
        var p = clamp((now - camAnim.t0) / camAnim.d, 0, 1), e = ease(p);
        cam.position.lerpVectors(camAnim.p0, camAnim.p1, e); ctl.target.lerpVectors(camAnim.c0, camAnim.c1, e);
        if (p >= 1) camAnim = null;
      }
      ctl.update();
      if (zlevel() !== closeWas || (W < 560) !== phoneWas) pins();
      var kf = RM ? 1 : Math.min(1, dt * 11), k, o;
      for (k in WR) {
        o = WR[k]; if (o.op !== o.opT) { o.op += (o.opT - o.op) * kf; if (Math.abs(o.op - o.opT) < .01) o.op = o.opT; }
        var vis = o.op > .012; o.mesh.visible = vis;
        if (vis) { var tr = o.op < .985; if (o.mat.transparent !== tr) { o.mat.transparent = tr; o.mat.depthWrite = !tr; o.mat.needsUpdate = true; } o.mat.opacity = o.op; }
        if (o.cn) for (var ci = 0; ci < 2; ci++) { var cm = o.cn[ci]; if (!cm) continue; var cv = vis && !film && (!o.range || (ci ? o.range[1] > .985 : o.range[0] < .015)); cm.visible = cv; if (cv) { var cb = cm.material.userData.base * o.op, ct = cb < .985; if (cm.material.transparent !== ct) { cm.material.transparent = ct; cm.material.depthWrite = !ct; cm.material.needsUpdate = true; } cm.material.opacity = cb; } }
        if (o.halo && o.halo.visible && !vis) o.halo.visible = false;
        if (o.bold && o.bold.visible) { if (!vis) o.bold.visible = false; else o.bold.material.opacity = Math.min(1, o.op * 1.4); }
      }
      for (k in P) {
        o = P[k]; if (o.op !== o.opT) { o.op += (o.opT - o.op) * kf; if (Math.abs(o.op - o.opT) < .01) o.op = o.opT; }
        var pv = o.op > .012; o.g.visible = pv;
        if (pv) for (var mi = 0; mi < o.mats.length; mi++) { var m = o.mats[mi], ob = o.op * m.userData.base * (o.kf || 1), tr2 = ob < .985; if (m.transparent !== tr2) { m.transparent = tr2; m.depthWrite = !tr2; m.needsUpdate = true; } m.opacity = ob; }
        var mk = pv && o.live ? (o.sel ? 'sel' : o.markT === 'stay' ? null : o.markT) : null;
        if (mk !== o.mark) {
          o.mark = mk;
          if (mk) { markBox(o, theme.accent, 2.5); o.edge.visible = o.fill.visible = true; o.fill.material.opacity = mk === 'sel' ? .2 : mk === 'on' ? .08 : .13; o.edge.material.opacity = mk === 'on' ? .75 : 1; }
          else if (o.edge) o.edge.visible = o.fill.visible = false;
        }
      }
      /* dots and glows */
      var nb = 0, ng = 0, tt = now / 1000;
      if (state) {
        for (k in state.wires) {
          var s = state.wires[k]; o = WR[k]; if (!o || !s.flow || o.op < .3) continue;
          var gap = 15, big = s.flow === 2, sp = RM ? 0 : (big ? 21 : s.flow === 3 ? 13.5 : 9.5) * (s.rev ? -1 : 1), r = o.rad * (big ? 1.6 : 1.2) * (o.bold && o.bold.visible ? BOLD : 1);
          var off = ((tt * sp) % gap + gap) % gap, a0 = s.range ? s.range[0] * o.len : 0, a1 = s.range ? s.range[1] * o.len : o.len;
          for (var dd = off; dd < o.len && nb < BEADS; dd += gap) { if (dd < a0 || dd > a1) continue; at(o, dd / o.len, V); SC.set(r, r, r); M4.compose(V, Q, SC); beads.setMatrixAt(nb++, M4); }
        }
        var list = (state.live ? state.live() : []).concat(state.glows || []);
        for (var i = 0; i < list.length; i++) {
          var gl = list[i]; o = WR[gl.key]; if (!o || o.op < .2) continue;
          var sp2 = glow(ng++); at(o, gl.f, sp2.position); var sz = (gl.big ? 21 : 15) * (gl.s || 1); sp2.scale.set(sz, sz, 1);
          sp2.material.color.copy(gl.col || YEL); sp2.material.opacity = gl.op == null ? 1 : gl.op; sp2.visible = true;
          if (nb < BEADS) { SC.set(o.rad * 1.6, o.rad * 1.6, o.rad * 1.6); M4.compose(sp2.position, Q, SC); beads.setMatrixAt(nb++, M4); }
        }
      }
      for (var g2 = ng; g2 < glows.length; g2++) glows[g2].visible = false;
      beads.count = nb; beads.instanceMatrix.needsUpdate = true;
      renderer.render(scene, cam);
      layoutLabels();
      dirty = false;
      if (needs()) kick();
    }

    /* ----- size; and nothing is drawn while the model is off the screen ----- */
    function resize() {
      var r = host.getBoundingClientRect(), w = Math.round(r.width), h = Math.round(r.height);
      if (w < 40 || h < 40) return;
      var dpr = Math.min(window.devicePixelRatio || 1, 2);
      if (w === W && h === H && dpr === DPR) return;
      W = w; H = h; DPR = dpr; renderer.setPixelRatio(DPR); renderer.setSize(W, H, false); cam.aspect = W / H; cam.updateProjectionMatrix(); measureAvoid(); dirty = true; kick();
    }
    var ro = window.ResizeObserver ? new ResizeObserver(resize) : null; if (ro) ro.observe(host); else window.addEventListener('resize', resize);
    var io = window.IntersectionObserver ? new IntersectionObserver(function (es) { onscreen = es[es.length - 1].isIntersecting; if (onscreen) { dirty = true; lastT = 0; kick(); } }) : null; if (io) io.observe(host);

    /* ----- picking: a tap (not a drag) on a label, a wire, a part or a PCB socket ----- */
    var ray = new T.Raycaster(), down = null;
    function hit(ev) {
      var r = canvas.getBoundingClientRect(), mx = ev.clientX - r.left, my = ev.clientY - r.top, i;
      for (i = 0; i < L.length; i++) {
        var lo = L[i], q = lo.rect; if (!q || !lo.shown || mx < q[0] || mx > q[2] || my < q[1] || my > q[3]) continue;
        if (lo.kind === 'j') return { kind: 'j', id: lo.j };
        if (lo.kind === 'tag' || lo.kind === 'end') { var wo = WR[lo.wire]; return { kind: 'run', set: wo.set, id: wo.id, key: wo.key }; }
        if (lo.kind === 'part' || lo.kind === 'new') return { kind: 'part', id: P[lo.part].d.of || lo.part, key: lo.part };
      }
      ray.setFromCamera(new T.Vector2((mx / r.width) * 2 - 1, -(my / r.height) * 2 + 1), cam);
      ray.params.Line.threshold = clamp(cam.position.distanceTo(ctl.target) / 105, 2.2, 7);
      var lit = [], dim = [], pm = [];
      G.pick.children.forEach(function (l) { var o = WR[l.userData.wire]; if (o.opT > .3) lit.push(l); else if (o.opT > .04) dim.push(l); });
      Object.keys(P).forEach(function (k) { if (P[k].live && P[k].opT > .1) pm = pm.concat(P[k].meshes); });
      var w0 = ray.intersectObjects(lit, false)[0], p0 = ray.intersectObjects(pm, false)[0];
      if (!w0 && !p0) w0 = ray.intersectObjects(dim, false)[0];
      if (w0 && (!p0 || w0.distance < p0.distance + 9)) { var o2 = WR[w0.object.userData.wire]; return { kind: 'run', set: o2.set, id: o2.id, key: o2.key }; }
      if (p0) { var u = p0.object.userData; if (u.j && state && state.jset && state.jset.indexOf(u.j) >= 0) return { kind: 'j', id: u.j }; return { kind: 'part', id: P[u.part].d.of || u.part, key: u.part }; }
      return null;
    }
    canvas.addEventListener('pointerdown', function (e) { down = { x: e.clientX, y: e.clientY, t: performance.now() }; ctl.enableZoom = true; tip.hidden = true; tip.classList.remove('m3-tipc'); clearTimeout(wheelTip); });
    canvas.addEventListener('pointerup', function (e) {
      if (!down) return; var d = Math.hypot(e.clientX - down.x, e.clientY - down.y), dt = performance.now() - down.t; down = null;
      if (d > 6 || dt > 700 || e.button > 0) return;
      if (opts.onPick) opts.onPick(hit(e) || { kind: 'none' });
    });
    canvas.addEventListener('pointercancel', function () { down = null; });
    /* the wheel zooms only once the model has been clicked, so scrolling the page past it still works */
    canvas.addEventListener('pointerleave', function (e) { if (e.pointerType === 'mouse') ctl.enableZoom = false; if (!tip.classList.contains('m3-tipc')) tip.hidden = true; canvas.style.cursor = ''; });
    canvas.addEventListener('blur', function () { ctl.enableZoom = false; });
    var wheelTip = 0;
    canvas.addEventListener('wheel', function () {
      if (ctl.enableZoom) return;
      tip.textContent = 'Click the model, then scroll to zoom'; tip.classList.add('m3-tipc'); tip.style.transform = ''; tip.hidden = false;
      clearTimeout(wheelTip); wheelTip = setTimeout(function () { tip.hidden = true; tip.classList.remove('m3-tipc'); }, 1800);
    }, { passive: true });
    var hv = 0;
    canvas.addEventListener('pointermove', function (e) {
      if (e.pointerType !== 'mouse' || e.buttons || !lib) return; var now = performance.now(); if (now - hv < 70) return; hv = now;
      var h = hit(e), txt = '';
      if (h && h.kind === 'run') txt = h.set === 'S' ? 'Stock lead' : h.id; else if (h && h.kind === 'part') txt = (lib.parts[h.key] || {}).n || ''; else if (h && h.kind === 'j') txt = h.id;
      canvas.style.cursor = h && !(state && state.nopick) ? 'pointer' : '';
      if (tip.classList.contains('m3-tipc')) return;
      if (!txt) { tip.hidden = true; return; }
      var r = host.getBoundingClientRect(); tip.textContent = txt; tip.hidden = false;
      tip.style.transform = 'translate(' + Math.max(4, Math.min(r.width - 170, e.clientX - r.left + 14)) + 'px,' + (e.clientY - r.top + 18) + 'px)';
    });
    canvas.addEventListener('keydown', function (e) {
      var k = e.key, st = .09;
      if (k === 'ArrowLeft' || k === 'ArrowRight' || k === 'ArrowUp' || k === 'ArrowDown') {
        var d = cam.position.clone().sub(ctl.target), r = d.length(), th = Math.atan2(d.x, d.z), ph = Math.acos(clamp(d.y / r, -1, 1));
        if (k === 'ArrowLeft') th -= st; if (k === 'ArrowRight') th += st; if (k === 'ArrowUp') ph = Math.max(.05, ph - st); if (k === 'ArrowDown') ph = Math.min(Math.PI - .05, ph + st);
        cam.position.set(ctl.target.x + r * Math.sin(ph) * Math.sin(th), ctl.target.y + r * Math.cos(ph), ctl.target.z + r * Math.sin(ph) * Math.cos(th));
        ctl.update(); dirty = true; kick(); e.preventDefault();
      } else if (k === '+' || k === '=') { zoom(.85); e.preventDefault(); } else if (k === '-' || k === '_') { zoom(1.18); e.preventDefault(); }
    });

    resize();
    return {
      setScene: setScene, apply: apply, setTheme: setTheme, view: view, side: side, zoom: zoom, fit: fit, frameKeys: frameKeys, resize: resize, canvas: canvas,
      labels: function (on) { labelsOn = !!on; if (state) apply(state); dirty = true; kick(); },
      wake: function () { dirty = true; lastT = 0; resize(); measureAvoid(); kick(); },
      measure: function () { measureAvoid(); kick(); },
      dispose: function () { disposed = true; if (raf) cancelAnimationFrame(raf); if (ro) ro.disconnect(); if (io) io.disconnect(); ctl.dispose(); clearScene(); renderer.dispose(); canvas.remove(); labels.remove(); tip.remove(); },
      _dbg: function () { return { cam: cam, ctl: ctl, WR: WR, P: P, L: L, scene: scene, lib: lib, state: state, tick: tick }; },
      /* for a film that takes the model over (the Gaggia's 3D Show the change, wiring-3d-film.js): st is the state the
         frames draw from (its glows), and the film sets every part's and wire's look itself. _film(null) hands the model
         back; the next apply() redraws what the map shows. */
      _film: function (st) {
        film = st || null; camAnim = null;
        if (film) { state = film; pert = null; }
        dirty = true; kick();
        return film ? {
          T: T, P: P, WR: WR, L: L, lib: lib, cam: cam, ctl: ctl, G: G, theme: theme, RM: RM, host: host,
          mat: mat, primMesh: primMesh, label: label, setText: setText, at: at, setRange: setRange, halo: halo,
          unlabel: function (o) { var i = L.indexOf(o); if (i >= 0) L.splice(i, 1); o.el.remove(); },
          pose: function (c, r, dir) { var half = cam.fov * Math.PI / 360, d = r / Math.sin(half); if (W < H) d = r / Math.sin(Math.atan(Math.tan(half) * W / H)); d = clamp(d, ctl.minDistance, ctl.maxDistance); return c.clone().add(dir.clone().normalize().multiplyScalar(d)); },
          setCam: function (p, c) { camAnim = null; cam.position.copy(p); ctl.target.copy(c); ctl.update(); dirty = true; kick(); },
          /* the housing's walls drawn from both sides: the machine closed up, before its cover comes off */
          walls: function (two) { var sd = two ? T.DoubleSide : T.FrontSide; if (wallMat && wallMat.side !== sd) { wallMat.side = sd; wallMat.needsUpdate = true; dirty = true; kick(); } },
          draw: function () { dirty = true; kick(); }
        } : null;
      }
    };
  }

  /* ================= the mirror: read the 2D map's state =================
     root: the SVG on show (a drawing, the factory drawing, or the change player's stage). Returns what
     create().apply() takes. cfg.followers: shapes that follow one piece of a part's drawing. */
  function mirror(root, cfg) {
    cfg = cfg || {};
    var st = { wires: {}, parts: {}, jset: [], jsel: null, glows: [], anim: false, instant: false, live: null, nopick: false, dim: false };
    if (!root) return st;
    var memo = new Map();
    /* how visible an element is: its own opacity times every group's above it, 0 when one of them is not displayed */
    function gop(el) {
      var c = memo.get(el); if (c !== undefined) return c;
      var cs = getComputedStyle(el), v;
      if (cs.display === 'none') v = 0;
      else { v = parseFloat(cs.opacity); if (isNaN(v)) v = 1; if (el !== root && el.parentNode && el.parentNode.nodeType === 1) v *= gop(el.parentNode); }
      memo.set(el, v); return v;
    }
    var cl0 = root.classList, stage = cl0.contains('stage'), fac = cl0.contains('fac'), elec = cl0.contains('elec'), nhw = cl0.contains('nhw'), stw = cl0.contains('stw'), flowing = cl0.contains('flowing');
    var ends = !!root.querySelector('.elab > *');
    st.instant = stage; st.nopick = elec; st.dim = cl0.contains('dim') || stw;
    var pulseEls = [];
    Array.prototype.forEach.call(root.querySelectorAll('.run,.frun'), function (g) {
      var id = g.getAttribute('data-run'), cl = g.classList;
      var set = stage ? (g.parentNode.classList.contains('st-fw') ? 'F' : 'T') : (fac || cl.contains('frun') || cl.contains('fw') ? 'F' : 'T');
      var w = g.querySelector('.wire'); if (!w) return;
      var s = { op: gop(w), sel: cl.contains('sel'), lit: !cl.contains('off'), tag: 0, ends: false };
      if (s.op > .01) {
        var cs = getComputedStyle(w), col = rgba(cs.stroke); if (col) { s.col = col.c; s.css = col.css; }
        var h = g.querySelector('.halo'), hs = h ? getComputedStyle(h) : null, hc = hs ? rgba(hs.stroke) : null;
        if (hc && hc.a > .02) { var ho = hc.a * parseFloat(hs.strokeOpacity || 1) * parseFloat(hs.opacity || 1); if (ho > .02) { s.halo = hc.c; s.haloOp = clamp(ho * .8, .1, .55); } }
        if (elec) { if (cl.contains('ecur')) { s.flow = cl.contains('ebig') ? 2 : 1; s.rev = cl.contains('erev'); } }
        else if ((s.sel || flowing) && !RM) s.flow = 3;
        /* the change player draws and undraws a wire with a dash as long as the wire */
        var da = w.style.strokeDasharray, dof = parseFloat(w.style.strokeDashoffset);
        if (da && !isNaN(dof)) {
          var Lw = parseFloat(da); if (Lw > 0) {
            var a = dof < 0 ? clamp(-dof / Lw, 0, 1) : 0, b = dof > 0 ? clamp(1 - dof / Lw, 0, 1) : 1;
            s.range = [a, b];
            if (b - a > .001 && (a > .001 || b < .999)) st.glows.push({ key: set + ':' + id, f: a > .001 ? a : b, col: s.col, s: 1.3 });
          }
        }
        if (ends && s.lit) s.ends = true;
      }
      st.wires[set + ':' + id] = s;
      Array.prototype.forEach.call(g.querySelectorAll('.epulse'), function (p) { pulseEls.push([p, set + ':' + id, cl.contains('ebig')]); });
    });
    Array.prototype.forEach.call(root.querySelectorAll('.tag'), function (g) {
      var id = g.getAttribute('data-run'), s = stage ? st.wires['T:' + id] : (st.wires['T:' + id] || st.wires['F:' + id]); if (s) s.tag = gop(g);
    });
    Array.prototype.forEach.call(root.querySelectorAll('.stk'), function (p) {
      var op = gop(p), col = op > .01 ? rgba(getComputedStyle(p).stroke) : null;
      st.wires['S:' + p.getAttribute('data-part')] = { op: op, col: col ? col.c : null, lit: p.classList.contains('on') };
    });
    /* a part: the Gaggia's .part group, or the Silvia's .ap drawing (whose tap area, in .phits, is the one marked
       picked); either carries the New hardware, What stays and Electricity flow marks */
    Array.prototype.forEach.call(root.querySelectorAll('.part,.fpart,.ap[data-ap]'), function (g) {
      var id = g.getAttribute('data-part') || g.getAttribute('data-ap'), cl = g.classList, op = gop(g), o = st.parts[id] || (st.parts[id] = { op: 0, els: [] });
      o.els.push(g);
      if (op > o.op) o.op = op;
      if (cl.contains('sel')) o.sel = true;
      if (nhw && cl.contains('nh')) { o.mark = 'new'; o.badge = true; }
      else if (stw && cl.contains('sp')) o.mark = o.mark || 'stay';
      else if (elec && cl.contains('eon')) o.mark = 'on';
    });
    Array.prototype.forEach.call(root.querySelectorAll('.phits > .phit[data-part].sel'), function (r) { var o = st.parts[r.getAttribute('data-part')]; if (o) o.sel = true; });
    (cfg.followers || []).forEach(function (f) {
      var best = 0; (st.parts[f.of] ? st.parts[f.of].els : []).forEach(function (g) { var q = g.querySelector(f.q); if (q) best = Math.max(best, gop(q)); });
      if (best > 0) st.parts[f.id] = { op: best, els: [] };
    });
    if (!stage && !elec) Array.prototype.forEach.call(root.querySelectorAll('.jhit'), function (r) {
      if (gop(r) === 0) return; var J = r.getAttribute('data-j'); st.jset.push(J); if (r.classList.contains('on')) st.jsel = J;
    });
    /* the electricity flow's pulses: each is an animation on its own wire; where it is now comes straight from it */
    if (pulseEls.length) {
      st.live = function () {
        var out = [];
        pulseEls.forEach(function (x) {
          var an = x[0].getAnimations ? x[0].getAnimations()[0] : null; if (!an || !an.effect) return;
          var t = an.effect.getComputedTiming().progress, kf = an.effect.getKeyframes(); if (t == null || kf.length < 4) return;
          var a = kf[1].computedOffset, b = kf[2].computedOffset; if (t < a || t > b || b <= a) return;
          var f = (t - a) / (b - a), fwd = parseFloat(kf[0].strokeDashoffset) > 0;
          out.push({ key: x[1], f: fwd ? f : 1 - f, big: x[2] });
        });
        return out;
      };
    }
    if (!RM) { for (var k in st.wires) if (st.wires[k].flow) st.anim = true; if (st.live) st.anim = true; }
    return st;
  }

  /* ================= joining the two =================
     o.scroll: the element that holds the map's SVG; o.host: where the model goes; o.data: WM3D; o.key(): which
     drawing is showing; o.brass(): a brass boiler?; the page's theme is read from the host. */
  function attach(o) {
    var data = o.data, picking = false, pend = 0, alive = true, shown = true, followers = {}, bar = null, held = false;
    var view = create(o.host, data, { onPick: pick, onScene: buildBar });
    if (!view) return null;
    var probe = document.createElement('span'); probe.style.cssText = 'position:absolute;width:0;height:0;overflow:hidden;visibility:hidden'; o.host.appendChild(probe);
    function cssCol(name) { probe.style.color = ''; probe.style.color = 'var(' + name + ')'; return rgba(getComputedStyle(probe).color); }
    function themeNow() {
      var ink = cssCol('--ink'), ac = cssCol('--accent'), su = cssCol('--surface'), mu = cssCol('--muted');
      view.setTheme({ ink: ink && ink.c, accent: ac && ac.c, surface: su && su.c, muted: mu && mu.c, dark: !!(ink && su && ink.lum > su.lum) });
    }
    function root() { return o.scroll.querySelector('svg'); }
    function sync() {
      if (pend) { cancelAnimationFrame(pend); pend = 0; }
      if (!alive || !shown || held) return;
      var r = root(), k = o.key(); if (!r || !k || !data.variants[k]) return;
      view.setScene(k, { brass: !!(o.brass && o.brass()) });
      var lk = data.variants[k].lib, lib = data.lib[lk];
      /* a part with "of" is picked as that part; with "q" too, it shows only while that piece of its drawing does */
      if (!followers[lk]) followers[lk] = Object.keys(lib.parts).filter(function (id) { return lib.parts[id].of && lib.parts[id].q; }).map(function (id) { return { id: id, of: lib.parts[id].of, q: lib.parts[id].q }; });
      view.apply(mirror(r, { followers: followers[lk] }));
      var al = r.getAttribute('aria-label'); view.canvas.setAttribute('aria-label', '3D model' + (al ? ': ' + al : ' of the wiring') + '. Drag to turn it. The buttons and lists around it pick what it shows.');
    }
    function schedule() { if (!pend && alive && shown) pend = requestAnimationFrame(function () { pend = 0; sync(); }); }
    var mo = new MutationObserver(schedule);
    mo.observe(o.scroll, { subtree: true, childList: true, attributes: true, attributeFilter: ['class', 'style'] });
    var mt = new MutationObserver(function () { themeNow(); schedule(); });
    mt.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme', 'class'] });
    try { var mq = window.matchMedia('(prefers-color-scheme: dark)'), onq = function () { themeNow(); schedule(); }; if (mq.addEventListener) mq.addEventListener('change', onq); else mq.addListener(onq); } catch (e) {}
    function q(v) { return String(v).replace(/["\\]/g, '\\$&'); }
    /* a tap in the model is a click on the same thing in the map, so every rule the map has still applies */
    function pick(h) {
      var r = root(), el = null; if (!r) return;
      if (h.kind === 'run') {
        if (h.set === 'S') el = r.querySelector('.stk[data-part="' + q(h.id) + '"]');
        else if (r.classList.contains('stage')) el = r.querySelector((h.set === 'F' ? '.st-fw' : '.st-tw') + ' [data-run="' + q(h.id) + '"]');
        else el = r.querySelector('.run[data-run="' + q(h.id) + '"]');
        if (el && el.querySelector('.hit')) el = el.querySelector('.hit');
      } else if (h.kind === 'part') { el = r.querySelector('.part[data-part="' + q(h.id) + '"]'); if (el && el.querySelector('.phit')) el = el.querySelector('.phit'); if (!el) el = r.querySelector('.phit[data-part="' + q(h.id) + '"]'); }
      else if (h.kind === 'j') el = r.querySelector('.jhit[data-j="' + q(h.id) + '"]');
      picking = true;
      try { (el || r).dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true, view: window })); } finally { picking = false; }
    }
    /* the model's own buttons: where to look, zoom, labels */
    var labelsOn = true;
    function buildBar(lib) {
      if (bar) bar.remove();
      bar = document.createElement('div'); bar.className = 'm3-ui';
      var ar = lib.areas || {}, h = '<div class="m3-areas" role="group" aria-label="Look at">';
      Object.keys(ar).forEach(function (k) { h += '<button type="button" class="m3b" data-m3v="' + k + '">' + ar[k].n + '</button>'; });
      h += '</div><div class="m3-bot"><div class="m3-side" role="group" aria-label="Turn the model to">' + [['top', 'Top'], ['front', 'Front'], ['left', 'Left'], ['back', 'Back'], ['right', 'Right']].map(function (x) { return '<button type="button" class="m3b" data-m3s="' + x[0] + '">' + x[1] + '</button>'; }).join('') + '</div>';
      h += '<div class="m3-zoom" role="group" aria-label="Zoom"><button type="button" class="m3b" data-m3l aria-pressed="' + labelsOn + '">Labels</button><button type="button" class="m3b" data-m3f title="Fit what is picked, or the whole machine">Fit</button><button type="button" class="m3b m3sq" data-m3z="1.3" aria-label="Zoom out">−</button><button type="button" class="m3b m3sq" data-m3z="0.77" aria-label="Zoom in">+</button></div></div>';
      bar.innerHTML = h; o.host.appendChild(bar);
      if (view) view.measure();
    }
    o.host.addEventListener('click', function (e) {
      var b = e.target.closest('.m3b'); if (!b) return;
      if (b.hasAttribute('data-m3v')) view.view(b.getAttribute('data-m3v'));
      else if (b.hasAttribute('data-m3s')) view.side(b.getAttribute('data-m3s'));
      else if (b.hasAttribute('data-m3z')) view.zoom(+b.getAttribute('data-m3z'));
      else if (b.hasAttribute('data-m3f')) view.fit();
      else if (b.hasAttribute('data-m3l')) { labelsOn = !labelsOn; b.setAttribute('aria-pressed', String(labelsOn)); view.labels(labelsOn); }
    });
    themeNow(); sync(); view.measure();
    return o.host.__w3d = {
      view: view, sync: sync,
      picking: function () { return picking; },
      /* a pick made outside the model (the wire picker, a list, a link): bring it into view */
      frame: function () { sync(); view.fit(); },
      show: function (on) { shown = !!on; if (shown) { themeNow(); view.wake(); sync(); } },
      /* while a film plays the model isn't redrawn from the map; let go, and it is */
      hold: function (on) { held = !!on; if (!held) sync(); },
      detach: function () { alive = false; mo.disconnect(); mt.disconnect(); view.dispose(); if (bar) bar.remove(); probe.remove(); }
    };
  }
  return { create: create, mirror: mirror, attach: attach };
})();
